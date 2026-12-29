"""Screen literal regnal dates for review. Never infer identity from a date."""
from __future__ import annotations

from collections import defaultdict
import re

from ..common import compact, read


RULERS = {"Šulgi":"SH", "Amar-Suen":"AS", "Šū-Suen":"SS", "Ibbi-Suen":"IS"}
ABBREVIATED = re.compile(r"(SH|AS|SS|IS)([0-9]{2}) - ([0-9]{2}) - ([0-9]{2})")
LONG = re.compile(r"(Šulgi|Amar-Suen|Šū-Suen|Ibbi-Suen)\.([0-9]{2})\.([0-9]{2})\.([0-9]{2})")


def different_fields(one, other, provider):
    """No calendar conversion, restoration, alternatives or inferred intercalation."""
    left = ABBREVIATED.fullmatch(one)
    right = (LONG if provider == "cdli" else ABBREVIATED).fullmatch(other)
    if not (left and right):
        return []
    values = (RULERS.get(right[1], right[1]), *right.groups()[1:])
    return [k for k, a, b in zip(("ruler", "year", "month", "day"), left.groups(), values)
            if a != b and "00" not in (a, b)]


def identical_labels(cdli, oracc):
    a, b = LONG.fullmatch(cdli), ABBREVIATED.fullmatch(oracc)
    return bool(a and b and (RULERS[a[1]], *a.groups()[1:]) == b.groups())


def details(folder, name):
    path = folder / (name + ".jsonl.gz")
    if path.is_file():
        return {r["source_id"]:r["details"] for r in read(path) if r["status"] in ("asserted", "confirmed")}
    return {}


def year_context(one, other, year_list, expression):
    """Distinguish a citation of this tablet from a reference to a calendar system."""
    from .paris_years import URL as MOLINA

    note = {}
    a, b = ABBREVIATED.fullmatch(one), LONG.fullmatch(other)
    if a and a[1] == "SH" and b and b[1] == "Šulgi" and a[2] != b[2]:
        cited = [x for x in year_list.get("year_name_observations", ())
                 if x["label"][:4] == one[:4] and x.get("status") == "asserted"]
        if cited:
            places = ", ".join(f"{x['label']} (p. {x['page']})" for x in cited)
            note.update(cited_as=year_list["cited_label"], cited_labels=cited, reference_url=MOLINA,
                        comment=f"Molina 2023 lists {year_list['cited_label']} under {places}.")
        if 1 <= int(a[2]) < 20 and int(b[2]) == int(a[2])+1:
            note.update(reference="Molina 2023, pp. 262–263", reference_url=MOLINA,
                        explanation="early_shulgi_numbering")
            note["comment"] = (note.get("comment", "") +
                " The one-year offset is consistent with different reconstructions of the early Šulgi sequence.").strip()
    if expression and expression.get("alternatives"):
        note.update(explanation="abbreviated_year_name", atf_line=expression["atf_line"],
                    reference=expression["reference"], reference_url=expression["url"])
        choices = expression["alternatives"]
        note["comment"] = (f"The short Simurrum formula on {expression['location']} admits several years. "
                           "Molina lists " + ", ".join(choices) + ".")
        if a and one[:4] not in choices:
            note["comment"] += f" Check the attribution to {one[:4]}."
    return note


# Only the year may be open, qualified or given as alternatives. Do not
# strip trailing question marks or interpret suffixes such as 11a and 11b.
BD_YEAR = r"(?:SH|AS|SS|IS)\d\d\??"
BD_MONTH = re.compile(rf"(?:0000|XXXX|{BD_YEAR}(?://{BD_YEAR})*\+?) - (\d\dd?) - \d\d")
CD_MONTH = re.compile(r"(?:(?:Šulgi|Amar-Suen|Šū-Suen|Ibbi-Suen)\.\d\d|00\.00|--\.--)"
                      r"\.(\d\dd?)\.\d\d(?: \(us2(?:-us2)? year\))?( \(intercalated\))?")


def month_token(label, provider):
    """Every cited date must have the same explicit month, including its suffix."""
    tokens = set()
    pattern = CD_MONTH if provider == "cdli" else BD_MONTH
    for raw in label.split(", "):
        date = pattern.fullmatch(raw)
        if not date or not 1 <= int(date[1][:2]) <= 13:
            return
        if provider == "cdli" and date[2] and not date[1].endswith("d"):
            return
        tokens.add(date[1])
    if len(tokens) == 1:
        return tokens.pop()


def comparable_months(one, other):
    a, b = month_token(one, "bdtns"), month_token(other, "cdli")
    if a and b and a.endswith("d") == b.endswith("d"):
        return int(a[:2]), int(b[:2]), a.endswith("d")
    return None, None, False


def month_context(one, other, text, origin):
    """Only compare one whole month line. Do not equate omission with disagreement."""
    if text.get("month_markers") != 1 or text.get("year_markers", 0) > 1:
        return {}
    names = [x for x in text["expressions"] if x["kind"] == "month_formula"]
    if len(names) != 1 or not (n := names[0].get("girsu_month")):
        return {}
    item = names[0]
    if item.get("sign_qualifications"):
        return {}  # Editorially qualified lines are witnesses, never a new calendar test.
    if (n == 11 and not (item.get("intercalary") or item.get("restored") or item.get("damaged_marker"))
            and re.fullmatch(r"(?:SH|AS|SS|IS)\d\d - 11b - \d\d", one)
            and re.fullmatch(r"(?:Šulgi|Amar-Suen|Šū-Suen|Ibbi-Suen)\.\d\d\.11d\.\d\d \(intercalated\)", other)):
        return dict(atf_line=item["atf_line"], location=item["location"], value=item["value"],
                    girsu_month=n, intercalation_check=True,
                    comment=f"{item['location'].capitalize()} reads {item['value']} without diri. "
                    "CDLI explicitly marks intercalation. Check the reading and calendar.")
    a, b, suffix = comparable_months(one, other)
    if suffix != bool(item.get("intercalary")):
        return {}
    if not (a and b):
        # A plain regnal label can state one month and omit the other.
        left, right = ABBREVIATED.fullmatch(one), LONG.fullmatch(other)
        if not left or not right or max(int(left[3]), int(right[3])) > 13:
            return {}
        a, b = int(left[3]), int(right[3])
    different = [provider for provider, value in (("BDTNS", a), ("CDLI", b)) if value and value != n]
    if not different:
        return {}
    # A restored or incidental expression is not an emendation of the date.
    calendar = "Girsu intercalary month" if suffix else "Girsu month"
    remark = f"{item['location'].capitalize()} has {item['value']} ({calendar} {n})."
    if alt := item.get("umma_parallel"):
        if origin == "Umma":
            remark += f" BDTNS assigns this record to Umma. Compare month {alt} there."
        elif alt in (a, b):
            remark += f" Compare the parallel month name at Umma ({alt})."
    if item.get("restored"):
        remark += " The month marker is restored."
    if item.get("damaged_marker"):
        remark += " The month marker is damaged."
    remark += " Check the calendar and the function of this line in the account."
    return compact(dict(atf_line=item["atf_line"], location=item["location"], value=item["value"],
                        compared_to_girsu=different, girsu_month=n, umma_parallel=item.get("umma_parallel"),
                        intercalary=item.get("intercalary"), restored=item.get("restored"),
                        damaged_marker=item.get("damaged_marker"), bdtns_provenience=origin, comment=remark))


def comparisons(folder, checks):
    """The sources must share a P and a single, accepted BDTNS number."""
    dates = defaultdict(list)
    for r in read(folder / "bdtns.jsonl.gz"):
        if checks.association(r) == "confirmed":
            dates[r["source_id"]].append((r["identifiers"][0]["value"], r.get("details", {}).get("date", ""),
                                          r.get("object", {}).get("provenience")))
    lines, years = details(folder, "date_lines"), details(folder, "paris_years")
    history = folder/"history.jsonl.gz"
    ur = {r["source_id"] for r in read(history) if r.get("details", {}).get("date_remarks")
          == "iti UR = 10th month before S30"} if history.is_file() else set()
    # A specific reviewed reading expires with its edition. Ordinary differences
    # can reflect a different chronological scheme. Neither source wins by vote.
    archive = folder / "edition_audit.jsonl.gz"
    amherst_pair = {"P100918": "23f18f75891800294ef4ac4e5114492e0c58235bf3995064e7dd35c12b26a12b",
                    "P100919": "629961704a8ee140109004d8746e1f0bc7382109b2e6312d2897793b6b2a447e"}
    amherst = archive.is_file() and {r["source_id"]:r["details"].get("member_sha256")
        for r in read(archive) if r["source_id"] in amherst_pair} == amherst_pair
    for provider, field, title in (("oracc", "date_of_origin", "ePSD2"), ("cdli", "dates_referenced", "CDLI")):
        path = folder / f"{provider}.jsonl.gz"
        if not path.is_file():
            continue
        for r in read(path):
            pid = r["source_id"]
            if len(dates.get(pid, ())) != 1:
                continue
            (bid, current, origin), = dates[pid]
            if {i["value"] for i in r.get("identifiers", ()) if i["scheme"] == "bdtns"
                    and checks.identifier(r, i)[1] in ("asserted", "confirmed")} != {bid}:
                continue
            metadata = r.get("details", {})
            other = metadata.get(field, "")
            fields = different_fields(current, other, provider)
            text = lines.get(pid, {}) if provider == "cdli" and pid not in checks.text_reviews else {}
            month = month_context(current, other, text, origin)
            month_only = False
            if provider == "cdli" and not fields:
                # This contrast concerns catalogue labels on the same record.
                # It does not depend on a surviving or registered month line.
                a, b, suffix = comparable_months(current, other)
                if a and b and a != b:
                    fields = ["month"]
                    month_only = True
            # Cite the specific occurrence even if another line also starts
            # with mu (e.g. mu lugal i3-gal2 on P206024 rev. 6).
            formulae = [x for x in text.get("expressions", ()) if x["kind"] == "year_formula"]
            year = formulae[0] if len(formulae) == 1 and not formulae[0].get("sign_qualifications") else None
            # A different month notation need not obscure the specific
            # SH44/IS03 contrast on a witnessed Simurrum formula.
            if (not fields and year and re.fullmatch(r"SH44 - (00|11b) - 00", current) and
                    re.fullmatch(r"Ibbi-Suen\.03\.(?:--\.00|11d\.00 \(intercalated\))", other)):
                fields = ["ruler", "year"]
            if not fields and not month:
                continue
            label = f"BDTNS {bid} gives {current}."
            if other:
                label += f" {title} gives {other}."
            if month_only:
                label += " The month numerals differ."
                if suffix:
                    label += " Both carry the suffix d."
            elif fields:
                parts = (", ".join(fields[:-1]) + " and " if len(fields) > 1 else "") + fields[-1]
                label += " The " + parts + (" differ." if len(fields) > 1 else " differs.")
            note = {}
            if provider == "cdli" and fields and pid not in checks.text_reviews:
                note = year_context(current, other, years.get(pid, {}), year)
                if alt := metadata.get("alternative_years"):
                    label += " CDLI also lists " + str(alt) + "."
                    note["alternative_years"] = alt
            if pid in checks.text_reviews:
                label += " The attribution of the text is disputed."
            if note.get("comment"):
                label += " " + note["comment"]
            if month:
                label += " " + month["comment"]
            if pid in ur and "month" in fields and text.get("month_markers") == 1:
                for x in text["expressions"]:
                    if x["value"] == "iti UR":
                        month = dict(location=x["location"], atf_line=x["atf_line"], value=x["value"])
                        label += (f" {x['location'].capitalize()} reads iti UR. Historical CDLI assigns"
                                  " this name to month X before Šulgi 30.")
            if (pid == "P381162" and provider == "cdli" and current == "SH44 - 09 - 00"
                    and other == "Ibbi-Suen.03.09.00" and metadata.get("cdli_comments") ==
                    "firth20150711: Altavilla & CatBM 3 (p. 245) give SH 44, presumably, in view of Ibbi-Suen seal, should be IS 3"):
                label += (" In a CDLI note dated 11 July 2015, Firth proposes IS03 on the evidence of the "
                          "Ibbi-Suen seal. The seal alone cannot determine a regnal year.")
            issue = compact(dict(kind="date_label_difference" if fields else "month_name_check",
                         provider=provider, bdtns=bid, date=current, value=other, fields=fields,
                         detail=label, year_context=note, month_context=month))
            if (amherst and pid == "P100918" and bid == "001614" and provider == "oracc"
                    and current == "AS05 - 01 - 08" and other == "AS05 - 01 - 10"):
                issue.update(kind="edition_date_disagreement", detail=label +
                    " The ePSD2 text of Amherst 80a, rev. 2, reads day 8. Day 10 occurs on 80b.")
            yield pid, issue
