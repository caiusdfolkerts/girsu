"""One isolated Ur III year formula, without catalogue or document-level inference."""
from __future__ import annotations

import csv
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

VERSION = "year-names-v1"
REFERENCE = Path(__file__).with_name("refs") / f"{VERSION}.tsv"
STANDARD: dict[tuple[str, int], str] = {}  # One CDLI-oriented label, for lookup only.
FORMULAS: dict[str, str] = {}  # The matching event family, including following years.


class YearMatch(NamedTuple):
    ruler: str
    year: int | None
    rule: str
    quality: str
    source: str
    basis: str = "formula"


_CHARS = str.maketrans({
    "š": "sz", "ḫ": "h", "ĝ": "g", "ŋ": "g", "ᵈ": "{d}",
    "‑": "-", "–": "-", **dict(zip("₀₁₂₃₄₅₆₇₈₉", "0123456789")),
})
_EDITORIAL = re.compile(r"[\[\]#?!<>⸢⸣⌜⌝⌈⌉˹˺*]")
_KINGS = {"szul-gi": "SH", "amar-suen": "AS", "szu-suen": "SS",
          "i-bi2-suen": "IS", "ur-namma": "UN"}
_ROYAL = re.compile(
    r"^(" + "|".join(_KINGS) + r")"
    r"(?:-nita-kal(?:ag|a)?-ga)?-lugal(?:-e)?"
    r"(?:-uri5(?:-ma(?!-da))?(?:-ke4|-ra)?)?"
    r"(?:(?:-lugal)?-an-ub-da-(?:4|limmu[25])-ba(?:-ke4|-ka)?)?(?=-|$)"
)
_PREFIX = re.compile(r"^(?:([234])-kam-)?us2-sa(?:-a(?!-ra2))?(?:-mu)?-")
_SUFFIX = re.compile(r"-(?:mu-)?(?:([234])-kam-)?us2(?:-sa)?(?:-a)?(?:-bi|-ba)?$")
_DOUBLE = re.compile(r"us2-sa(?:-a)?-mu-us2-sa(?:-a)?-b[ia]")

# Match whole signs, preserving distinctions such as en-am-gal and en-mah-gal.
_VARIANTS = (
    (r"si-ma-(?:\{nu\})?num2(?:\{(?:um|nu-um)\})?", "si-ma-num2"),
    (r"an-sza-(?:an-)?na", "an-sza-an"),
    (r"dumu-mi2", "dumu-munus"),
    (r"mu-ri2-iq", "mu-ri-iq"),
    (r"en-lil2-la2-nin-lil2", "en-lil2-nin-lil2"),
    (r"en-eridu-ga", "en-eridu"),
    (r"en-nun-(?:ne2|na)-amar-suen", "en-nun-e-amar-suen"),
    (r"u4-(?:asz|disz|1)(?:-a|-bi)?", "u4-1-a"),
    (r"ga-esz5", "ga-esz"),
    (r"puzur4-isz-da-(?:ga-an|gan-na)", "puzur4-isz-da-gan"),
    (r"szum2-ma", "sum-ma"),
    (r"ki-masz-ha-ar-szi-hu-ur5-ti", "ha-ar-szi-ki-masz-hu-ur5-ti"),
    (r"za-ab-sze-li", "za-ab-sza-li"),
    (r"ma2-a2-dara3", "ma2-dara3"),
    (r"ma2-gur7-mah", "ma2-gur8-mah"),
    (r"si-mu-(?:(?:ur[45]?|u2)-)?ru(?:-um)?|si-mu-ur4(?:-um)?|szi-mu-ru-um", "si-mu-ru-um"),
    (r"sza3?-asz2?-(?:szu[24]-)?ru(?:-um)?", "sza-asz-ru-um"),
    (r"lu-lu-(?:bu(?:10)?(?:-um)?|bum2)", "lu-lu-bu-um"),
    (r"(?:ar|ur)-(?:bi2?-(?:(?:i3|il6)-)?lum|bil2?-lum|bilum)(?:\{um\})?", "ur-bi2-lum"),
    (r"szi-ma-num2|si-ma-(?:nu-um|a-num2)", "si-ma-num2"),
    (r"hu-hu-uh2-nu-ri", "hu-hu-nu-ri"),
    (r"hu-(?:u4-)?(?:hu|uh[23])-(?:u4-)?nu-(?:ri2?|ru)", "hu-hu-nu-ri"),
    (r"ki-masz2", "ki-masz"),
    (r"ha-ar-szum", "ha-ar-szi"),
    (r"hu-ur[24]?-ti|hur-ti|hu-ru-ti", "hu-ur5-ti"),
    (r"kara2-har", "kar2-har"),
    (r"puzur4-da-gan", "puzur4-isz-da-gan"),
    (r"na-du3-a-mah", "na-ru2-a-mah"),
    (r"dara4", "dara3"),
    (r"bi2-i3-pa3|i3-ib2-pa3", "i3-pa3"),
    (r"ab-zu", "abzu"),
    (r"en-ki-ka", "en-ki"),
    (r"inana", "inanna"),
    (r"en-inanna-unu", "en-inanna-unug"),
    (r"masz2-e3?", "masz-e"),
    (r"(?:i3|ib2|bi2|in)-pad?3", "i3-pa3"),
    (r"(?:ba|in)-(?:a-)?hu[ng](?:-ga2)?", "ba-hun"),
    (r"ba-an?-ku4", "ba-ku4"),
    (r"ba-(?:an-)?tuku?", "ba-tuku"),
    (r"nin-gubalag", "nin-gublaga"),
    (r"nin-lil2-la2", "nin-lil2"),
    (r"nu2-nin-lil2", "na2-nin-lil2"),
    (r"en-nir-zi-an-na", "en-nir-si2-an-na"),
    (r"kam(?:-ma)?-(?:asz(?:-sze3)?|sze3)|kam-ma", "kam"),
    (r"ha-ar-szi-hu-ur5-ti-ki-masz", "ha-ar-szi-ki-masz-hu-ur5-ti"),
    (r"lu-lu-bu-um-si-mu-ru-um", "si-mu-ru-um-lu-lu-bu-um"),
)
_SIGNS = tuple((re.compile(r"(?<![^-])(?:" + p + r")(?=-|$)"), v) for p, v in _VARIANTS)


_READINGS = {
    "karx(te)": "kar", "kar(te)": "kar", "kux(du)": "ku4",
    "puzur4(pu3)": "puzur4", "abzu(|zu.ab|)": "abzu", "dara3(lul)": "dara3",
    "pa3(ru)": "pa3", "szu(tug2)": "szu", "nigin2(si)": "nigin2",
    "nanna(szesz)": "nanna", "suen(en)": "suen", "unu6(te)": "unu6",
    "unux(te)": "unu6", "hun(ku)": "hun", "hux(ri)": "hu",
    "ri(pa)": "ri", "uh2(ud)": "uh2", "ti(igi)": "ti", "li(sza)": "li",
    "mu(iti)": "mu", "du3(ni)": "du3", "ensi2{+si}": "ensi2", "bi(ta)": "bi",
}


def _spelling(raw: str) -> str:
    s = unicodedata.normalize("NFC", raw).lower().replace("ᵏⁱ", "{ki}").translate(_CHARS)
    # Exclude an explicitly excised sign from the comparison key alone.
    # Its brackets still downgrade the match. Do not elide arbitrary gaps.
    s = re.sub(r"<<[a-z][a-z0-9]*>>", "", s)
    s = _EDITORIAL.sub("", s).replace("{}", "")
    s = re.sub(r"\{(?:d|gesz|gisz|ki)\}", "", s)
    s = s.replace("usz-sa", "us2-sa").replace("ús-sa", "us2-sa")
    s = s.replace("bàd", "bad3").replace("-dù", "-du3").replace("má-", "ma2-")
    s = s.replace("en.zu", "suen").replace("ur2i", "uri5").replace("uri2", "uri5")
    s = s.replace("ur-nammu", "ur-namma").replace("kux(kwu147)", "ku4")
    s = s.replace("|bad3.an|", "bad3-an")
    for reading, norm in _READINGS.items():
        s = s.replace(reading, norm)
    s = re.sub(r"kar[2x]\(gan2\)", "kar2", s)
    s = s.replace("1(u)", "10").replace("{isz}", "-isz")
    s = re.sub(r"(?<=\d)\((?:disz|asz)(?:@t)?\)", "", s)
    s = re.sub(r"[\s/:-]+", "-", s).strip("-")
    s = s.replace("-da-gan{an}-", "-da-gan-")
    # In P108468 and P123112 the field also contains an account rubric.
    # Limit this to whole boundary words adjacent to an explicit mu.
    s = re.sub(r"^(?:nig2-ka9|sze(?:-nig2-gal2-la)?)-(?=mu-)", "", s)
    s = re.sub(r"^mu-(?:1-a-kam-mu-)?", "", s)
    s = re.sub(r"-mu-gal2$", "", s)
    # Case endings on endpoints, e.g. ba-du3-ta … ba-hul-sze3.
    if s in {"lugal-e-uri5-ta", "lugal-e-nibru-ta"}:
        return s
    s = re.sub(r"-(?:ta|sze3)$", "", s)
    return re.sub(r"-(ba|bi|du3|hul|pa3)-ka$", r"-\1", s)


def _key(raw: str) -> tuple[str | None, str, int]:
    s = _spelling(raw)
    if _DOUBLE.fullmatch(s):
        return None, "following-only", 0
    # In a temple foundation name, uš can be transcribed us2.
    s = re.sub(r"^us2-(?=(?:e2-)?nin-urta|e2-nin-gub)", "usz-", s)
    # MVN 7 513 and 92, Molina 2023 p. 263. Leave a terminal us2-sa intact.
    if s in {"us2-sa-e2-nin-urta-ki-ba-a-gar", "us2-sa-e2-nin-urta-us2-sa"}:
        s = s.replace("us2-sa-", "usz-", 1)
    if s == "us2-en-inanna-ba-hun-ga2":  # P120139, abbreviated following.
        s = "us2-sa-en-inanna-ba-hun-ga2"
    if s == "dumu-lugal-ke4-us2-sa":  # Nisaba 33, 0910 rev. 2, AMB-05b.
        s = "dumu-lugal-us2-sa"
    # Aleppo 287. Patterson 2018 p. 69 n. 226 explicitly reads the final
    # count as the second defeat. Do not shift counts for other formulas.
    if s == "us2-sa-an-sza-an-ba-hul-a-ra2-2-kam":
        s = "us2-sa-an-sza-an-a-ra2-2-kam-ba-hul"
    n = 0
    while m := _PREFIX.match(s):
        n += int(m[1] or "1")
        s = s[m.end():]
    while m := _SUFFIX.search(s):
        n += int(m[1] or "1")
        s = s[:m.start()]
    king = None
    if m := _ROYAL.match(s):
        king = _KINGS[m[1]]
        if s in (m[1] + "-lugal", m[1] + "-lugal-am3"):
            return king, "lugal", n
        s = s[m.end()+1:]
    elif m := re.match(r"^(amar-suen|szu-suen|szul-gi|i-bi2-suen)(?:-ke4|-e)?-", s):
        king, s = _KINGS[m[1]], s[m.end():]
    s = s.replace("en-u3-nu-gal", "en-unu6-gal").replace("-u3-", "-")
    for pattern, replacement in _SIGNS:
        s = pattern.sub(replacement, s)
    s = re.sub(r"-(?:ba(?:-a|-an)?|mu|mu-ne2?|mu-na|in|i3)-(hul|du3|dim2)(?:-a)?$", r"-ba-\1", s)
    s = re.sub(r"-i3-pa3-(?:da|a)$", "-i3-pa3", s)
    s = re.sub(r"^en-(nanna|inanna)-masz(?:-e)?-(?:ba|i)-pa3$", r"en-\1-masz-e-i3-pa3", s)
    s = re.sub(r"-ba-ab-ku4$", "-ba-ku4", s)
    s = re.sub(r"-ba-ab-dim2$", "-ba-dim2", s)
    s = re.sub(r"-(?:mu|mu-ne|ba(?:-ab?)?)-du8$", "-ba-du8", s)
    s = re.sub(r"-10-la2-1(?=-ba-hul$)", "-10-la2-1-kam", s)
    s = re.sub(r"(?<!a-ra2)-10-la2-1-kam", "-a-ra2-10-la2-1-kam", s)
    # A-ra2 counts the event, never regnal years. Keep the 10−1 writing distinct.
    s = re.sub(r"(a-ra2-(?:10-la2-1|[239]))-asz(?=-|$)", r"\1-kam", s)
    s = re.sub(r"^(a-ra2-(?:10-la2-1|[239])-kam)-(.+?)(-ba-hul)?$", r"\2-\1\3", s)
    return king, s, n


def _candidate(code: str, rule: str, ref: str, n: int) -> YearMatch:
    label = code.lstrip("?")
    if label.startswith("M"):
        label = label[1:]
        source = "Molina 2023 " + label
    elif label.startswith("F"):
        label = label[1:]
        source = "Firth 2013 §§3.2.2–6, 4.4–5"
    elif label.startswith("L"):
        label = label[1:]
        source = "Sollberger 1954–56 p. 15 via Molina 2023 p. 264"
    elif label.startswith("C"):
        label = label[1:]
        source = "Carroué 2000 pp. 167–72 via Molina 2023 p. 268"
    else:
        king = ("UN", "SH", "AS", "SS", "IS").index(label[:2]) + 1
        source = f"CDLI T6K{king} {label[2:].lstrip('0')}"
    if ref.startswith("AMB-"):
        if rule == "Inanna" and n:
            # AMB-10c is specifically the installation, never a bare following.
            source += " A (Molina 2023 pp. 274, 276)"
        else:
            source = "Molina 2023 " + ref[:-1] + chr(ord(ref[-1]) + n)
    elif ref:
        source += ", " + ref
    if n:
        rule += f"+{n}"
    if label.startswith("UN") and label[2].isalpha():
        return YearMatch("UN", None, rule, "unplaced", source)
    ruler, year = label[:2], int(label[2:4])
    if ruler == "IS" and year > 8:
        source += ", cf. Molina 2023 pp. 277–81"
    quality = "possible" if code.startswith("?") or (ruler == "IS" and year > 8) else "established"
    return YearMatch(ruler, year, rule, quality, source)


_INDEX: dict[tuple[str, int], list[tuple[str, str | None, YearMatch]]] = {}


def _load() -> None:
    previous = {"AS": "SH", "SS": "AS", "IS": "SS"}
    with REFERENCE.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            forms = row["formulas"].split("|")
            keys = {_key(s)[:2] for s in forms}
            for n, group in enumerate(row["years"].split(">")):
                body = forms[0].removeprefix("mu ")
                label = "mu " + ("us2-sa " if n else "") + body + " mu us2-sa-bi" * max(0, n-1)
                for code in group.split(","):
                    hit = _candidate(code, row["rule"], row["source"], n)
                    FORMULAS[hit.rule] = label
                    if hit.year and code.lstrip("?").startswith(hit.ruler) and "*" not in code:
                        STANDARD.setdefault((hit.ruler, hit.year), label)
                    # A following year may commemorate the preceding ruler's act.
                    king = previous.get(hit.ruler) if n and hit.year == 1 else hit.ruler
                    for required, key in keys:
                        _INDEX.setdefault((key, n), []).append((king, required, hit))


_load()

with REFERENCE.with_name("year_editions.tsv").open(encoding="utf-8", newline="") as stream:
    _EDITIONS = {(r["source_id"], r["version_hash"], r["date_id"], r["reviewed_form"]): r
                 for r in csv.DictReader(stream, delimiter="\t")}


@lru_cache(maxsize=8192)
def match_year(raw: str | None) -> tuple[YearMatch, ...]:
    """Return all listed candidates for an isolated formula, with or without mu."""
    if not raw:
        return ()
    king, key, n = _key(raw)
    hits = {}
    # Prefer the named variant over a bare abbreviation for the same year.
    entries = _INDEX.get((key, n), ())
    for expected_king, required, hit in sorted(entries, key=lambda x: x[1] is None):
        if king and king != expected_king:
            continue
        if required and required != king:
            continue
        hits.setdefault((hit.ruler, hit.year), hit)
    # A sole terminal mu us2-sa-bi can conceal another following (P132827).
    # Retain CDLI's explicit single-marker parallels SH27* and SH47b.
    postposed = (
        n == 1 and not any(h.rule in {"Kimash+1", "Simurrum-II+1"} for h in hits.values())
        and re.search(r"-mu-us2-sa(?:-a)?-bi$", _spelling(raw))
    )
    foundation = key.startswith("usz-e2-nin-urta") and _spelling(raw).startswith("us2-sa-")
    # Ellipses are literal in the two published fragment keys. They must
    # never act as wildcards, or cancel an arbitrary gap in another name.
    if len(hits) > 1 or _EDITORIAL.search(raw) or "..." in raw or postposed or foundation:
        return tuple(h._replace(quality="possible") if h.year else h for h in hits.values())
    return tuple(hits.values())


def match_source_year(source_id, version_hash, date):
    """Keep the adopted text beside any distinct, passage-bound edition candidates."""
    raw = date.get("year_formula")
    direct = match_year(raw)
    parallel = _EDITIONS.get((source_id, version_hash, date.get("id"), raw))
    if not parallel:
        return direct
    # P110080 has two readings of the place name, each a recognizable
    # formula. Filtering by basis must not turn either into a certainty.
    adopted = tuple(h._replace(quality="possible") for h in direct)
    return adopted + tuple(h._replace(quality="possible", basis="edition",
                                      source=h.source + " + " + parallel["source"])
                           for h in match_year(parallel["edition_form"]))
