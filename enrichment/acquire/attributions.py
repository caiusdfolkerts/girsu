"""Check published corrections against the registered edition and its competing objects.

The P number identifies the catalogue record. Its text, museum record and
reported seal can have different evidential histories. Keep both P numbers.
"""
from __future__ import annotations

from collections import defaultdict

from ..common import compact, read
from .cdli import artifact


# Each comparison was checked against the entry in CBT II (printed page),
# both museum registrations and the registered ATF. Matching words alone
# would not suffice. The second RA attribution has no BDTNS correction.
BM = {
    "P127907": dict(mark="16021", page=25, bid="014574", other="P317335",
        alternative="16029", printed=26, catalogue="039274", title="RA 058, 105, 085",
        seal="P455908", event=73134, work="cdli:35097",
        sha="1b2634c744b36436587c9737ab9262151bd744e04abdab36d744a0bbaf7901b9",
        correction="42a7ca609b76e2e0ac776ca99e76650cc25c96e2dd8d720763327f3e237fa04c",
        detail="Molina (BDTNS 039274) corrects RA 58, p. 105 no. 85 to BM 16029 (P317335). "
               "CBT II p. 26 describes the oil receipt there. BM 16021 (P127907) and its case "
               "are on p. 25 with offerings and a different seal. The registered text remains on P127907."),
    "P127908": dict(mark="16267", page=33, bid="014575", other="P317452",
        alternative="16127", printed=29, catalogue="039338", title="RA 058, 105, 086",
        seal="P455908", event=73136, work="cdli:35097",
        sha="cb2d553f43bfd782475571738dae0d68d50d1d0865efb1d193ce3792e0474791",
        detail="CDLI cross-references the contents and seal of RA 58, p. 105 no. 86 (P127908) "
               "to BM 16127 (P317452). CBT II p. 29 records oil, Lu-Igalim and the seal there. "
               "BM 16267 occurs on p. 33 with garments. The proposed reassignment remains uncertain."),
    "P317343": dict(mark="16040", page=26, bid="039280", other="P317345",
        alternative="16042", printed=26, catalogue="039281", title="BPOA 01, 0030",
        seal="P457298", event=316577, work="cdli:110425",
        sha="3389e64692ece9a9bfd6f3e8ee9804655b1c49500108c639d88524ed3ac6288d",
        correction="cdf374372bf842783d019dfc53c5584800c7b4905c4b167c9d780142f68e5d71",
        detail="Molina (BDTNS 039280 and 039281) assigns BPOA 1 no. 30 to BM 16042 (P317345). "
               "CBT II p. 26 distinguishes the delivery of dates from the oil rations on BM 16040 "
               "(P317343). The text and seal remain registered on P317343."),
}


def witnesses(directory):
    pids = {"P362379", "P375009", *LOANS, *BM, *(x["other"] for x in BM.values()),
            *MESSENGERS, *ITT}
    out = defaultdict(list)
    for name in ("girsu", "cdli", "bdtns", "oracc", "bm", "british", "bdtns_remarks", "relations",
                 "american_princeton", "glyptic_loans", "history", "edition_audit", "yale",
                 "yale_publications", "relations_ast_bdtns", "istanbul_reviews", "yale_parrot_history"):
        path = directory / (name + ".jsonl.gz")
        if path.is_file():
            for r in read(path):
                if r["source_id"] in pids:
                    out[r["source_id"],name].append(r)
    return out


def bdtns(data, pid, bid):
    return next((r for r in data[pid,"bdtns"] if r["identifiers"][0]["value"] == bid), {})


def physical(data, pid, mark, page, code):
    if not any(r.get("object", {}).get("museum_no") == "BM 0" + mark for r in data[pid,"cdli"]):
        return False
    witness = bdtns(data, pid, code)
    if witness.get("status") != "confirmed" or witness["details"].get("linked_p_ids") != [pid]:
        return False
    for r in data[pid,"bm"]:
        obj = r.get("object", {})
        if r["status"] == "confirmed" and obj.get("museum_no") == mark:
            if any(q["status"] == "confirmed" and q["details"].get("pdf_page") == page + 16
                   and q["details"].get("bm_inventory") == mark
                   and q["details"].get("bm_registration") == obj.get("accession_no")
                   for q in data[pid,"british"]):
                return True
    return False


def current_pair(data, pid, case):
    other = case["other"]
    if not (physical(data, pid, case["mark"], case["page"], case["bid"])
            and physical(data, other, case["alternative"], case["printed"], case["catalogue"])):
        return False
    if not any(r["details"].get("registered_sha256") == case["sha"] for r in data[pid,"girsu"]):
        return False
    if not any(r.get("designation") == case["title"]
               and any(p.get("key") == case["work"] and p.get("type") == "primary"
                       for p in r.get("publications", ()))
               and any(s["kind"] == "impression_of" and s["target"] == case["seal"]
                       and s.get("link_id") == case["event"] for s in r.get("relations", ()))
               for r in data[pid,"cdli"]):
        return False
    if case.get("correction"):
        if not any(r["details"].get("bdtns") == case["catalogue"]
                   and any(x.get("sha256") == case["correction"] for x in r["details"]["remarks"])
                   for r in data[other,"bdtns_remarks"]):
            return False
    if case["work"] == "cdli:35097":
        return all(any(s["kind"] == "catalogue_attribution" and s["target"] == target
                       for r in data[source,"relations"] for s in r.get("relations", ()))
                   for source,target in ((pid,other),(other,pid)))
    return any(r["details"].get("bdtns") == case["bid"] and
               any(x.get("sha256") == case["correction"] for x in r["details"]["remarks"])
               for r in data[pid,"bdtns_remarks"])


def bm_pairs(data):
    for pid, case in BM.items():
        if not current_pair(data, pid, case):
            if data[pid,"cdli"]:
                yield changed(pid)
            continue
        other = case["other"]
        checks = compact(dict(registered_sha256=case["sha"], remark_sha256=case.get("correction"),
            registered_under=pid, alternative=other, edition=case["title"],
            bdtns=[case["bid"], case["catalogue"]], cbt_ii_pages=[case["page"], case["printed"]]))
        works = [case["work"], "ast:bdtns:2015", "ast:cdli:2014"]
        headings = [case["title"], "Cuneiform Tablet " + case["title"]]
        references = []
        if case["work"] == "cdli:35097":
            works += ["bdtns:B000387", "bdtns:B000844"]
            if case["printed"] == 26:
                references.append(["cdli:1660995", "p. 26"])
                headings += ["CBT 2, p. 26", "(CatBM 2, 026 lists contents and seal under BM 16029)"]
            for record in data[pid,"oracc"]:
                for field in ("designation", "publication_history"):
                    if "RA 58" in (value := record["details"].get(field, "")):
                        headings.append(value)
        else:
            works.append("bdtns:B000966")
        q = compact(dict(headings=headings, references=references,
                         object_text=dict(works=works, seal=case["seal"], event=case["event"])))
        for key in (pid, other):
            details = dict(scope="cross_check", **checks)
            extra = {}
            if key == pid:
                details["qualifications"] = q
            elif not case.get("correction"):
                # Discoverable as a proposal. Do not silently move the edition.
                extra["publications"] = [dict(key=case["work"], type="possible_edition",
                    designation="RA 58", reference="p. 105 no. 86", status="candidate")]
            yield dict(source="reviewed", source_id=key, status="asserted",
                       url=bdtns(data, other, case["catalogue"])["url"] if case.get("correction") else artifact(other),
                       basis="Published edition, registered ATF, CBT II, BM registrations and BDTNS",
                       details=details, issues=[dict(kind="object_text_conflict", detail=case["detail"],
                                                    **checks)], **extra)


def changed(pid):
    return dict(source="reviewed", source_id=pid, url=artifact(pid), status="candidate",
                basis="Recheck the object and edition before reusing a previous review",
                details=dict(scope="cross_check"), issues=[dict(kind="review_evidence_changed",
                    detail="A witness to an earlier attribution has changed. Recheck the object and edition.")])


# Two different loans in Notizia 2022, Table 10, pp. 174–175. The ATF
# headings give no. 5 on both. Only one of the electronic editions for
# no. 4 repeats no. 5. The separately published text and ePSD2 are intact.
LOANS = {
    "P320170": ("BM 022950", "WCT61795", "042993", 4, "11.1.0", "Š 48", 322075,
        "c3fc37a95458c815c6a74733a222e92eb6e4114d540515885ca5957cd3e7e27c",
        "ddef8c949df100087c4800f910b67690f836586596a0ae34875f77b012a3a612"),
    "P202272": ("BM 020858", "WCT59768", "041708", 5, "48.0.0", "Š 48 vii", 110735,
        "05489642908a206af96888e29e6be4c8212ef6ae405d412365a5084c4291434b",
        "2c853c048c69dac41a35ce2fc73beccd06acb1cc0fc5ca2d74b2d1969e1222c3"),
}
LOAN_LINES = "73b6cdc5de0adae994987b6288c65ae191a5af546c0d882e444b9c78fdf0d092"


def loan_evidence(data, pid):
    mark, rdf, bid, no, barley, date, event, registered, oracc = LOANS[pid]
    return (
        any(r["details"].get("registered_sha256") == registered for r in data[pid,"girsu"])
        and any(r["details"].get("member_sha256") == oracc for r in data[pid,"edition_audit"])
        and any(r["status"] == "confirmed" and any(i["scheme"] == "bm_rdf" and i["value"] == rdf
                for i in r.get("identifiers", ())) for r in data[pid,"bm"])
        and bdtns(data, pid, bid).get("details", {}).get("linked_p_ids") == [pid]
        and any(r.get("object", {}).get("museum_no") == mark
                and r.get("designation") == f"SEL 34-36, 265 no. {no:02d}"
                and r["details"].get("inscription", {}).get("profile", {}).get("numbered_sha256") == LOAN_LINES
                and any(s["kind"] == "impression_of" and s["target"] == "P458149"
                        and s.get("link_id") == event for s in r.get("relations", ()))
                for r in data[pid,"cdli"])
        and any(r["details"].get("atf", {}).get("numbered_sha256") == LOAN_LINES
                for r in data[pid,"history"])
        and any(i.get("table") == 10 and i.get("barley_as_printed") == barley
                and i.get("date_as_published") == date and i.get("cdli_reference") == f"265 no. {no:02d}"
                and i.get("pdf_sha256") == "b6510dec48e063da6178f67506a2c66109680bc24fab7b68901faa283362deb1"
                for i in (r["details"] for r in data[pid,"glyptic_loans"])))


def loans(data):
    if not all(loan_evidence(data, pid) for pid in LOANS):
        if data["P320170","cdli"]:
            yield changed("P320170")
        return
    for pid in LOANS:
        info = dict(scope="cross_check", registered_under="P320170", parallel="P202272",
                    numbered_sha256=LOAN_LINES)
        if pid == "P320170":
            info["qualifications"] = dict(object_text=dict(
                works=[], seal="P458149", event=322075, sources=["cdli", "history"]))
        yield dict(source="reviewed", source_id=pid, url=data[pid,"glyptic_loans"][0]["url"],
                   status="asserted", basis="Notizia 2022, Table 10, pp. 174–175, BM, ePSD2 and registered ATF",
                   details=info, issues=[dict(kind="object_text_conflict", detail=(
                       "P320170 (BM 22950, SEL 34–36 no. 4) and P202272 (BM 20858a, no. 5) "
                       "are distinct. The registered text and CDLI inscription at P320170 repeat "
                       "the eleven lines of no. 5, including month VII and the seal of Alla. "
                       "Table 10 and ePSD2 distinguish 11.1.0 of barley and Lu-egibil on no. 4 "
                       "from 48.0.0 and Alla on no. 5. The no. 4 edition remains with BM 22950."))])


def princeton(data):
    """Check both candidate pairings against Chiera, the concordance and BDTNS."""
    for (pid, dataset), rows in list(data.items()):
        if dataset != "american_princeton":
            continue
        for r in rows:
            info = r["details"]
            if not (options := info.get("inventory_review")):
                continue
            checks = info["cdli_atf_check"]
            current = next(iter(data[pid,"cdli"]), {})
            text = current.get("details", {}).get("inscription", {})
            alternatives = []
            for name, item in sorted(options.items()):
                bid = item["oracc"]["bdtns"]
                b = bdtns(data, pid, bid)
                mark = b.get("object", {}).get("museum_no")
                if (not mark or mark.lower().replace("pul ex 0", "ex") != name
                        or b["details"].get("date") != item["oracc"]["date"]
                        or item["article_link"] not in b["details"].get("linked_p_ids", ())
                        or not any(p.get("reference") == item["nisaba_33"].zfill(4)
                                   and p.get("key") == "bdtns:B006902" for p in b.get("publications", ()))):
                    break
                alternatives.append(dict(inventory=mark, bdtns=bid, bdtns_url=b["url"],
                                         **{k:item[k] for k in ("nisaba_33", "article_link", "oracc",
                                                                "subject", "lines", "status")}))
            if not (len(alternatives) == 2 and current.get("designation") == info["cdli_designation"]
                    and current["details"].get("dates_referenced") == info["cdli_date"]
                    and text.get("edition_id") == checks["inscription_id"]
                    and text.get("profile", {}).get("sha256") == checks["sha256"]
                    and any(item["details"].get("registered_sha256") == checks["sha256"]
                            for item in data[pid,"girsu"])
                    and any(i["kind"] == "cdli_primary_disagreement" for i in current.get("issues", ()))):
                yield changed(pid)
                continue
            q = dict(headings=[info["cdli_designation"], checks["publication_in_header"]],
                     marks=[v["inventory"] for v in alternatives],
                     identifiers=[["bdtns", v["bdtns"]] for v in alternatives],
                     object_text=dict(works=["cdli:234847"], conflicting_catalogue=True))
            yield dict(source="reviewed", source_id=pid, url=info["concordance_url"], status="asserted",
                       basis=info["concordance"] + " and Chiera 1921 p. 76",
                       details=dict(scope="cross_check", qualifications=q, registered_sha256=checks["sha256"]),
                       issues=[dict(kind="object_text_conflict", alternatives=alternatives,
                           detail="Nisaba 33 no. 584 is Ex 929 (BDTNS 204473, barley, Šulgi 47, Girsu). "
                                  "No. 585 is Ex 930 (BDTNS 204474, livestock, Šulgi 38, Puzriš-Dagan). "
                                  "The CDLI heading and date favor 584. The inventory, primary reference "
                                  "and registered 19-line text favor 585. The concordance and ePSD2 "
                                  "assign different P numbers. Neither match is used to select the object.")])


def nisaba18(data):
    """The registered edition is identifiable. Its physical carrier is disputed."""
    pid = "P375009"
    if not data[pid,"cdli"]:
        return
    title = "Nisaba 18, 180"
    sha = "32c3badfc1cca44e665f95f848ccf4c419d27322f451dca807a83d9fdc3956f0"
    a, b = (bdtns(data, pid, bid) for bid in ("066562", "067050"))
    if not (all(r.get("status") == "confirmed" and r["details"].get("linked_p_ids") == [pid]
                for r in (a, b))
            and a.get("object", {}).get("museum_no") == "BM 093745"
            and a["object"].get("accession_no") == "1901,0415.222"
            and a["details"].get("date") == "IS04 - 00 - 00"
            and any(p.get("key") == "bdtns:B005752" and p.get("reference") == "180"
                    for p in a.get("publications", ()))
            and b.get("object", {}).get("museum_no") == "BM 094745"
            and b["object"].get("accession_no") == "1901,1012.398"
            and b["details"].get("date") == "XXXX - 05 - 00"
            and any(r["details"].get("registered_sha256") == sha for r in data[pid,"girsu"])
            and any(r.get("designation") == title and r.get("object", {}).get("museum_no") == "BM 094745"
                    and r["details"].get("dates_referenced") == "Ibbi-Suen.04.00.00"
                    and r["details"].get("inscription", {}).get("edition_id") == 2242808
                    for r in data[pid,"cdli"])
            and any(r.get("details", {}).get("designation") == "Nisaba 18 180 = BM 093745"
                    for r in data[pid,"oracc"])):
        yield changed(pid)
        return
    # This edition genuinely belongs under the P number. The conflicting
    # CDLI record mixes a different museum number into the attribution.
    yield dict(source="reviewed", source_id=pid, url=a["url"], status="asserted",
        basis="BDTNS inventories and registrations, ePSD2, CDLI and registered ATF",
        details=dict(scope="cross_check", registered_sha256=sha, qualifications=dict(
            object_text=dict(works=[], sources=["cdli", "history", "relations_ast_cdli"]))),
        issues=[dict(kind="object_text_conflict", detail=(
            "The registered text is Nisaba 18 no. 180. BDTNS 066562 and ePSD2 cite BM 93745 "
            "(1901,0415.222) and Ibbi-Suen 4. CDLI gives this title and year with BM 94745 "
            "(1901,1012.398), which BDTNS 067050 lists as unpublished, month V, year unknown. "
            "The two objects have separate registrations. The edition does not identify both."))])


# The headings moved between BDTNS numbers. The dates and measurements
# stayed with the numbers. Compare by the cited McNeil text throughout.
MESSENGERS = {
    "P295828": dict(text=532, mlc="1050", bc="001055", bid="072990", ast_page=9546,
        date="0000 - 07 - 00", reading="month VII", dimensions="50×28×18",
        sha="4e6ca4c5b5716a5b4422ce511e5a3dea316df6df1e25503d80b95c6d09503214",
        page_sha="e29bfce7b86b49556b0b40053b9a21b6eb77dc3660dbe58b2474e6c710c3f596"),
    "P295838": dict(text=534, mlc="1061", bc="001066", bid="072979", ast_page=9547,
        date="0000 - 08 - 27", reading="month VIII, day 27", dimensions="40×27×15",
        sha="58fbc58baaa5ff1af0bd4af4522a70b100b646e0a2998058c73e5f2dbb07928a",
        page_sha="945e642327cdb6567ed0b0f09d5ea2bd48971bc2a3cc1314a3f9793a2cb932fb"),
}


def messenger_evidence(data, pid, case, other):
    b = bdtns(data, pid, case["bid"])
    text = case["text"]
    return (
        any(r["details"].get("registered_sha256") == case["sha"] for r in data[pid,"girsu"])
        and b.get("status") in ("asserted", "confirmed")
        and b["details"].get("linked_p_ids") == [pid]
        and b["details"].get("sha256") == case["page_sha"]
        and b["details"].get("date") == other["date"]
        and b.get("object", {}).get("museum_no") == f"MLC 0{case['mlc']} = BC {case['bc']}"
        and b["object"].get("dimensions") == other["dimensions"]
        and any(p.get("key") == "bdtns:B000692" and p.get("reference") == f"no. {text}"
                for p in b.get("publications", ()))
        and any(x.get("identifier") == other["bid"] and x.get("date") == case["date"]
                and x.get("pdf_page") == case["ast_page"]
                and x.get("designation") == f"Messenger Texts, Diss., no. {text}"
                for r in data[pid,"relations_ast_bdtns"] for x in r["details"].get("entries", ()))
        and any(r["status"] == "confirmed" and r["details"].get("messenger_text") == text
                and r["details"].get("caption_inventory") == "MLC " + case["mlc"]
                and r["details"].get("catalog_number") == "YPM BC " + case["bc"]
                and r["details"].get("photograph_observation", "").startswith(
                    "About " + case["dimensions"].split("×")[0] + " mm high.")
                for r in data[pid,"yale"])
        and any(r["source"] == "yale_messenger" and r["status"] == "confirmed"
                and r["details"].get("messenger_text") == text
                and r.get("object", {}).get("dimensions") == case["dimensions"].replace("×", " × ") + " mm"
                and r["object"].get("museum_no") == "MLC " + other["mlc"]
                and r["object"].get("museum_no_status") == "candidate"
                for r in data[pid,"yale_publications"]))


def messengers(data):
    """Qualify two fields, preserving the corrected inventory and the edition."""
    first, second = MESSENGERS
    pairs = ((first, second), (second, first))
    if not all(messenger_evidence(data, p, MESSENGERS[p], MESSENGERS[q]) for p,q in pairs):
        for pid in MESSENGERS:
            if data[pid,"cdli"]:
                yield changed(pid)
        return
    for pid, other in pairs:
        a, b = MESSENGERS[pid], MESSENGERS[other]
        current = bdtns(data, pid, a["bid"])
        note = (f"BDTNS {a['bid']} identifies McNeil {a['text']} (MLC {a['mlc']}). "
                f"Its date and dimensions appear to belong to McNeil {b['text']} ({other}). "
                f"The registered text and AST (BDTNS, PDF p. {a['ast_page']}) give {a['reading']}. "
                f"Notizia, N.A.B.U. 2011/50 p. 52 gives {a['dimensions']} mm for no. {a['text']}. "
                "The Yale photograph supports the height despite the reversed MLC numbers in print.")
        if a["text"] == 534:
            note += (" Notizia reads day 27 on reverse 12. The earlier CDLI reading in AST "
                     "(2014, PDF p. 25316, line 23) gives day 26.")
        yield dict(source="reviewed", source_id=pid, url=current["url"], status="asserted",
                   basis="Yale photographs, Notizia's collation, registered ATF and both BDTNS headings",
                   details=dict(scope="cross_check", registered_sha256=a["sha"], bdtns_sha256=a["page_sha"],
                                messenger_text=a["text"], historical_bdtns=b["bid"], ast_pdf_page=a["ast_page"]),
                   issues=[dict(kind="crossed_messenger_metadata", source="bdtns", bdtns=a["bid"],
                                other=other, date=current["details"]["date"],
                                dimensions=current["object"]["dimensions"], detail=note)])


ITT = {
    "P110631": "fbc76f2c43a0dbdb3400aa0b6cf7fa9bdc0bdaf1a998e277ce962edfb1d8cd48",
    "P110661": "79eedbebb8137349d6fdcd24dfc7806162dcbc7ceea895a91de3e97e446dd335",
}


def parrot(data):
    """Parrot cited the older ITT text before the replacement was published."""
    pid = "P110631"
    rows = data[pid,"yale_parrot_history"]
    if not rows:
        return
    ref = ["p. 228, ITT 2 761", "p. 229, ITT 2 761", "p. 229, ITT 761"]
    refs = [["cdli:1775173", value] for value in ref]
    remark = "eb9188ac80b22d3000804a1282983e75513efbeed26e174010bcef4be5c16cba"
    if not (len(rows) == 1 and rows[0]["status"] == "confirmed"
            and [[p.get("key"), p.get("reference")] for p in rows[0].get("publications", ())] == refs
            and all(any(r["details"].get("registered_sha256") == sha for r in data[p,"girsu"])
                    for p,sha in ITT.items())
            and any(r["status"] == "confirmed" and r["details"].get("bdtns") == "001887"
                    and any(x.get("sha256") == remark for x in r["details"].get("remarks", ()))
                    and any(x["kind"] == "remark_inventory_replacement" for x in r.get("issues", ()))
                    for r in data[pid,"bdtns_remarks"])
            and any(r["status"] == "confirmed" and x.get("page") == 138
                    and x.get("reference_in_review") == "ITT II/1 761 = TCTI 1 791"
                    for r in data["P110661","istanbul_reviews"] for x in r["details"].get("observations", ()))):
        yield changed(pid)
        return
    yield dict(source="reviewed", source_id=pid, url=rows[0]["url"], status="asserted",
               basis="Parrot 1948 pp. 228–229, TCTI 1 p. 90 and Sallaberger, ZA 82 p. 138",
               details=dict(scope="cross_check", registered_sha256=ITT[pid], remark_sha256=remark,
                            parallel="P110661", parallel_sha256=ITT["P110661"],
                            qualifications=dict(sources=["yale_parrot_history"], references=refs,
                               headings=["Tello Vingt Campagnes " + value for value in ref])),
               issues=[dict(kind="reviewed_association", detail=(
                   "Parrot's notes 391, 398 and 399 cite ITT II 761 for the cult of Gudea. "
                   "TCTI 1 p. 90 records a replacement at 761. Sallaberger, ZA 82 p. 138 "
                   "identifies the older text with TCTI 1 791 (P110661). The registered text "
                   "at P110631 concerns barley for brickmakers. The citations remain uncertain here."))])


def comparisons(directory):
    data = witnesses(directory)
    yield from bm_pairs(data)
    yield from loans(data)
    yield from nisaba18(data)
    yield from princeton(data)
    yield from messengers(data)
    yield from parrot(data)
