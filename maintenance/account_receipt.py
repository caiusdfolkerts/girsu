"""One closing receipt over the mixed carcass and provision account of P113305."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("account_receipt", key="action")


def _plan(record, original):
    doc = record["document"]
    text, _ = _witness(doc, original)
    ix = local_index(record)
    scope = ["entry1", "entry2", "entry3", "entry4", "entry5"]
    require(doc["source_id"] == "P113305" and doc["coverage"]["status"] == "complete"
            and [e["id"] for e in record["entries"]] == scope, "changed account scope")
    refs = ["ev2", "ev3", "ev4", "ev14", "ev18", "ev23", "ev5", "ev6", "ev7", "ev24"]
    require([text[k] for k in refs] == [
        "2(u) ad7 udu", "ma2 du8-<szi>-a ma2 gesz gub-ba", "ma2 udu 2(u) ma2 {d}na-ru2-a",
        "2(u) geszbun2 diri lu2 ma2-la2-de3-ne", "1(u) geszbun2 diri er2-su-a {d}na-ru2-a",
        "szunigin 1(gesz2) 2(u) ad7 udu", "ki ur-{d}ig-alim-ta", "ur-{d}nin-mug",
        "szu ba-ti", "mu en-unu6-gal {d}inanna ba-a-hun"]
        and [s["line"] for k in refs for s in ix[k]["spans"]] == [5, 6, 7, 8, 9, 11, 12, 13, 14, 16],
        "changed close, account or documentary year")
    first, *_, total = record["entries"]
    require(first["evidence"] == refs[:3] + refs[6:9]
            and first["action"] == dict(id="action1", type="receipt",
                                          state="source_asserts_completed", evidence=["ev7"])
            and [(p["id"], p["role"], p["ref"]) for p in first["participants"]] ==
            [("link1", "source", "m1"), ("link2", "recipient", "m2")]
            and total["membership"] == dict(id="membership1", state="unresolved",
                                             target_measurement_ref="measure5", member_measurement_ids=None)
            and all(e["action"]["type"] == "reference" for e in record["entries"][1:]),
            "changed predicate, parties or recap")
    for j, (e, count) in enumerate(zip(record["entries"], ["20", None, "20", "10", "80"]), 1):
        m, = e["measurements"]
        date, = e["dates"]
        require(e["part_id"] == "tablet" and e["kind"] == ("total" if j == 5 else "detail")
                and date["role"] == "document_date" and date["ref"] == "date1"
                and date["evidence"] == ["ev24"] and m["id"] == "measure" + str(j)
                and m["function"] == "amount" and (m["adopted"] is None if count is None
                else m["adopted"]["components"] == {"count": count}), "changed amount or date")
    require(ix["measure2"]["expression"]["rule"] == "unresolved"
            and ix["measure2"]["expression"]["terms"] ==
            [dict(id="term2", number="20", op="add", unit=None, evidence=["ev11"])]
            and text["ev11"] == "2(u)" and ix["ev11"]["spans"] ==
            [dict(line=7, token_start=2, token_end=3)], "changed boat-line coefficient")
    require("additional lot" in ix[ix["q4"]["reasoning_ref"]]["text"]
            and "carcass/provision account" in ix[ix["q5"]["reasoning_ref"]]["text"]
            and all(ix[k]["targets"] == [dict(record_id=doc["id"], field="/coverage")]
                    and ix[k]["support"] == "well_supported" for k in ["q4", "q5"]),
            "changed interpretation")
    return dict(action="action1", scope=scope, evidence=refs, pin=digest(encode(record)))


def repair(record, plan, original):
    require(plan == [_plan(record, original)], "changed receipt plan")
    step, = plan
    editor = RecordBuilder._for_edit(record, original, namespace="account_receipt")
    first = record["entries"][0]
    closing = first["evidence"][3:]
    del first["evidence"][3:]
    date = editor.link("date1", "document_date", ["ev24"])
    host = editor.add("entries", dict(kind="detail", part_id="tablet", evidence=closing,
                      action=first.pop("action"), participants=first.pop("participants"), dates=[date]), "entry")
    label = editor.literal(["ev7"])
    link = editor.add("relations", dict(type="unclassified", subject_id=host, scope_refs=step["scope"],
                      native_label=label, evidence=["ev7"], value=dict(code="unclassified", native_term=label)), "rel")
    targets = [dict(record_id=link, field=f) for f in ("/subject_id", "/scope_refs")]
    targets += [dict(record_id="action1", field="/state"), dict(record_id=host, field="/participants")]
    targets += [dict(record_id="measure" + k, field="/adopted/components") for k in ("1", "3", "4", "5")]
    note = ("The twenty ad7 udu at L5 introduce the boat and portion clauses at L6–9. "
            "The same designation recurs in the written total of eighty at L11. "
            "Only then do the source Ur-Igalim, recipient Ur-Ninmug and one szu ba-ti appear at L12–14. "
            "The receipt closes this account. No separate receipt of the opening twenty or of each portion "
            "is stated. The eighty are a recap and must not be added to the details as another lot. "
            "The twenty on L7 has no secure subject or distribution. "
            "The additive membership of the total remains unresolved.")
    qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                         note, step["evidence"][:-1])
    return [dict(id=host, relation=link, action=step["action"], assessment=qid, date=date["id"])]
