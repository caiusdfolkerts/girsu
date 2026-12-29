"""Resolve abbreviated locators in earlier catalogues, leaving the citation intact."""
from __future__ import annotations

from collections import defaultdict
import csv
import re
import unicodedata

from .acquire.history_fields import locator
from .acquire.relations_ast_works import BOOKS, NUMBERED, cited, locator_key
from .common import ROOT, compact, normalize, read, status_of
from .work_catalogue import work_families

LEGACY = frozenset(("history", "oracc", "factgrid"))
# A leading Arabic page is conventional in these primary references. Require
# the *same P number* and an explicitly paginated CDLI article in addition.
ARTICLE = re.compile(
    r"(?P<issue>(?:AfO|AION|AJSL|Akkadica|ArOr|ASJ|AuOr|BagM|BAOM|BiOr|BSA|Iraq|JAOS|JCS|JRAS|JSS|"
    r"BBVO|DAA|JEOL|JESHO|JSOR|Kaskal|OMRO|Orient|OrAnt|RA|RevSem|RO|RSO|RT|SEL|ZA|Zinbun)"
    r"\.?\s+\d+(?:[-/]\d+)?|Fs\.? \w+|Care of the Elderly)"
    r"[ ,]+\(?(?:pp?\.?\s*)?(\d+)\s*[-–]\s*(\d+)\)?,?$", re.I)
PAGE = re.compile(r"(?:pp?\.?\s*)?(\d+)(?:[-–](\d+))?(?=$|[\s.,:/])", re.I)
PREFIX = re.compile(r"^([\wÉ.]+(?:\s+(?:\d+(?:[/.-]\d+)*|I/1|Messenger))?)[ ,]+(.+)$")
HLC = {"hlc 1": "bdtns:B005778", "hlc 2": "bdtns:B005779", "hlc 3": "bdtns:B005780"}
CDL = re.compile(r"\b(CDL[BJN]) (\d{4})[/:]\s*(\d+)\b")
# Further structurally delimited references in the older publication-history
# notes. A semicolon or an ampersand in a group of authors is not a locator.
NAMED = re.compile(
    r"(?:(?P<authors>P\. Michalowski|Michalowski|Lau, Robert J\.|Buccellati, G\.|"
    r"Tsouparopoulou|Ward|Jean|Maiocchi & Visicato|Gregoire|Durand|Mayr|"
    r"V\. Scheil|Frayne|Thureau-Dangin|Cros|Mercer|Parpola|Virolleaud, Charles & Lambert, Maurice|"
    r"Virolleaud|Pettinato|Waetzoldt|Jones, Tom B\. & Cooper, Marc|Fischer, C\.|"
    r"C\. Wilcke|Wilcke, Claus),(?: in Stol, M\. & Vleeming, S\. P\., eds\.,| (?P<before>1997),)?\s*)?"
    r"(?P<series>Letters|OTR|Amorites|Seal Cylinders|SITU|TÉL|UNT|CST|NATN|AGGT|NFT|"
    r"Tsouparopoulou diss\.|RIME 3/[12]|Care of the Elderly|"
    r"(?:HSAO|RA|BagM|JESHO|OrAnt\.?|ITT|RT|JSOR|RevSem|AnOr|ASJ|BBVO|Nisaba)\s*\d+)"
    r"(?: ?\((?:Berlin )?(?P<year>\d{4})\)| (?P<diss>2008))?"
    r"(?:[ ,]+|(?=\.))(?P<ref>(?:p\. ?|pl\. ?|no\. ?|tablet |\.)?\d.*)")
MULTIPLE = re.compile(r" [+&] (?=(?:AAICAB|ASJ|HLC|ITT|NATN|CST|RA) (?:\d|p\.))")


def historical(text):
    match = NAMED.fullmatch(text.strip().strip('"'))
    if not match:
        return {}
    return compact(dict(authors=match["authors"], series=match["series"].strip(),
                        reference=match["ref"], year=match["before"] or match["year"] or match["diss"]))


def parts(row, pub, position):
    """Report one locator for each explicitly delimited part, with original offsets."""
    description = pub.get("designation", "")
    if not description:
        return
    if " = " not in description and ";" not in description and MULTIPLE.search(description):
        # A join of texts in separate volumes. A plain 330 & 331 or a
        # parenthetical pair of plate numbers stays with its one work.
        locators = []
        for m in re.finditer(r"[^&+]+", description):
            part = m[0].strip()
            if not re.search(r"\d", part):
                continue
            parsed = (historical(part) or locator(part)) if row["source"] == "history" else {}
            locators.append(dict(start=m.start(), end=m.end(), **parsed))
    elif row["source"] == "history":
        if ";" in description:
            known = {part["start"]: part for part in pub.get("locators", ())}
            locators = []
            for m in re.finditer(r"[^;]+", description):
                if m.start() in known:
                    locators.append(known[m.start()])
                elif parsed := historical(m[0]):
                    locators.append(dict(start=m.start(), end=m.end(), **parsed))
                elif re.fullmatch(r"CatBM [123]", m[0].strip()):
                    locators.append(dict(start=m.start(), end=m.end()))
        else:
            return
    elif row["source"] in ("oracc", "factgrid") and " = " in description:
        locators = []
        offset = 0
        for part in description.split(" = "):
            locators.append({"start": offset, "end": offset + len(part)})
            offset += len(part) + 3
    else:
        return
    for loc in locators:
        start, end = loc["start"], loc["end"]
        if start >= end:
            continue
        yield {**loc, "start": start, "designation": description[start:end],
               "type": "component_reference", "parent_position": position,
               "status": status_of(row, pub)}


def fields(pub):
    label = pub.get("designation", "").strip()
    # In early records '1, 065' was parsed as a single reference in CTPSM.
    # The 1 belongs to the volume title.
    if m := re.fullmatch(r"(CTPSM 1|AuOr\.? Suppl\. 11|TMH NF 1-2)[, ]+(\d+(?: [+&] \d+)?)", label):
        return m.groups()
    # ORACC's qualified sigla name two different books. The suffix is
    # part of the title even if an earlier parser attached it to the number.
    if m := re.fullmatch(r"(DoCu (?:EPHE|Strasbourg))[, ]+(\d+[a-z]?)", label):
        return m.groups()
    if pub.get("series") and pub.get("reference"):
        return pub["series"], pub["reference"]
    if not label:
        return None
    if m := re.fullmatch(r"(RIME 3/[12])(\.\d.+)", label):
        return m.groups()
    if label.startswith("Yale Messenger "):
        return "Yale Messenger", label[15:]
    # A single text number (e.g. HLC 143) is not a volume.
    m = PREFIX.fullmatch(label)
    if not m:
        return None
    name, ref = m.groups()
    if " " in name and normalize(name.split()[0]) in (
            "amherst", "berens", "das", "ebh", "hlc", "mtbm", "nsgu", "obtr",
            "otr", "riaa", "rtc", "set", "snat", "tsdu", "tsu", "tut", "udt", "unt"):
        if normalize(name) not in HLC or not re.match(r"\d", ref):
            return tuple(label.split(None, 1))
    return name.rstrip("."), ref


def words(s):
    folded = unicodedata.normalize("NFKD", s.replace("ı", "i"))
    return set(re.findall(r"[a-z]{3,}", "".join(c for c in folded if not unicodedata.combining(c)).lower()))


def split_locator(text, suffix):
    """Keep the original wording, punctuation and padding of an attested suffix."""
    if suffix:
        for sep in re.finditer(r"[, ]+", text):
            part = text[sep.end():]
            if locator_key(part) == suffix:
                return text[:sep.start()], part
    return None, None


def expanded_label(raw):
    """Only for comparison against a complete, attested reference on this P."""
    for form, expanded in (
            (r"(Babyl\. 3), (pl\. \d+ no\. \d+)", "Babyloniaca 3"),
            (r"(Babyl\. 8), (HG \d+)", "Babyloniaca 8"),
            (r"(CUSAS 40-2) (\d+)", "CUSAS 40/2"),
            (r"(RSO 92), (p\. \d+ no\. \d+)", "RSO NS 92"),
            (r"(LAOS 1) (\d+a\+b)", "LAOS 1")):
        if m := re.fullmatch(form, raw):
            return m[1], m[2], expanded + " " + m[2]


class ReferenceIndex:
    def __init__(self, directory):
        self.by_series = {}
        self.digital = defaultdict(set)
        self.articles = defaultdict(list)
        self.unmarked = defaultdict(set)
        self.collation_pages = set()
        self.attested = defaultdict(set)
        self.locators = {}
        self.suffixes = {}
        self.nsgu = {}
        self.works = {}
        self.present = set()
        for filename in ("cdli_works.jsonl.gz", "bdtns_works.jsonl.gz"):
            path = directory / filename
            if path.exists():
                for w in read(path):
                    self.works[w["key"]] = w
                    if w.get("status") in ("candidate", "unresolved"):
                        continue
                    if number := CDL.search(w.get("designation", "")):
                        self.digital[normalize(number[0])].add(w["key"])
                    if number := re.search(
                            r"Cuneiform Digital Library (Journal|Bulletin|Notes) (\d{4}): *(\d+)",
                            w.get("citation", "")):
                        issue = f"CDL{number[1][0]} {number[2]}/{number[3]}"
                        self.digital[normalize(issue)].add(w["key"])
                        self.present.add((w["key"], issue))
        links = [directory / name for name in ("work_links.jsonl.gz", "cdli_matches.jsonl.gz")]
        self.families = work_families(self.works, (row for path in links if path.is_file() for row in read(path)))
        with (ROOT / "acquire/reference_works.tsv").open(encoding="utf-8") as file:
            for row in csv.DictReader(file, delimiter="\t"):
                key, label = row["key"], row["label"]
                if self.works.get(key, {}).get("designation") == row["designation"]:
                    self.by_series[normalize(label)] = key
                    self.present.add((key, label))
        for label, key in HLC.items():
            if "Haverford Library Collection" in self.works.get(key, {}).get("citation", ""):
                self.by_series[label] = key
                self.present.add((key, label.upper()))

        # The same sigla are independently tabulated for the AST concordance.
        # Add aliases for lookup, and only resolve their more difficult legacy
        # uses below when the same P also carries the work.
        for abbreviation, code in BOOKS.items():
            key = f"bdtns:B{code:06d}"
            if key in self.works:
                self.present.add((key, abbreviation))
        with (ROOT / "acquire/edition_nsgu_works.tsv").open(encoding="utf-8") as file:
            self.nsgu = {r["id"]: r for r in csv.DictReader(file, delimiter="\t") if r["key"]}

    def catalogue(self, row):
        if row.get("status") in ("candidate", "unresolved") or row.get("scope") == "historical":
            return
        pid = row["source_id"]
        for item in row.get("publications", ()):
            key = item.get("key")
            if (key not in self.works or status_of(row, item) not in ("confirmed", "asserted")
                    or item.get("key_status") in ("candidate", "unresolved")
                    or item.get("reference_status") in ("candidate", "unresolved")
                    or item.get("key_issues") or item.get("components")
                    or item.get("key_basis") == "unique author/year in BDTNS bibliography"):
                continue
            self.attested[pid].add(key)
            label = item.get("designation", "")
            if row["source"] == "cdli" and (m := ARTICLE.fullmatch(label)):
                issue = normalize(m["issue"])
                self.articles[(pid, issue)].append((int(m[2]), int(m[3]), key))
                if (ref := item.get("reference")) and ref.isdecimal():
                    self.unmarked[pid, issue, ref].add(key)
            if (row["source"] == "cdli" and item.get("type") == "collation"
                    and (page := re.fullmatch(r"p\.\s*(\d+)", item.get("reference") or ""))):
                self.collation_pages.add((pid, key, page[1]))
            if not label or any(c in label for c in "?=+;"):
                continue
            # One complete reference, including its locator, on this P only.
            if row["source"] == "cdli":
                if ref := item.get("reference"):
                    label = f"{label} {ref}"
                # Secondary CDLI entries can put the complete locator
                # directly in the designation (e.g. Proust TMN 212).
                elif not re.search(r"\d", label):
                    continue
            token = pid, locator_key(label)
            # A label alone is no evidence for where the work ends. Use
            # the explicit locator field only when it is a complete suffix.
            ref = item.get("reference")
            if ref and re.search(r"\d", ref):
                if label.endswith("pl. " + ref):
                    ref = "pl. " + ref
                suffix = locator_key(ref)
                if token[1].endswith(" " + suffix):
                    if self.suffixes.setdefault(token, suffix) != suffix:
                        self.suffixes[token] = None
            # A second key for the same work corroborates the full locator.
            # Competing works, including distinct parts, remain ambiguous.
            earlier = self.locators.setdefault(token, key)
            if self.families.get(earlier) != self.families[key]:
                self.locators[token] = None

    def resolve(self, pid, pub):
        raw = pub.get("designation", "").strip().strip('"')
        if not raw or any(c in raw for c in (";", " = ")) or MULTIPLE.search(raw):
            return
        if not pub.get("series") and (parsed := historical(raw)):
            pub = {**parsed, **pub}
        label, ref = fields(pub) or (None, None)
        if re.fullmatch(r"(?:CatBM|CBT) [123]", raw):
            label, ref = raw, None
        if label == "DAA" and ref and ref.startswith("1, "):
            label, ref = "DAA 1", ref[3:]
        if raw == "edition AuOr. Suppl. 11 (1996)":
            label, ref = "AuOr. Suppl. 11", None
        series = normalize(label or "")
        key = self.by_series.get(series)
        if series == "docu" and ref and not re.fullmatch(r"\d+[a-z]?", ref):
            key = None
        if key and (series != "letters" or "michalowski" in words(pub.get("authors", ""))) and (
                not ref or re.search(r"\d", ref) or re.fullmatch("[A-Za-z]{1,2}", ref)):
            if pub.get("type") == "published_collation" and (pid, key, ref) in self.collation_pages:
                return self._match(pub, key, "same P, reviewed work and explicit CDLI collation page",
                                   label, ref)
            return self._match(pub, key, "reviewed volume or monograph abbreviation", label, ref)
        if (number := CDL.search(raw)) and not CDL.search(raw, number.end()):
            choices = self.digital.get(normalize(number[0]), set()) & self.attested.get(pid, set())
            # Only use the reviewed identification of the numbered article.
            # CDLI's title for note 10 belongs to another note the same year.
            if (normalize(number[0]) == "cdln 2015 10" and
                    self.families.get("cdln:2015:10") != "cdli:1653404"):
                return
            # The five Durham citations substitute Notes for Journal. Keep
            # the supplied wording, never use that journal name as an alias.
            if durham := re.fullmatch(r"CDLN 2015: 3 (§2\.(?:2[2-5]|36))", raw):
                bdt = self.locators.get((pid, locator_key(raw.replace("CDLN", "CDLJ"))))
                cdli = self.locators.get((pid, locator_key("Such-Gutiérrez " + durham[1])))
                if (cdli == "cdli:1777543" and bdt == "bdtns:B006578"
                        and self.families[cdli] == self.families[bdt]):
                    return self._match(pub, cdli, "same P and Durham section in CDLI and BDTNS",
                                       ref=durham[1], issues=[
                                           "Cited as CDLN 2015:3. The Durham edition is CDLJ 2015:3."])
                return
            native = {k for k in choices if k.startswith("cdli:")}
            if len(native or choices) == 1:
                tail = raw[number.end():].lstrip(" ,")
                # The older catalogue can put the article number itself into reference.
                series = pub.get("series") if not tail and pub.get("reference") else number[0]
                return self._match(pub, next(iter(native or choices)), "same P and numbered CDL article",
                                   series, tail)
        if ref and (page := PAGE.match(ref)) and "+" not in ref:
            # A printed text number can also fall inside the article's page
            # span. Check the reviewed designations before using pagination.
            if label in NUMBERED:
                pattern, _, cdli = NUMBERED[label]
                key = f"cdli:{cdli}"
                if re.fullmatch(pattern, ref) and key in self.attested.get(pid, ()):
                    return self._match(pub, key, "same P and reviewed volume and item in CDLI " + str(cdli),
                                       label, ref)
            # In RA 19 the catalogue cites both Jean's pages and individual
            # texts. The same quoted series runs to 121 in a 44-page article.
            # An identical unmarked CDLI reference establishes only the work.
            if self.unmarked.get((pid, series, ref)) == {"cdli:34975"}:
                return self._match(pub, "cdli:34975", "same P, journal, volume and literal CDLI number",
                                   label, ref)
            first, last = int(page[1]), int(page[2] or page[1])
            matches = {k for lo, hi, k in self.articles.get((pid, series), ())
                       if lo <= first <= last <= hi}
            if len(matches) == 1:
                return self._match(pub, matches.pop(),
                                   "same P, serial, volume and page within one CDLI article", label, ref)
        if variant := expanded_label(raw):
            name, number, alternative = variant
            if exact := self.locators.get((pid, locator_key(alternative))):
                return self._match(pub, exact, "same P, reviewed siglum and complete locator", name, number)
        if not re.search(r"\d", raw) or any(c in raw for c in "?+&"):
            return
        text = f"{label} {ref}" if pub.get("series") and ref else raw
        for form in dict.fromkeys((text, raw)):
            token = pid, locator_key(form)
            if exact := self.locators.get(token):
                name, number = split_locator(form, self.suffixes.get(token))
                return self._match(pub, exact, "same P and unique complete catalogue citation", name, number)
        # A checked page table with independent same-P corroboration.
        # Preserve its original locator, including qualifiers and padding.
        result = cited(text)
        if result and (key := result.get("key")) and key in self.attested.get(pid, ()):
            return self._match(pub, key, "same P and " + result["key_basis"],
                               ref=result["reference"], issues=result.get("key_issues"))

    def _match(self, pub, key, basis, label=None, ref=None, issues=None):
        record = self.works[key]
        problems = []
        year = str(pub.get("year", ""))
        # A projected publication date and a dated manuscript are compatible.
        # Other authors or years in the legacy TCTI III entries remain flagged.
        if (key == "cdli:223528" and record.get("year") == "TBD" and year == "2018"
                and {"lafont", "yildiz", "maekawa"} <= words(pub.get("authors", ""))
                and "unpubl. ms. 2018" in self.works.get("bdtns:B007159", {}).get("citation", "")):
            basis += ", all three authors and 2018 manuscript year in BDTNS B007159"
        elif year and record.get("year") and year != str(record["year"]):
            problems.append("year")
        if pub.get("authors") and record.get("authors"):
            if not words(pub["authors"]) & words(" ".join(record["authors"])):
                problems.append("author")
        if key.startswith("bdtns:") and (citation := record.get("citation")):
            if year and year not in citation:
                problems.append("year")
            author = re.split(r'["“«]', citation, 1)[0]
            if author == citation:
                author = citation.split(",", 1)[0]
            if pub.get("authors") and not words(pub["authors"]) & words(author):
                problems.append("author")
        return key, compact(dict(series=label, reference=ref, authors=pub.get("authors"),
                                 year=pub.get("year"), key_basis=basis, key_issues=issues,
                                 key_conflict=problems, key_status="candidate" if problems else "asserted"))

    def supplementary(self, row, pub):
        """Map display references while keeping museum URI assignments untouched."""
        label = pub.get("designation", "")
        if row["source"] in ("bm", "british_review") and not pub.get("key"):
            for pattern, key in BM_REFERENCES:
                if key in self.works and (m := re.fullmatch(pattern, label)):
                    return self._match(pub, key, "reviewed British Museum display citation",
                                       ref=m[1] if m.groups() else None)
        if row["source"] == "relations_culbertson":
            if label == "HLC" and "cdli:17304" in self.works:
                return self._match(pub, "cdli:17304", "Barton, Haverford collection as a whole")
            if label == "RA 57" and pub.get("reference") == "95 3" and "bdtns:B000376" in self.works:
                return self._match(pub, "bdtns:B000376", "Lambert, RA 57, page within pp. 93–97")
            if work := self.nsgu.get(CULBERTSON.get(label)):
                year = pub.get("year_as_cited")
                conflicts = []
                if year and work["year"] and year != work["year"]:
                    conflicts.append("year")
                if pub.get("authors") and not words(pub["authors"]) & words(work["authors"]):
                    conflicts.append("author")
                return work["key"], compact(dict(
                    key_basis="Culbertson Appendix 1, abbreviation and author in NSGU concordance",
                    key_status="candidate" if conflicts or work["key_status"] == "candidate"
                               or label == "Di-tilla" else "asserted",
                    key_conflict=conflicts,
                    title=work["title"], year=work["year"], container=work["container"]))
        return None


BM_REFERENCES = (
    (r"Figulla H H 1961", "cdli:1741846"),
    (r"Sigrist M et al 1996a", "cdli:1660995"),
    (r"Sigrist M et al 2006a", "cdli:1660857"),
    (r"Altavilla 2005a (pp?\.\d+(?:-\d+|, fig\.8a-b)?)", "cdli:1747109"),
    (r"Collon 1982a (\d+|pl\.[A-Z]+)", "cdli:1662824"),
    (r"Frayne, RIME 3/2 (RIM\.E\.3/2\.[.0-9]+)", "cdli:1645537"),
    (r"King, CT 1 (pls\. 8-9)", "cdli:15873"),
)

# The separately cited RevSem 11 article by Virolleaud has pp. 180–186.
# The unqualified Di-tilla references on pp. 2–36 remain candidates for
# the monograph of the same year, as marked in Culbertson's concordance.
CULBERTSON = {
    "RA 8": "ra8", "RA VIII": "ra8", "RA 10": "ra10", "Di-tilla": "dt",
    "Erbrecht": "kl", "L’affranchissement": "szl", "Mendelsohn": "men",
    "ZA NF XI": "zaf", "Huwelijkssluiting": "dav", "Rechtsvergleichende Studien": "kos",
    "Schlußklauseln": "san", "ZA 35": "zak", "Adoption": "dad", "JCS 5": "jcs",
}
