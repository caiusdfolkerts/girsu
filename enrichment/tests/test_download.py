"""Crash, throttling and identity regressions. No network access."""
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import signal
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import requests

from enrichment.common import write
from enrichment.acquire import (bdtns, bdtns_text, cdli_gaps, cdli_targets, checkpoint, download,
                                ebl, ebl_leads, ebl_media)


class DownloadTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.cache = self.folder / "ebl"
        self.cache.mkdir()
        self.args = SimpleNamespace(cache=self.folder, site="ebl", ids="ids", cdli="cdli",
                                    until=datetime.now(timezone.utc) + timedelta(hours=1))
        # A mocked pause must never busy-wait on the user's actual disk.
        self.space = self.enterContext(patch.object(download.shutil, "disk_usage",
                                                   return_value=SimpleNamespace(free=2 * 1024**3)))

    def test_wait_for_space_and_resume(self):
        self.space.side_effect = [SimpleNamespace(free=1024**3 - 1), SimpleNamespace(free=1024**3)]
        waits = []
        def capture(cache, delay, deadline):
            state = json.loads((self.cache / "queue.json").read_bytes())
            waits.append((state["status"], delay))
        with patch.object(download, "pause", side_effect=capture), \
                patch.object(download, "plan", return_value=[("ebl",)]), \
                patch.object(download, "invoke", return_value=0) as inv:
            self.assertEqual(download.run(self.args, None), 0)
        self.assertEqual(waits[0], ("waiting_for_space", 120))
        self.assertEqual(len(waits), 2)
        inv.assert_called_once()
        self.assertEqual(json.loads((self.cache / "queue.json").read_bytes())["status"], "finished")

    def test_interrupted_replace_preserves_previous(self):
        dest = self.folder / "page.gz"
        checkpoint.save(dest, b"last good response")
        with patch.object(Path, "replace", side_effect=OSError("interruption")):
            with self.assertRaises(OSError):
                checkpoint.save(dest, b"unfinished")
        self.assertEqual(dest.read_bytes(), b"last good response")
        self.assertFalse(list(self.folder.glob("*.part")))

    def test_connection_errors_and_access_restrictions(self):
        self.assertTrue(download.transient(requests.Timeout()))
        self.assertTrue(download.transient(requests.ConnectionError()))
        self.assertFalse(download.transient(requests.exceptions.SSLError()))
        self.assertFalse(download.transient(ValueError("wrong record")))
        for code in (401, 403, 404, 429, 451, 500, 503):
            response = requests.Response()
            response.status_code = code
            self.assertEqual(download.transient(requests.HTTPError(response=response)), code >= 500)

    @patch.object(download, "pause")
    @patch.object(download, "plan", return_value=[("ebl",), ("ebl_media",)])
    def test_transient_and_terminated_worker_resume_same_stage(self, plan, pause):
        with patch.object(download, "invoke", side_effect=[75, -signal.SIGKILL, 0, 0]) as inv:
            self.assertEqual(download.run(self.args, None), 0)
        self.assertEqual([x.args[0][0] for x in inv.call_args_list], ["ebl"]*3+["ebl_media"])
        self.assertEqual([x.args[1] for x in pause.call_args_list if x.args[1] > 12], [90, 180])
        self.assertEqual(json.loads((self.cache / "queue.json").read_bytes())["status"], "finished")

    @patch.object(download, "pause")
    @patch.object(download, "plan", return_value=[("ebl",), ("ebl_media",)])
    def test_access_refusal_persists_through_restart(self, plan, pause):
        with patch.object(download, "invoke", return_value=download.ACCESS) as inv:
            self.assertEqual(download.run(self.args, None), download.ACCESS)
            with self.assertRaisesRegex(RuntimeError, "policy"):
                download.run(self.args, None)
            inv.assert_called_once()

    def test_ebl_single_records_and_legacy_stream(self):
        legacy = {"key": "AO.1", "status": 404}
        (self.cache / "fragments.jsonl.gz").write_bytes(gzip.compress(ebl.compact(legacy)+b"\n"))
        (self.cache / "records").mkdir()
        (self.cache / "records" / "partial.json.gz.part").write_bytes(b"bad")
        current = {"key": "AO.2", "status": 200, "fragment": {"museumNumber": {}}}
        checkpoint.save(ebl.response_path(self.cache, "AO.2"), gzip.compress(ebl.compact(current)))
        self.assertEqual(list(ebl.stored(self.cache)), [legacy, current])
        checkpoint.save(ebl.response_path(self.cache, "AO.3"), gzip.compress(ebl.compact(current)))
        with self.assertRaisesRegex(ValueError, "Unexpected eBL"):
            list(ebl.stored(self.cache))

    def test_ebl_priority_and_deduplication(self):
        (self.cache / "priority.tsv").write_text("P000001\tBM.12.A\nP000001\tBM.12.B\n")
        rows = {"P000001": {"external_resources": [], "inscription": False, "museum_no": "BM 12"}}
        (self.cache / "all").write_text('["BM.12", "BM.12.A", "BM.12.B"]')
        links = {}
        with patch.object(ebl.requests, "Session") as session, patch.object(ebl.time, "sleep"):
            get = session.return_value.get
            robots = SimpleNamespace(text="Allow: /\nCrawl-delay: 10\n", raise_for_status=lambda: None)
            found = SimpleNamespace(status_code=200, ok=True, headers={}, json=lambda: {},
                                    raise_for_status=lambda: None)
            get.side_effect = [robots, found, robots, found]
            ebl.fetch(self.cache, links, rows, priority_only=True, limit=1)
            ebl.fetch(self.cache, links, rows, priority_only=True)
            self.assertEqual([c.args[0] for c in get.call_args_list if "/fragments/" in c.args[0]],
                             [ebl.API+"BM.12.A", ebl.API+"BM.12.B"])
        self.assertEqual(links, {})

    def test_media_includes_individual_component_without_search_hit(self):
        url = ebl.LANDING+"BM.1"
        write(self.folder/"ebl_search.jsonl.gz", [
            dict(source_id="P000001", status="confirmed", identifiers=[dict(value="BM.1")],
                 details={"media_summary":{"count":3}}, url=url)])
        write(self.folder/"ebl.jsonl.gz", [
            dict(source_id="P000001", status="confirmed", identifiers=[
                dict(scheme="ebl", value="BM.1", status="confirmed", url=url),
                dict(scheme="ebl", value="BM.1.A", status="candidate", url=url+".A")],
                details={"scope":"component", **{k:dict(http_status=200, media_summary={"count":1})
                         for k in ("BM.1","BM.1.A")}})])
        data = ebl_media.targets(self.folder)
        self.assertEqual(len(data["BM.1"]), 1)
        self.assertEqual(data["BM.1"][0][2]["count"], 1)
        self.assertEqual(data["BM.1.A"][0][1::2], ("candidate", "component"))

    def test_multiple_fragment_numbers_alone_do_not_prove_components(self):
        write(self.folder/"ebl_search.jsonl.gz", [])
        write(self.folder/"ebl.jsonl.gz", [
            dict(source_id="P000001", identifiers=[
                dict(scheme="ebl", value=k, status="candidate", url=ebl.LANDING+k)
                for k in ("LB.142","LB.142.unk")],
                details={k:dict(http_status=200, media_summary={"count":1})
                         for k in ("LB.142","LB.142.unk")})])
        self.assertEqual(ebl_media.targets(self.folder)["LB.142"][0][3], "record")

    def test_extra_keys_need_real_resource_and_in_scope_number(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("create table pages(bid text primary key, body blob)")
        for n in range(3):
            db.execute("insert into pages values(?,?)",
                       (f"{n:06}", zlib.compress(b"ebl.lmu.de/library/")))
        def page(bid, _):
            return dict(details={"linked_p_ids": ["P000001", "P999999"]},
                        identifiers=[dict(scheme="ebl", value="BM."+str(int(bid)))])
        with patch.object(bdtns, "parse", side_effect=page):
            result = list(ebl_leads.extra(db, {"P000001"}, {"BM.0"}, {"BM.0","BM.1"}, batch=1))
        self.assertEqual(result, [("P000001","BM.1","000001")])

    def test_verified_direct_redirect_is_required(self):
        old, new = "P128253", "P111790"
        check = {"source_id":old, "url":"https://cdli.earth/artifacts/128253",
                 "status":302, "location":"https://cdli.earth/artifacts/111790", "target":new}
        filename = self.folder/"cdli_targets.json"
        def dump():
            checkpoint.save_json(filename, {"targets":{old:{"record_check":check}}})
        dump()
        self.assertEqual(list(cdli_gaps.verified_redirects(self.folder, {new})), [(old, new, check)])
        self.assertEqual(list(cdli_gaps.verified_redirects(self.folder, {old, new})), [])
        check["location"] = "https://example.org/artifacts/111790"
        dump()
        with self.assertRaises(ValueError):
            list(cdli_gaps.verified_redirects(self.folder, {new}))

    def test_external_replay_never_fills_a_cache_miss_online(self):
        with patch.object(requests, "post") as send:
            with self.assertRaisesRegex(FileNotFoundError, "offline replay"):
                cdli_targets.collect(self.folder, self.folder, {"P100000"}, offline=True)
            send.assert_not_called()
        (self.folder/"external-P100000.json").write_text("{}")
        with self.assertRaisesRegex(FileNotFoundError, "response body"):
            cdli_targets.cached_record(self.folder, "P100000", {})

    def test_redirect_resolves_only_the_matching_resource(self):
        old, new = "P128253", "P111790"
        row = dict(details={"linked_p_ids":[old]})
        holdings = {new:"MAG 54.58.01"}
        args = row, holdings, {}, bdtns.museum_index(holdings)
        hit = next(bdtns.assignments(*args, additional={new:{"other"}}))
        self.assertEqual(hit["status"], "candidate")
        hit = next(bdtns.assignments(*args, redirects={old:new}))
        self.assertEqual(hit["status"], "asserted")
        self.assertEqual(hit["details"]["linked_p_ids"], [old])
        self.assertEqual(hit["details"]["redirected_p_ids"], {old:new})
        row["details"]["resource_label_conflicts"] = [{"label_p_ids":[old], "target_p_id":"P000003"}]
        hit = next(bdtns.assignments(*args, redirects={old:new}))
        self.assertEqual(hit["status"], "candidate")


class TextEvidenceTests(unittest.TestCase):
    def test_no_readings_in_export(self):
        fragment = "".join(f'<tr bgcolor="#C8DCCE"><td>{k}</td><td>{v}</td></tr>'
                           for k, v in [("o.1","private text"),("r.4","-----"),("Seal 1",""),("1","private legend")])
        page = b"BDTNS 028614<!--Textos y la imagen--><table>"+fragment.encode()+b"</table>"
        raw = zlib.decompress(bdtns.reduce_page(page))
        self.assertNotIn(b"private", raw)
        body, counts = bdtns_text.take(raw)
        self.assertNotIn(b"girsu-row-counts", body)
        self.assertEqual(counts["text"], dict(numbered_rows=2, nonempty_rows=2, dash_rows=1,
                                               alphanumeric_rows=1))
        self.assertEqual(counts["seal"]["alphanumeric_rows"], 1)
        items = list(bdtns_text.resources("028614", "example", [], counts))
        self.assertEqual([item["kind"] for item in items], ["transliteration", "seal_transliteration"])
        self.assertTrue(all(i["url_basis"]=="bdtns_display_rows" for i in items))

    def test_partial_and_revision_are_not_equivalent(self):
        people = [dict(credit="A", role="Partial transliteration of text", year="2004"),
                  dict(credit="B", role="Revision of transliteration of seal")]
        item, = bdtns_text.resources("028614", "example", people, {})
        self.assertEqual(item["credit"], ["A (2004)"])
        self.assertEqual(item["url_basis"], "bdtns_contributor_role")
        self.assertTrue(item["partial_credit"])
        self.assertFalse(list(bdtns_text.resources("028614", "example", [],
                                                   {"text":{"numbered_rows":1,"dash_rows":1}})))
