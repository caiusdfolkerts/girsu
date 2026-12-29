"""Standard scholarly catalogue entries and reproducible bulk export."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import tempfile

from .citations import citations
from .common import ROOT, compact, encode, sha, write
from .identifiers import identifiers
from .objects import sections
from .reconcile import weaker
from .relationships import relationships, unidentified_seal_links
from .resources import resources


def editorial(record):
    """Report dates and roles as supplied. A download date is not a revision."""
    index = {(i["evidence_id"], i["value"]): i["status"] for i in record["identifiers"]
             if i["scheme"] == "ebl"}
    for e in record["evidence"]:
        row = e["data"]
        info = row.get("details", {})
        base = dict(status=weaker(e["status"], "asserted"), scope=e["scope"], evidence=[e["id"]])
        if e["dataset"] == "cdli":
            for field in ("metadata_history", "text_history"):
                if url := info.get(field):
                    yield dict(kind=field, url=url, **base)
        elif e["source"] == "bdtns":
            for contributor in info.get("contributors", ()):
                yield dict(kind="contribution", **contributor, **base)
        elif e["source"] == "history":
            facts = compact({k:info.get(k) for k in ("date_entered", "date_updated", "credits")})
            if facts:
                yield dict(kind="catalogue_history", **facts, **base)
        elif e["source"] == "ebl":
            for key, data in info.items():
                if not isinstance(data, dict):
                    continue
                for revision in data.get("editorial_history", ()):
                    status = weaker(base["status"], index.get((e["id"], key), "candidate"))
                    yield dict(kind="revision", fragment=key, **revision, **{**base, "status":status})


def observations(record):
    """Keep editorial observations and registered line locations with their witnesses."""
    for e in record["evidence"]:
        data = e["data"].get("details", {})
        if e["source"] == "bm" and data.get("authority_note"):
            yield dict(kind="authority_note", note=data["authority_note"],
                       url=data.get("authority_note_url"), scope="historical",
                       evidence=[e["id"]], status=weaker(e["status"], "asserted"))
        elif e["source"] == "bdtns_remarks":
            for note in data.get("remarks", ()):
                for fact in note.get("facts", ()):
                    yield compact({**fact, "bdtns":data["bdtns"], "remark":note["index"],
                        "attribution":note.get("attribution"), "evidence":[e["id"]],
                        "status":weaker(e["status"], fact["status"])})
        elif e["source"] == "bdtns" and data.get("display_counts"):
            yield dict(kind="display_counts", counts=data["display_counts"],
                       evidence=[e["id"]], status=weaker(e["status"], "asserted"))
        elif e["source"] == "edition_audit":
            # A normalized line count is a diagnostic only. It can differ
            # with segmentation even on two editions of the same text.
            counts = {k:data[k] for k in ("project", "comparison", "registered_lines", "cdl_lines",
                                         "shared_nonempty_lines") if k in data}
            yield dict(kind="oracc_comparison", **counts, evidence=[e["id"]],
                       status=e["status"], url=e["data"]["url"])
        elif e["source"] == "reviewed" and (coverage := data.get("edition_coverage")):
            yield dict(kind="edition_coverage", **coverage, evidence=[e["id"]],
                       status=e["status"], url=e["data"]["url"])
        elif e["source"] == "date_lines":
            original, = [v for v in record["evidence"] if v["source"] == "girsu"]
            if original["data"]["details"].get("registered_sha256") != data["registered_sha256"]:
                raise ValueError(f"Stale calendar lines on {record['source_id']}")
            for item in data["expressions"]:
                marked = item.get("restored") or item.get("damaged_marker") or item.get("sign_qualifications")
                status = "candidate" if marked else "asserted"
                yield dict(item, evidence=[original["id"], e["id"]], scope="registered ATF",
                           status=weaker(e["status"], status))
        elif e["source"] == "text_changes":
            # The comparison reports differences in the editions. It cannot
            # decide which reading is correct or infer a new text identity.
            yield dict(kind="atf_comparison", affected=data["affected"],
                       numbered_lines=data["numbered_lines"],
                       same_numbered_lines=data["same_numbered_lines"],
                       same_after_removing_spaces_and_hyphens=data["same_after_removing_spaces_and_hyphens"],
                       evidence=[e["id"]], status=e["status"], url=e["data"]["url"])


def comparison_context(kind, detail, notes):
    """Point to a single relevant witness. Its status remains independent."""
    if kind == "ebl_ruler_context" and detail.get("ruler") == "Bur-Sin":
        wanted = "authority_note"
    elif kind == "ebl_date_comparison":
        wanted = {"month":"month_formula", "year":"year_formula",
                  "ruler":"year_formula"}.get(detail.get("field"))
    else:
        return
    items = [x for x in notes if x["kind"] == wanted]
    if len(items) == 1 and (wanted != "month_formula" or items[0].get("girsu_month")):
        return items[0]


def bm_inventory_context(record, details):
    """Keep the original discrepancy beside any later, precisely scoped check."""
    if len(details.get("observed", ())) != 1:
        return
    object_id = details["observed"][0]["id"]
    keys = {"bm":details["value"], "bm_rdf":object_id}
    pairs = defaultdict(set)
    for item in record.get("identifiers", ()):
        if (item["scope"] in ("component", "record") and item["status"] == "confirmed"
                and keys.get(item["scheme"]) == item["value"]):
            pairs[item["scope"], item["evidence_id"]].add(item["scheme"])
    # One witness must support BOTH keys. Separate catalogue hits do
    # not suffice to confirm that the registration belongs to the part.
    for scope in ("component", "record"):
        ids = sorted(i for (s, i), schemes in pairs.items() if s == scope and schemes == keys.keys())
        if ids:
            return dict(kind="bm_registration", scope=scope, status="confirmed", evidence=ids,
                        value=details["value"], object_id=object_id)


def warnings(record, notes=()):
    """Keep the particular reading that triggered review, including the proposed correction."""
    grouped = defaultdict(set)
    for issue in record["issues"]:
        detail = {k:v for k,v in issue["data"].items() if k != "kind"}
        grouped[issue["kind"], encode(detail)].add(issue["evidence_id"])
    rows = []
    for (kind, detail), ids in sorted(grouped.items()):
        fields = json.loads(detail)
        row = compact(dict(kind=kind, details=fields, evidence=sorted(ids)))
        ref = (bm_inventory_context(record, fields) if kind == "bm_link_inventory_conflict"
               else comparison_context(kind, fields, notes))
        if ref:
            row["context"] = ref
        rows.append(row)
    return rows


def mixed_genre(record, document, links):
    """Context for a carrier with a seal legend. Never reclassify either text."""
    genres = {i:x["value"] for x in document.get("genre", ()) if x["status"] in ("asserted", "confirmed")
              and not x.get("historical") for i in x["evidence"]}
    if "Royal Inscription" not in genres.values() or "Administrative" not in genres.values():
        return
    sources = {x["dataset"]:x for x in record["evidence"] if x["status"] in ("confirmed", "asserted")}
    required = ("girsu", "cdli", "oracc", "seal_sections", "edition_audit", "specialist_seals")
    if not all(name in sources for name in required):
        return
    girsu, cdli, oracc, atf, ed, cdl = (sources[name] for name in required)
    if genres.get(cdli["id"]) != "Administrative" or genres.get(oracc["id"]) != "Royal Inscription":
        return
    text, edition, parts = (x["data"]["details"] for x in (atf, ed, cdl))
    seals = [s for s in parts["portions"] if s["role"] == "seal_section"]
    if not (text.get("registered_sha256") == girsu["data"]["details"].get("registered_sha256")
            and 0 < sum(s["numbered_lines"] for s in text.get("sections", ())) < record["numbered_lines"]
            and parts["project"] == edition["project"] == "epsd2/admin/ur3"
            and parts["archive_member"] == edition["member"]
            and any(s.get("object") in ("tablet", "envelope") for s in seals)
            and 0 < sum(s["words"] for s in seals) < edition["cdl_words"]):
        return
    note = ("CDLI classifies the record as administrative. The registered text and ePSD2 edition "
            "both include a seal legend alongside the main text.")
    # One carrier can bear several impressions, or the two lists can disagree.
    royal, associated, impressions = set(), set(), set()
    for edge in links:
        if edge["direction"] != "out" or edge["status"] not in ("confirmed", "asserted"):
            continue
        if edge["kind"] == "impression_of" and any(o["evidence_id"] == cdli["id"] for o in edge["observations"]):
            impressions.add(edge.get("symbol"))
        if edge["kind"] != "listed_exemplar":
            continue
        for item in edge["observations"]:
            if item["evidence_id"] != oracc["id"]:
                continue
            q = item.get("cited_target", edge["target"])
            if item.get("project") == "epsd2/royal":
                royal.add(q)
            if item.get("project") == "etcsri" and item.get("seal_id"):
                associated.add((q, item["seal_id"]))
    data = {}
    if len(associated) == 1:
        (q, symbol), = associated
        if royal == {q} and symbol in impressions:
            data.update(composite=q, seal_id=symbol)
            note += f" ePSD2 lists this record under {q}. ETCSRI links {q} to seal {symbol}."
    return dict(value=note, status="asserted", scope="cross_check", **data,
                evidence=sorted(sources[name]["id"] for name in required))


class Entries:
    """One reader per database. Read each tablet independently, including incoming links."""
    def __init__(self, catalogue):
        self.catalogue = catalogue
        self.first = {}
        for name, lo, hi, n in catalogue.db.execute("""
                SELECT dataset,min(id),max(id),count(*) FROM evidence GROUP BY dataset"""):
            if hi - lo + 1 != n:
                raise ValueError(f"Evidence file {name} has nonconsecutive rows")
            self.first[name] = lo

    def sources(self, record, links):
        pid = record["source_id"]
        known = {e["id"]:e for e in record["evidence"]}
        other = sorted({i for link in links for i in link["evidence"]} - known.keys())
        for start in range(0, len(other), 500):
            batch = other[start:start + 500]
            slots = ",".join("?" * len(batch))
            for e in self.catalogue._rows(f"""
                    SELECT id,source_id,source,status,scope,dataset,data FROM evidence
                    WHERE id IN ({slots})""", batch):
                known[e["id"]] = e
        for eid in sorted(known):
            e = known[eid]
            dataset = e["dataset"]
            original = e["data"]
            details = original.get("details", {})
            retrieved = details.get("fetched") or details.get("accessed") or details.get("retrieved")
            credit = {}
            if e["source"] == "louvre":
                credit = {k:details.get(k) for k in ("attribution", "updated", "license", "terms")}
            if e["source"] == "heidicon":
                credit = {k:details.get(k) for k in ("title", "publisher", "date", "rights")}
            if e["source"] == "oracc":
                credit = {k:details.get(k) for k in
                          ("catalogue_timestamp", "edition_catalogue_timestamp", "edition_timestamp")}
            if e["source"] == "factgrid" and (revision := details.get("revision")):
                # The public item can change after the retrieval. Cite the
                # recorded Wikibase revision alongside the normal item URL.
                credit = dict(revision=revision, modified=details.get("modified"))
                credit["credited_items"] = details.get("entity_ids", {}).get("P131")
                for i in original.get("identifiers", ()):
                    if i["scheme"] == "factgrid" and i["value"].startswith("Q") and i["value"][1:].isdigit():
                        credit.update(item=i["value"], revision_url=(
                            f'https://database.factgrid.de/w/index.php?title=Item:{i["value"]}&oldid={revision}'))
                        break
            if e["source"] == "history":
                credit["atf_comparison"] = details.get("atf", {}).get("comparison")
            if e["source"] in ("relations_ast_cdli", "relations_ast_bdtns"):
                credit.update(archive_source=details.get("source"), archive_edition=details.get("edition"))
            if e["source"] == "ebl":
                dates = {key:row["retrieved"] for key,row in details.items()
                         if isinstance(row, dict) and row.get("retrieved") and row.get("api")}
                if dates:
                    credit["retrieved_by_number"] = dates
            yield compact(dict(id=eid, dataset=dataset, line=eid-self.first[dataset]+1,
                source=e["source"], status=e["status"], scope=e["scope"],
                source_status=original.get("status") if e["status"] != original.get("status") else None,
                basis=original.get("basis"), retrieved=retrieved,
                source_id=e.get("source_id") if e.get("source_id", pid) != pid else None,
                url=original.get("url"), **credit))

    def one(self, source_id):
        record = self.catalogue.get(source_id)
        girsu, cdli = record["evidence"][:2]
        if girsu["dataset"] != "girsu" or cdli["dataset"] != "cdli":
            raise ValueError(f"Missing anchor for {source_id}")
        canonical = girsu["data"]["details"]
        facts = sections(record)
        seal_only = [e["id"] for e in record["evidence"] if e["source"] == "reviewed"
                     and "girsu" in e["data"].get("details", {}).get("seal_only", ())]
        edges = relationships(record)
        if context := mixed_genre(record, facts["document"], edges):
            facts["document"].setdefault("genre_note", []).append(context)
        heading = next((a["status"] for a in record["aliases"]
                        if a["field"] == "designation" and a["evidence_id"] == cdli["id"]
                        and a["value"] == record["designation"]), None)
        notes = list(observations(record))
        return dict(source_id=source_id, designation=record["designation"],
            designation_status=heading,
            girsu=compact(dict(partition=record["partition"], atf_state=record["atf_state"],
                placeholders_only=canonical.get("atf", {}).get("placeholders_only"),
                numbered_lines=record["numbered_lines"], canonical_state=canonical.get("canonical_state"),
                coverage_status=canonical.get("coverage_status"), scope="seal legend only" if seal_only else None,
                evidence=[girsu["id"], *seal_only])),
            cdli=dict(snapshot=record["snapshot"], status=cdli["status"], scope=cdli["scope"],
                      evidence=[cdli["id"]]),
            object=facts.get("object", {}), document=facts.get("document", {}),
            identifiers=identifiers(record), publications=citations(record, self.catalogue.works),
            resources=resources(record), relationships=edges,
            unidentified_seal_links=unidentified_seal_links(record),
            editorial_history=list(editorial(record)), observations=notes,
            review=warnings(record, notes), evidence=list(self.sources(record, edges)))

    def __iter__(self):
        for pid, in self.catalogue.db.execute("SELECT source_id FROM tablet ORDER BY source_id"):
            yield self.one(pid)


def input_digest(db):
    inputs = {k:v for k,v in db.execute("SELECT filename,sha256 FROM input_file")}
    return sha256(encode(inputs)).hexdigest()


def export(catalogue, directory=ROOT/"data"):
    """Build both compressed JSONL streams, then replace the small manifest last."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    info = {"format":1, "inputs_sha256": input_digest(catalogue.db)}
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        stage = Path(tmp)
        for name, items in (("works", catalogue.works.records()), ("catalogue", catalogue.entries)):
            path = stage / f"{name}.jsonl.gz"
            n = write(path, items)
            if name == "catalogue" and n != len(catalogue):
                raise ValueError("Incomplete catalogue export")
            info[name] = dict(file=path.name, records=n, sha256=sha(path))
        (stage/"manifest.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        for filename in ("works.jsonl.gz", "catalogue.jsonl.gz", "manifest.json"):
            (stage/filename).replace(directory/filename)
    return info
