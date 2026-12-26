"""Resolve evidence locally. A warning can veto a conversion, never supply a ratio."""
from collections import Counter, defaultdict
from dataclasses import dataclass
import re
from urllib.parse import unquote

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
    r"|2\(barig\)-ta)|lugal libir-ta|ba-an 5\(disz\) sila3-ta)(?!\S)")
_WEIGHT = re.compile(r"(?<!\S)(?:na4[ -]mah-ta|ma-na lugal)(?!\S)")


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


class Context:
    def __init__(self, record, original, messenger_oil=False):
        self.messenger_oil = messenger_oil
        self._texts = {}
        self.dates = {d["id"]: d for d in record["document"].get("dates") or [] if d}
        self.lines = original.decode("utf-8").split("\n")
        self.spans = {x["id"]: x["spans"] for x in record["document"]["evidence"]}
        self.targets = defaultdict(list)
        for q in record.get("qualifications") or []:
            if q:
                for t in q["targets"]:
                    self.targets[t["record_id"]].append((t.get("field", ""), q))
        self.relations = defaultdict(list)
        for rel in record.get("relations") or []:
            if not rel or rel.get("type") != "unclassified":
                continue
            label = rel.get("native_label")
            term = (rel.get("value") or {}).get("native_term") or ""
            if (label not in _STANDARD and not re.search("metrolog|standard", label or "", re.I)
                    and not exceptional(term, "capacity") and not exceptional(term, "mass")):
                continue
            # Explicit scope limits the relation. A null scope is unresolved.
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

    def uncertain(self, *ids):
        return any(q["support"] != "well_supported" for key in ids
                   for _, q in self.targets.get(key, ()))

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
                name and name.startswith("atf:") and unquote(name[4:]).translate(_MARKS) in _ROYAL))
            if not royal:
                problem = "unrecognized standard"
        for field, q in self.targets.get(m["id"], ()):
            if field.startswith("/adopted" + path + "/") and (
                    "standard_ref" in field or "native_standard" in field):
                if not (code or name) or q["support"] != "well_supported":
                    problem = "withheld standard"
        if self.uncertain(*keys):
            problem = "qualified measurement"
        rel_ids = []
        for rel in self.relations.get(entry["id"], []) + self.relations.get(m["id"], []):
            term = (rel.get("value") or {}).get("native_term") or ""
            label = rel.get("native_label")
            if d != "capacity" and not exceptional(term, d):
                continue
            if label == "royal_rate_standard" and m.get("function") != "rate":
                continue
            if d == "capacity" and exceptional(term, "mass"):
                continue
            rel_ids.append(rel["id"])
            keys.append(rel["id"])
            anchors.extend(rel.get("evidence") or [])
            labels.append(term or label)
            if (label not in _STANDARD or self.uncertain(rel["id"])
                    or exceptional(term, d) or term.translate(_MARKS) not in _ROYAL):
                problem = "unresolved standard relation"
            elif rel.get("subject_id") == m["id"] or self.counts[entry["id"]][d] == 1:
                royal = True
        if d in ("capacity", "mass"):
            cited = list(m.get("evidence") or []) + anchors
            for t in exp.get("terms") or []:
                if t and not t.get("deleted"):
                    cited.extend(t.get("evidence") or [])
            for key in dict.fromkeys(cited):
                hit = exceptional(self.literal(key), d)
                if hit:
                    # An adjacent numeric rate can be independent of the amount.
                    if "(" in hit[0] and any(x and x.get("function") == "rate"
                                             for x in entry.get("measurements") or []):
                        continue
                    labels.append(hit[0])
                    anchors.append(key)
                    problem = "competing measure"
        qids = [q["id"] for key in keys for _, q in self.targets.get(key, ())]
        return Evidence(tuple(dict.fromkeys(labels)), tuple(rel_ids), tuple(dict.fromkeys(qids)),
                        tuple(dict.fromkeys(anchors)), bool(royal), problem)
