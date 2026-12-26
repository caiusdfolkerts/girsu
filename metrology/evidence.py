"""Resolve evidence locally. A warning can veto a conversion, never supply a ratio."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
import re
from urllib.parse import unquote

from girsu import walk

from .units import RULES, WORK_SAR, Rule

# Only these labels assert a metrological role. Other unclassified relations
# can e.g. refer to a king, an official, or royal property.
_STANDARD = {
    "metrological_standard", "royal_capacity_standard", "royal_standard",
    "native_standard", "royal_gur_standard", "native royal-gur standard",
    "native GUR LUGAL standard", "native royal standard", "royal_rate_standard",
    "gur lugal native shared royal-standard scope", "native metrological standard",
    "gur lugal: contextual royal-capacity account standard", "gur lugal",
}
_ROYAL = {"gur lugal", "lugal", "gur lugal-ta", "lugal-ta", "gur lugal-am3"}
_MARKS = str.maketrans("", "", "[]<>#!")
_PREFIX = re.compile(r"^[ \t]*[0-9]+[A-Za-z'′?]*\.[ \t]*")
# These are exclusion cues, including possible competing instruments. In
# particular zabar-dab5 is an office and not a bronze measure.
_EXCEPTION = re.compile(
    r"(?<!\S)(?:gur(?:[ -]lugal)?(?:[ -]gur)?[ -](?:(?:AN )?zabar(?:-ta|-ra-ta)?"
    r"|si-sa2(?:-ta)?|sag[ -]gal2(?:-la)?(?:-ta)?|si-ta|gibil|sal4-la-ta|mah"
    r"|na-ab-ha-tum-ta|lu2[ -]ma-ri2\{ki\}-ta|\{d\}szul-gi(?:-ra)?|gesz|i3-dub-ta|sze-ba-ta|sze gesz e3-a-ta|mu-kux\(DU\)-ta"
    r"|(?:sila3 )?\d+\((?:gesz2|barig|disz)\)(?: \d+\((?:disz|u)\))* (?:sila3|gin2)(?:-da)?-ta"
    r"|2\(barig\)-ta|\d+\(gesz2\)-ta|i3-pa3-da-ta|ba-ri2-ga(?:-ta)?)"
    r"|gur-bi nu-zu|lugal libir-ta|ba-an 5\(disz\) sila3-ta)(?!\S)")
_WEIGHT = re.compile(r"(?<!\S)(?:na4[ -]mah-ta|ma-na lugal)(?!\S)")
_GUR_LUGAL = re.compile(r"(?<!\S)gur[ -]lugal(?:-ta|-am3|-sze3)?(?!\S)")


def royal_term(text):
    # Editorial deletion is not restoration. Do not recover deleted material
    # or strip a question mark in order to manufacture an attestation.
    if "<<" in text or ">>" in text:
        return False
    return text in {"gur-lugal", "ba-an lugal-ta"} or text.translate(_MARKS) in _ROYAL


def exceptional(text, dimension):
    pattern = {"capacity": _EXCEPTION, "mass": _WEIGHT}.get(dimension)
    return pattern and pattern.search(text.translate(_MARKS).replace("?", ""))


def parts(adopted):
    if adopted and "numerator" in adopted:
        return (adopted.get("numerator") or {}, adopted.get("denominator") or {})
    return (adopted or {},)


@dataclass(frozen=True)
class Evidence:
    labels: tuple
    relations: tuple
    qualifications: tuple
    anchors: tuple
    royal: bool
    problem: str | None
    work_sar: bool = False
    work_coefficient: bool = False

    def rule(self, dimension, unit):
        if self.work_coefficient:
            return Rule(unit, Fraction(1), "Girsu V1 §4, local work basis", "local")
        # A counted package has an identity, regardless of its contents.
        if dimension == "count" and unit.startswith("atf:"):
            return RULES.get((dimension, unit)) or Rule(unit, Fraction(1), "Girsu V1 §3", "local")
        return WORK_SAR.get(unit) if self.work_sar else RULES.get((dimension, unit))


class Context:
    def __init__(self, row, original, messenger_oil=False):
        record = row["record"]
        self.source = row["source_id"]
        self.local = f"{self.source}:{row['default_record_sha256']}"
        self.witness = row["original_hash"]
        # The default may have selected an anchored restoration despite a
        # preserved qualification. Honor only the exact selected targets.
        self.selected = set()
        choices = [b for b in row.get("branches", ()) if b["status"] == "selected"]
        if choices:
            paths = {v["id"]: p for p, v in walk(record) if isinstance(v, dict)
                     and isinstance(v.get("id"), str) and "/alternatives/" not in p}
            targets = {(b["qualification_id"], p) for b in choices for p in b["targets"]}
            for q in record.get("qualifications") or []:
                if not q:
                    continue
                for t in q["targets"]:
                    key, field = t["record_id"], t.get("field", "")
                    if key in paths and (q["id"], paths[key] + field) in targets:
                        self.selected.add((key, field, q["id"]))
        self.messenger_oil = messenger_oil
        self._texts = {}
        self.dates = {d["id"]: d for d in record["document"].get("dates") or [] if d}
        self.items = {item["id"]: item for e in record["entries"] if e
                      for item in e.get("items") or [] if item}
        self.populations = set(self.items)
        self.populations.update(e["id"] for e in record["entries"] if e and e.get("kind") == "group")
        self.populations.update(p["id"] for p in record.get("mentions") or [] if p and p.get("kind") == "person")
        self.measures = {m["id"]: m for e in record["entries"] if e
                         for m in e.get("measurements") or [] if m}
        self.rate_anchors = {k for m in self.measures.values() if m.get("function") == "rate"
                             for k in m.get("evidence") or ()}
        self.lines = original.decode("utf-8").split("\n")
        self.spans = {x["id"]: x["spans"] for x in record["document"]["evidence"]}
        self.targets = defaultdict(list)
        for q in record.get("qualifications") or []:
            if q:
                for t in q["targets"]:
                    self.targets[t["record_id"]].append((t.get("field", ""), q))
        self.relations = defaultdict(list)
        self.held_scopes = defaultdict(list)
        for rel in record.get("relations") or []:
            if not rel or rel.get("type") != "unclassified":
                continue
            label = rel.get("native_label")
            term = (rel.get("value") or {}).get("native_term") or ""
            if (label not in _STANDARD and not re.search("metrolog|standard", label or "", re.I)
                    and not exceptional(term, "capacity") and not exceptional(term, "mass")):
                continue
            # A held scope can warn on the exact evidence cited in its
            # qualification. It cannot confer a standard on any entry.
            if "scope_refs" in rel and rel["scope_refs"] is None:
                reasons = {q["reasoning_ref"] for f, q in self.targets[rel["id"]] if f == "/scope_refs"}
                for reason in record.get("reasoning") or ():
                    if reason and reason["id"] in reasons:
                        for k in reason.get("evidence_refs") or ():
                            self.held_scopes[k].append(rel)
            for ref in rel.get("scope_refs", [rel.get("subject_id")]) or []:
                self.relations[ref].append(rel)
        self.counts = {e["id"]: Counter(
            a.get("dimension") for m in e.get("measurements") or [] if m
            for a in parts(m.get("adopted"))) for e in record["entries"] if e}

    def literal(self, key):
        if key in self._texts:
            return self._texts[key]
        selected = []
        for span in self.spans[key]:
            line = self.lines[span["line"] - 1].removesuffix("\r")
            tokens = re.findall(r"[^ \t]+", _PREFIX.sub("", line))
            text = " ".join(tokens[span["token_start"]:span["token_end"]])
            selected.append(text[span.get("character_start"):span.get("character_end")])
        self._texts[key] = "\n".join(selected)
        return self._texts[key]

    def uncertain(self, *ids, target=None):
        return any(q["support"] != "well_supported" and (key, field, q["id"]) not in self.selected
                   for key in ids for field, q in self.targets.get(key, ())
                   if target is None or field == target)

    def supported(self, key, field, *, missing=False):
        return any(f == field and q["support"] == "well_supported"
                   and (not missing or q.get("null_reason") == "not_written")
                   for f, q in self.targets.get(key, ()))

    def reconstruction(self, m):
        """A missing written number can coexist with a separately supported recipe."""
        return ((m.get("derivation") or {}).get("mode") == "reconstruct"
                and self.supported(m["id"], "/adopted")
                and any(t and not t.get("deleted") and t.get("number") is None
                        for t in (m.get("expression") or {}).get("terms") or []))

    def _qualified(self, m, keys):
        # A missing subject limits pooling, independently of magnitude.
        # A supported reconstruction does not decipher the lost term.
        gaps = {t["id"] for t in (m.get("expression") or {}).get("terms") or ()
                if t and t.get("number") is None} if self.reconstruction(m) else set()
        for key in keys:
            for field, q in self.targets.get(key, ()):
                if q["support"] == "well_supported" or (key, field, q["id"]) in self.selected:
                    continue
                if key == m["id"] and field == "/subject_ref":
                    continue
                if key in gaps and field == "/number":
                    continue
                return True
        return False

    def _royal_code(self, anchors):
        # Remove deleted tokens without joining across them. Retain the
        # distinction between editorial restoration and a queried reading.
        texts = [re.sub(r"<<.*?>>", " … ", self.literal(k)) for k in anchors]
        texts = [s.translate(_MARKS) for s in texts if "<<" not in s and ">>" not in s]
        if any(_GUR_LUGAL.search(s) for s in texts):
            return True, None
        if (not any("lugal?" in s for s in texts)
                and any(re.search(r"(?<!\S)lugal(?:-ta)?(?!\S)", s) for s in texts)):
            return False, "contextual royal code"
        return False, "unverified royal code"

    def workday(self, m, role):
        # A clipped unit anchor can stop at the worker title. Require
        # the day expression immediately after that same occurrence.
        for key in m.get("evidence") or []:
            for span in self.spans[key]:
                line = self.lines[span["line"] - 1]
                tokens = re.findall(r"[^ \t]+", _PREFIX.sub("", line.rstrip("\r")))
                for i in range(span["token_start"], span["token_end"]):
                    if (tokens[i:i+2] == [role, "u4"] and i + 2 < len(tokens)
                            and tokens[i+2] in {"1(disz)-sze3", "1(disz)-[sze3]", "<1(disz)>-sze3"}):
                        return True
        return False

    def _after_la2(self, term):
        """Flag a positive numeral immediately following an unassigned la2."""
        for key in term.get("evidence") or ():
            span = self.spans[key][0]
            i = span["token_start"]
            line = self.lines[span["line"] - 1]
            if i and "la2" in line:
                tokens = re.findall(r"[^ \t]+", _PREFIX.sub("", line.rstrip("\r")))
                if tokens[i-1] == "la2" and re.match(r"[0-9]", tokens[i]):
                    return True
        return False

    def _rate_clause(self, key, phrase):
        # A rate may cite the full amount line or just its final clause.
        if key in self.rate_anchors:
            return True
        for rate in self.rate_anchors:
            clause = self.literal(rate).translate(_MARKS)
            if clause.startswith("gur ") and phrase.endswith(clause):
                if any(s["line"] == t["line"] and s["token_end"] == t["token_end"]
                       for s in self.spans[key] for t in self.spans[rate]):
                    return True
        return False

    def _irrigation(self, entry, m, a, anchors):
        """Distinguish a work sar schedule from a worker-day without solving the account."""
        if self.source not in {"P102516", "P102542"} or a.get("dimension") != "relative_work":
            return False
        units = (a.get("components") or {}).keys()
        if not units or not units <= WORK_SAR.keys():
            return False
        if units & {"sar", "atf:sar"}:
            return True
        # A lone gin needs an explicit rate per ninda and a sar counterpart.
        # The two bare -ta adjustments in P102516 have no adopted denominator.
        den = (m.get("adopted") or {}).get("denominator") or {}
        if (self.source != "P102542" or den.get("dimension") != "length"
                or den.get("components") != {"atf:ninda": "1"}):
            return False
        for other in entry.get("measurements") or ():
            amount = (other or {}).get("adopted") or {}
            if (amount.get("dimension") == "relative_work" and other.get("function") == "amount"
                    and {"sar", "atf:sar"} & (amount.get("components") or {}).keys()
                    and not self.uncertain(other["id"])):
                anchors.extend(other.get("evidence") or ())
                return True
        return False

    def resolve(self, entry, m, a, path):
        d = a.get("dimension")
        native = a.get("native_standard") or {}
        code, name = a.get("standard_ref"), native.get("native_term_id")
        labels = [x for x in (code, name) if x]
        anchors = list(native.get("evidence") or [])
        if code:
            anchors.extend(m.get("evidence") or [])
        exp = m.get("expression") or {}
        keys = [m["id"], (m.get("derivation") or {}).get("id")]
        if path != "/denominator":
            keys.append(exp.get("id"))
            keys.extend(t["id"] for t in exp.get("terms") or [] if t and not t.get("deleted"))
        problem = None
        royal = False
        if code and name:
            problem = "conflicting standards"
        elif code or "native_standard" in a:
            royal = d == "capacity" and (code == "gur_lugal" or (
                name and name.startswith("atf:") and royal_term(unquote(name[4:]))))
            if not royal:
                problem = "unrecognized standard"
                if d == "capacity" and name in {"atf:sze%20lugal", "atf:sze%20lugal-ta"}:
                    problem = "royal grain designation"
        if royal and code == "gur_lugal":
            royal, problem = self._royal_code(anchors)
        if royal and name and unquote(name[4:]) != " ".join(self.literal(k) for k in anchors):
            royal, problem = False, "unverified native designation"
        for field, q in self.targets.get(m["id"], ()):
            if field.startswith("/adopted" + path + "/") and (
                    "standard_ref" in field or "native_standard" in field):
                # A supported explanation of why a designation is absent
                # does not itself impose a use restriction. In particular
                # royal gifts and rations need not use the king's measure.
                absent = (field.endswith("/standard_ref") and not (code or name)
                          and q.get("null_reason") in (None, "not_written")
                          and "permitted_use" not in q.get("impact", ()))
                if q["support"] != "well_supported" or (not (code or name) and not absent):
                    problem = "withheld standard"
        if self._qualified(m, keys):
            problem = "qualified measurement"
        if path != "/denominator" and any(
                t and not t.get("deleted") and t.get("op") == "add" and self._after_la2(t)
                for t in exp.get("terms") or ()):
            problem = "unresolved subtraction"
        rel_ids = []
        if d in ("capacity", None):
            for key in m.get("evidence") or ():
                for rel in self.held_scopes.get(key, ()):
                    rel_ids.append(rel["id"])
                    keys.append(rel["id"])
                    anchors.append(key)
                    if not (code or name):
                        problem = "unresolved standard scope"
        for rel in self.relations.get(entry["id"], []) + self.relations.get(m["id"], []):
            term = (rel.get("value") or {}).get("native_term") or ""
            label = rel.get("native_label")
            if d not in ("capacity", None) and not exceptional(term, d):
                continue
            if label == "royal_rate_standard" and m.get("function") != "rate":
                continue
            if d == "capacity" and exceptional(term, "mass"):
                continue
            rel_ids.append(rel["id"])
            keys.append(rel["id"])
            anchors.extend(rel.get("evidence") or [])
            labels.append(term or label)
            if not d:
                continue
            if (label not in _STANDARD or self.uncertain(rel["id"])
                    or exceptional(term, d) or not royal_term(term)):
                problem = "unresolved standard relation"
            elif rel.get("subject_id") == m["id"] or self.counts[entry["id"]][d] == 1:
                royal = True
        if d == "capacity" and m.get("function") == "amount":
            for other in entry.get("measurements") or []:
                if not other or other.get("function") != "rate" or other.get("adopted"):
                    continue
                for key in other.get("evidence") or []:
                    text = self.literal(key).translate(_MARKS)
                    if re.search(r"\bgur \d+\(gesz2\) \d+\(disz\) sila3-ta\b", text):
                        problem = "unresolved gur qualifier"
                        anchors.append(key)
        if d in ("capacity", "mass"):
            cited = list(m.get("evidence") or []) + anchors
            for ids in (a.get("unit_evidence") or {}).values():
                cited.extend(ids)
            for t in exp.get("terms") or []:
                if t and not t.get("deleted"):
                    cited.extend(t.get("evidence") or [])
                    cited.extend(t.get("unit_evidence") or [])
            for key in dict.fromkeys(cited):
                hit = exceptional(self.literal(key), d)
                if hit:
                    # An adjacent numeric rate can be independent of the amount.
                    if hit[0].startswith("gur ") and "(" in hit[0] and self._rate_clause(key, hit[0]):
                        continue
                    labels.append(hit[0])
                    anchors.append(key)
                    problem = "competing measure"
        if path == "/denominator":
            keys.extend(m["adopted"].get(ref) for ref in ("population_ref", "time_basis_ref"))
        qids = [q["id"] for key in keys for _, q in self.targets.get(key, ())]
        work_sar = self._irrigation(entry, m, a, anchors)
        # A rate can state a labor coefficient without a day conversion.
        # Keep its own basis, including the ten work gin₂ per worker in P111573.
        work_coefficient = False
        if (d == "relative_work" and m.get("function") == "rate"
                and self.supported(m["id"], "/adopted")):
            units = (a.get("components") or {}).keys()
            den = m["adopted"].get("denominator") or {}
            work_coefficient = ((units == {"atf:gurusz"} and not self.workday(m, "gurusz"))
                                or (units == {"atf:gin2"} and den.get("dimension") == "count"))
        return Evidence(tuple(dict.fromkeys(labels)), tuple(dict.fromkeys(rel_ids)), tuple(dict.fromkeys(qids)),
                        tuple(dict.fromkeys(anchors)), bool(royal), problem, work_sar, work_coefficient)
