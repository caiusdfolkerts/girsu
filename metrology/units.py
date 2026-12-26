"""Ur III ratios. Keys are (adopted dimension, exact Girsu unit ID).

Each row gives a unit in the first unit of its table. No ATF parser: even
a plausible spelling outside this list still needs review. See docs/METROLOGY.md.
"""
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType

VERSION = "ur-iii/1"
GUR_LADDER = frozenset(("gur", "barig", "ban2", "sila3"))


@dataclass(frozen=True)
class Rule:
    base: str
    factor: Fraction
    reference: str
    condition: str = "ordinary"


def _rules():
    rules = {}

    def table(dimension, reference, *rows):
        base = rows[0][1].split()[0]
        for factor, names, *guard in rows:
            for unit in names.split():
                key = dimension, unit
                if key in rules:
                    raise ValueError(key)
                rules[key] = Rule(base, Fraction(factor), reference, *guard)

    table("capacity", "Powell IV.5, Brunke 1.1.2.1",
          (1, "sila3 atf:sila3 atf:%5Bsila3%5D atf:sila3%23"),
          ("1/60", "atf:gin2 atf:gin2-ta atf:gin2%23 atf:gin2%21 atf:gin2%21%28KU%29 "
                   "atf:%5Bgin2%5D atf:%5Bgin2 atf:gin2%5D"),
          (10, "ban2 atf:ban2"), (60, "barig"),
          (300, "gur"), (1080000, "atf:guru7 atf:guru7%23"))
    rules["capacity", "atf:ba-ri2-ga"] = Rule("sila3", Fraction(60), "Powell IV B.1e")
    for unit in ("atf:id-gur2", "atf:a2-GAM", "atf:i3-id-gur2", "atf:id-gur2%23",
                 "atf:id%23-gur2%23", "atf:id%23-gur2", "atf:id-%5Bgur2%5D",
                 "atf:id%23-%5Bgur2%5D", "atf:id%5D-gur2", "atf:id-%3Cgur2",
                 "atf:id-%3Cgur2%3E", "atf:%3Cid%3E-gur2%21"):
        rules["capacity", unit] = Rule("sila3", Fraction(1, 30), "Veldhuis 3.2", "messenger oil")
    table("mass", "Powell V, ORACC Weight",
          (1, "gin2 atf:gin2 atf:gin2-ta atf:gin2%23"),
          ("1/180", "atf:sze atf:sze%23 atf:%5Bsze%5D atf:%5Bsze atf:%3Csze%3E"),
          (60, "ma-na atf:ma-na atf:ma-na%23 atf:ma-%5Bna%5D atf:ma-%3Cna%3E atf:%3Cma%3E-na"),
          (3600, "gu2 atf:gu2 atf:gu2-na"))
    rules["mass", "atf:%7CNINDA2x%28SZE.2%28ASZ%29%29%7C"] = Rule(
        "gin2", Fraction(1), "ORACC numref p. 14", "encoded two-thirds")
    for unit in ("atf:sza", "atf:%7Bsza%7D", "atf:%7Bsza%23%7D"):
        rules["mass", unit] = Rule("gin2", Fraction(60), "Jagersma pp. 264–265", "leading mina fraction")
    table("area", "Powell II, ORACC Surface",
          (1, "iku atf:iku"), ("1/100", "sar atf:sar atf:sar%23-ta"),
          ("1/6000", "atf:gin2 atf:gin2-ta atf:gin2%23 atf:%5Bgin2%5D"),
          (6, "esze3 atf:esze3"), (18, "bur3 atf:bur3"),
          (180, "bur'u atf:bur%27u atf:1%28bur%27u%29"),
          (1080, "atf:szar2 atf:%28szar2%29"),
          (10800, "atf:szar%27u atf:%28szar%27u%29"),
          (64800, "atf:szargal atf:%28szargal%29%7Bgal%7D"))
    table("length", "Powell I, ORACC Length",
          (1, "atf:kusz3 atf:kusz3-ta atf:kusz3%23 atf:%5Bkusz3%5D atf:kusz3%5D atf:%5Bkusz3 atf:kusz3-am3"),
          (12, "atf:ninda atf:ninda-na atf:ninda-a atf:%5Bninda-ta%5D atf:ninda-ta atf:ninda%23 atf:%3Cninda%3E atf:%5Bninda atf:%5Bninda%5D"),
          ("1/30", "atf:szu-si atf:szu-si-ta atf:szu%20si"))
    # These abbreviations are licensed by editions of individual plans.
    for unit in ("atf:szu", "atf:szu%23"):
        rules["length", unit] = Rule("atf:kusz3", Fraction(1, 30), "Friberg §2.6.2", "YOS 1, 24")
    rules["length", "atf:n"] = Rule("atf:kusz3", Fraction(12), "Brunke 2012", "Fs Attinger 39–63")
    table("volume", "Powell III, ORACC Volume",
          (1, "sar atf:sar atf:sar-ta"),
          ("1/60", "atf:gin2 atf:gin2-ta atf:gin2%23-ta atf:%5Bgin2-ta"),
          ("1/10800", "atf:sze-ta"))
    table("relative_work", "Englund pp. 124–127, 172–173",
          (1, "worker-day atf:gurusz%20u4%201%28disz%29-sze3 atf:geme2%20u4%201%28disz%29-sze3 "
           "atf:geme2%20gurusz%20u4%201%28disz%29-sze3 atf:u4%201%28disz%29-sze3 "
           "atf:%5Bgeme2%20u4%201%28disz%29-sze3 atf:%5Bgeme2%20u4%201%28disz%29-sze3%5D "
           "atf:geme2%20u4%201%28disz%29-%5Bsze3%5D atf:%5Bu4%201%28disz%29-sze3%5D "
           "atf:gurusz%20u4%201%28disz%29-sze3%23"),
          (1, "atf:gurusz%20u4 atf:geme2%20u4 atf:gurusz atf:geme2", "explicit day"),
          ("1/60", "atf:gin2 atf:gin2%5D", "workday component"))
    # Period names are separate scales. No implied month or year length.
    for names in ("u4 atf:u4 atf:u4%23 atf:u4%5D atf:%5Bu4%5D atf:%5Bu4",
                  "month atf:iti atf:iti%23 atf:%5Biti atf:%5Biti%5D atf:iti-bi",
                  "year atf:mu atf:mu%23 atf:mu-da atf:mu%23-da", "worker-day"):
        table("time", "Englund pp. 124–127", (1, names))
    for name in ("count", "ratio"):
        table(name, "Girsu V1", (1, name))
    for unit in ("atf:igi%201%28u%29%205%28disz%29-gal2-bi",
                 "atf:igi%201%28u%29%205%28disz%29-gal2", "atf:igi-5%28disz%29-gal2"):
        rules["ratio", unit] = Rule("ratio", Fraction(1), "P204523 q48–53", "written reciprocal")
    for unit in ("atf:%5Bgurdub", "atf:gurdub%5D"):
        rules["count", unit] = Rule("atf:gurdub", Fraction(1), "P204092 q1, P340546", "local")
    # Each spelling is a separate, source-local coefficient. No equivalences.
    for dim, reference, names in (
        ("relative_work", "P131513 q34, P123184 q12", "a2 a2%23 a2%21 a2%5D"),
        ("relative_work", "P114487 q1, P380202 q1", "asz asz%40c disz"),
        ("relative_work", "P135588 q35, Englund 2010 p. 106", "%7Bgesz%7Dgaba-tab"),
        ("relative_work", "P203111 q1, P102514 q1–12", "erin2 sza3-gu4 ug3-IL2"),
        ("relative_work", "P102539 q17, P102623 q38–39", "dam-gar3%20ku3-la2 lu2%20sar"),
        ("relative_work", "P109950 q59, P114679 q1", "u4%20tusz-a gurusz%205%28disz%29%20gin2%20u4%201%28disz%29-sze3"),
        ("relative_work", "P105733 q9, P102682 q3, P110578 q1",
         "gu4-gesz-ur3%20u4%201%28disz%29-sze3 gu4%20u4 gu4%20apin"),
        ("area", "P113953 q19, P135219 q1", "GAN2"),
        ("area", "P102527 q105, q123, q147, P210016 q138", "asz ban2 barig"),
        ("length", "P206139 q1–2", "gin2"),
        ("length", "P108412 q2", "mer kur"),
        ("length", "P208476 q9, q22, q38", "NIG2 NIG2%23"),
        ("length", "P202603 q50", "kusz3-tur %5Bkusz3-tur"),
        ("time", "P110974 measure2", "iti%20diri"),
    ):
        for name in names.split():
            unit = "atf:" + name
            rules[dim, unit] = Rule(unit, Fraction(1), reference, "local")
    return MappingProxyType(rules)


RULES = _rules()

# Both the worker-day and the irrigation sar occur under relative_work.
# Only a local work schedule can disambiguate their identically written gin₂.
WORK_SAR = MappingProxyType({
    unit: Rule("sar", Fraction(1, divisor), "Rost pp. 185–186", "irrigation work")
    for unit, divisor in (("sar", 1), ("atf:sar", 1), ("atf:gin2", 60))
})
