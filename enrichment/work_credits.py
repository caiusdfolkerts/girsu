"""Extract missing work credits from the opening of a catalogue citation."""
from __future__ import annotations

from html import unescape
import re
import unicodedata


SURNAME = r"[^\W\d_]+(?:[ ’'\-][^\W\d_]+)*"
INITIALS = r"(?:[A-Z][a-z]?\.-?){1,5}"
PERSON = rf"(?:{SURNAME}|\[Démare\]-Lafont)[,.] (?:{INITIALS}(?: de(?: Liagre)?)?|Ali Hussein)"
BYLINE = re.compile(
    rf"({PERSON}(?:(?:, (?:and )?| and ){PERSON})*)"
    r"(?: \((eds?)\.\)| \[edited by ([^\]]+)\]| \(with the collaboration of ([^)]+)\))?, ")
GIVEN = r"[^\W\d_]+(?:-[^\W\d_]+)*\.?"
LOUVRE_NAME = rf"{SURNAME}, {GIVEN}(?: {GIVEN}){{0,2}}"
LOUVRE = re.compile(rf"({LOUVRE_NAME}(?: ; {LOUVRE_NAME})*|Musée du Louvre)( \(dir\.\))?, ")
QUOTED = re.compile(r'["“]([^"”]+?)(?:["”],|,["”]) ')
YEAR = r"((?:18|19|20)\d{2}(?:[-–/]\d{2,4})?)"

# BDTNS and work-level authorities disagree on the name. Leave both
# transcriptions in their respective sources without choosing a byline.
CONFLICTS = {"bdtns:B005769", "bdtns:B006702", "bdtns:B007252"}
# Some bylines cover separate component works, essayists or the preparation
# of a manuscript. They are credits for the collection, not joint authorship.
CONTRIBUTORS = {"bdtns:B000903", "bdtns:B006832", "bdtns:B007299", "bdtns:B007741"}

# Reviewed bylines from signed contributions, compilations and editions.
# Do not split at the last space or treat a container editor as an author.
BYLINE_SURNAMES = {
    "Agnès Garcia Ventura": ("Garcia Ventura",),
    "Andrea Rebecca Marrocchi Savoi": ("Marrocchi Savoi",),
    "Benno Landsberger": ("Landsberger",),
    "Bertrand Lafont": ("Lafont",),
    "C. H. W. Johns": ("Johns",),
    "Ch. Virolleaud": ("Virolleaud",),
    "Christopher B.F. Walker": ("Walker",),
    "D. J. M. Ngan-Tillard and R. de Boer": ("Ngan-Tillard", "de Boer"),
    "Dominique Ngan-Tillard and R. de Boer": ("Ngan-Tillard", "de Boer"),
    "Elisabeth von der Osten-Sacken": ("von der Osten-Sacken",),
    "Elizabeth Ruth Josie Wheat": ("Wheat",),
    "Erle Leichty": ("Leichty",),
    "Erman Utku Avşar": ("Avşar",),
    "Eva-Maria Huber": ("Huber",),
    "Genouillac": ("Genouillac",),
    "H. de Genouillac": ("de Genouillac",),
    "Hans Neumann": ("Neumann",),
    "Hartmut Waetzoldt": ("Waetzoldt",),
    "Heinrich Zimmern": ("Zimmern",),
    "Ignacio Márquez Rowe": ("Márquez Rowe",),
    "Irving L. Finkel": ("Finkel",),
    "J. Klíma": ("Klíma",),
    "J. Nicholas Reid": ("Reid",),
    "Jonas Sireika": ("Sireika",),
    "Jonathan Taylor and Caroline Cartwright": ("Taylor", "Cartwright"),
    "Jos Wassink": ("Wassink",),
    "Louis Speleers": ("Speleers",),
    "M. David": ("David",),
    "M. Fransos": ("Fransos",),
    "M. San Nicolò": ("San Nicolò",),
    "Magnus Widell": ("Widell",),
    "Manuel Molina": ("Molina",),
    "Marcel Sigrist": ("Sigrist",),
    "Marek Stępień": ("Stępień",),
    "Mariëtte Keuken and Anita Keizers": ("Keuken", "Keizers"),
    "Massimo Maiocchi and Giuseppe Visicato": ("Maiocchi", "Visicato"),
    "Mathilde Touillon-Ricci": ("Touillon-Ricci",),
    "Maurice Lambert": ("Lambert",),
    "Miguel Civil": ("Civil",),
    "Mike Bencur": ("Bencur",),
    "Muazzez Çığ and Hatice Kızılyay": ("Çığ", "Kızılyay"),
    "Ozaki Tohru": ("Ozaki",),
    "P. Koschaker": ("Koschaker",),
    "Palmiro Notizia": ("Notizia",),
    "Palmiro Notizia, Francesco Pomponio": ("Notizia", "Pomponio"),
    "Riccardo Cameli Manzo, Zsombor J. Földi, Szilvia Jáka-Sövegjártó and Martin Etter":
        ("Cameli Manzo", "Földi", "Jáka-Sövegjártó", "Etter"),
    "Richard Firth": ("Firth",),
    "Romualda Urbonavičiūtė": ("Urbonavičiūtė",),
    "Steven J. Garfinkle": ("Garfinkle",),
    "T. Balke": ("Balke",),
    "Tohru Ozaki": ("Ozaki",),
    "Tōru Gomi": ("Gomi",),
    "Walter Sommerfeld": ("Sommerfeld",),
    "Walther Sallaberger": ("Sallaberger",),
    "Wu Yuhong": ("Wu",),
    "М. В. Сологубова": ("Сологубова",),
}


def supplied_surnames(source):
    """Reviewed full bylines and unambiguous inverted names in signed citations."""
    for raw in source.get("authors", ()):
        name = unicodedata.normalize("NFC", raw)
        yield from BYLINE_SURNAMES.get(name, ())
        if name not in BYLINE_SURNAMES and source["dataset"] in ("bdtns", "bdtns_remarks", "reviewed"):
            inverted = re.fullmatch(rf"({SURNAME}), (?:{INITIALS}|{GIVEN}(?: {GIVEN})?)", name)
            if inverted and inverted[1].casefold() != "anonymous":
                yield inverted[1]


def bdtns_credit(key, citation, responsibilities):
    """Read only the leading list. Stop before reviewed books or host editors."""
    m = BYLINE.match(citation)
    if not m:
        # A reviewed exception to the usual inverted form.
        if citation.startswith("E.A. Strand, and M. Cybulska, "):
            return {"authors": ["E.A. Strand", "M. Cybulska"]}, citation.split(", ", 2)[2]
        return {}, ""
    # PERSON accepts either punctuation mark between surname and initials.
    # Use one separator in the parsed credit. Keep the whole source citation.
    names = [re.sub(r"[,.] ", ", ", name.removeprefix("and "), count=1)
             for name in re.findall(PERSON, m[1])]
    tail = citation[m.end():]
    if key in CONFLICTS or tail.startswith(("and ", "et al.", "& ")):
        return {}, tail
    if m[2]:
        return {"editors": names}, tail
    if key in CONTRIBUTORS:
        return {"contributors": names}, tail
    # Explicit, work-level library statements can specify the role of a
    # person whose name appears without a role at the head of the citation.
    if (key == "bdtns:B006707" and len(names) == 2
            and any("assisted by Edwin Norris" in s for s in responsibilities)):
        return {"editors": names[:1], "contributors": names[1:]}, tail
    editors = [s for s in responsibilities
               if re.match(r"(?:\[?edited by\]?|ed\. by|hrsg\. von) ", s, re.I)]
    if editors and all(any(re.search(r"\b" + re.escape(name.partition(",")[0]) + r"\b", s)
                           for s in editors) for name in names):
        return {"editors": names}, tail
    fields = {"authors": names}
    if m[3]:
        fields["editors"] = [m[3]]
    if m[4]:
        fields["contributors"] = [m[4]]
    return fields, tail


def issued(tail):
    """Date of the journal issue or imprint following a delimited title."""
    if m := re.search(rf" \d+(?:[-–/]\d+)? \({YEAR}\) \d", tail):
        return m[1]
    if m := re.search(rf", [^,()\d]+ {YEAR}, pp?\. \d", tail):
        return m[1]
    if m := re.search(rf", {YEAR} \[in Japanese\]$", tail):
        return m[1]


def manuscript_fields(tail):
    """Extract a heading and dated manuscript statement, never a publication year.

    BDTNS places the date either side of the manuscript marker. Require the
    whole remainder to match. Mixed media, open dates and dates of receipt
    remain in the full citation.
    """
    if m := re.fullmatch(rf'(.+?), {YEAR}(?:, unpubl\. ms\.| \[unpubl\. ms\. included in [^]]+\])', tail):
        heading, date = m.groups()
    elif m := re.fullmatch(rf'(.+?), unpubl\. ms\.(?:,? (?:\d+ vols?\., )?{YEAR})?'
                           r'(?: \[sent to [^]]+\])?', tail):
        heading, date = m.groups()
    else:
        return {}
    if (re.search(r'\bunpubl\.|, \d+ vols?\.|, (?:Course |pictured |prepared )', heading)
            or re.search(r', (?:18|19|20)\d{2}[-–\d]*$', heading)):
        return {}
    if heading.startswith(('"', '“')) and not heading.endswith(('"', '”')):
        return {}
    result = {"title": heading.strip('"“”')}
    if date:
        result["manuscript_date"] = date
    return result


def louvre_credit(citation):
    """Keep the exhibition dates separate from the date of the imprint."""
    m = LOUVRE.match(citation)
    if m:
        fields = {"editors" if m[2] else "authors": m[1].split(" ; ")}
        tail = citation[m.end():]
    elif ", cat. exp. (" in citation and not citation.startswith("« "):
        fields, tail = {}, citation
    else:
        return {}
    if title := re.match("« (.+?) », ", tail):
        fields["title"] = title[1]
        return fields
    # Anchor both ends of a monograph imprint. This excludes the journal,
    # volume and pages of articles without a quoted title.
    imprint = tail.partition(", Disponible sur")[0]
    record = re.fullmatch(
        r"(.+?), (Paris|Leipzig|Kiel/Hamburg|Wiesbaden|Grasse|Mariemont|Berlin|"
        r"University Park, PA - London|Gütersloh), ([^,]+), " + YEAR, imprint)
    if not record or record[1].startswith(("«", "Kaskal, ")):
        return fields
    title = record[1].partition(", cat. exp. (")[0].removesuffix(", [Musée du Louvre]")
    if title.startswith("Découvertes en Chaldée, vol. I Texte, vol. II "):
        title = "Découvertes en Chaldée"
    fields.update(title=title, address=record[2], publisher=[record[3]])
    return fields


def carmentis_credit(designation):
    """The Brussels museum supplies a short name and date, then the title."""
    m = re.fullmatch(r"([^0-9]+?) ((?:19|20)\d{2}), (.+)", designation)
    if m:
        result = dict(year=m[2], title=m[3].removesuffix("."))
        if "et al." not in m[1]:
            result["contributors"] = m[1].split(" & ")
        return result
    return {}


def parse_citation(source, authorities, unpublished):
    """Return attested fields from a single credited work. Keep raw text intact."""
    citation = unicodedata.normalize("NFC", source["citation"])
    if source["dataset"] in ("louvre", "paris_louvre"):
        return louvre_credit(citation)
    key = source["key"]
    explicit = [s["responsibility"] for s in authorities
                if s["key"] == key and s.get("responsibility")]
    fields, tail = bdtns_credit(key, citation, explicit)
    if unpublished:
        fields.update(manuscript_fields(tail))
        # A heading may still be explicit when a span is open, a photo
        # date is present or a manuscript was prepared by another scholar.
        if not fields.get("title"):
            heading = re.split(r", (?:unpubl\.|prepared by |[0-9]+ vols?\.|(?:19|20)\d{2}[-–])",
                               tail or citation.removeprefix("Anonymous, "), maxsplit=1)
            if len(heading) == 2 and (tail or citation.startswith("Anonymous, ")):
                fields["title"] = heading[0].strip('"“”')
    if quoted := QUOTED.match(tail):
        fields["title"] = quoted[1]
        if not unpublished and (year := issued(tail[quoted.end():])):
            fields["year"] = year
    elif key == "bdtns:B006390" and not unpublished:
        # A missing opening quotation mark. The closing mark directly
        # precedes the journal name in the reviewed BDTNS citation.
        if tail.startswith('Siegelabrollungen im Römisch-Germanischen Zentralmuseum zu Mainz", Baghdader Mitteilungen'):
            fields["title"] = tail.partition('", Baghdader Mitteilungen')[0]
        if year := issued(tail.partition('", Baghdader Mitteilungen')[2]):
            fields["year"] = year
    return fields


# Alternative dates survive in the sources. These preferences require both
# the precise published citation and a second scoped record with that date.
PRINT_DATES = {
    # (other year, print year, authority, scope, BDTNS ending)
    "bdtns:B000342": ("1957", "1957-1958", "cdli", "work", "18 (1957-58) 104-108"),
    "bdtns:B007488": ("2010", "1996", "cdli", "work", "Leiden 1996, pp. 153-169"),
    "bdtns:B001142": ("2024", "2006", "publication_page", "work", "96 (2006) 269-270"),
    "bdtns:B007576": ("2024", "2015", "k10plus", "host", "Vienna 2015, pp. 15-30"),
    "bdtns:B006348": ("2018", "2003", "publication_page", "work", "9 (2003) 9-31"),
    "bdtns:B001248": ("2003", "2001", "k10plus", "work", "Les Sources, Paris 2001"),
    "bdtns:B000375": ("1963", "1962", "crossref", "work", "55 (1962) 68-69"),
    "bdtns:B000700": ("1988", "1980", "k10plus", "work", "Copenhagen 1980, pp. 77-81"),
    "bdtns:B007479": ("2010", "2009", "k10plus", "host", "Padova 2009, pp. 29-46"),
    "bdtns:B006863": ("2012", "2011", "k10plus", "work", "Oxford 2011, pp. 5-31"),
    "bdtns:B007189": ("1954", "1954-56", "cdli", "work", "17 (1954-56) 10-48"),
}


def prefer_print_date(display, sources):
    accepted = [s for s in sources if s["status"] in ("asserted", "confirmed")]
    for item in accepted:
        rule = PRINT_DATES.get(item["key"])
        if item["dataset"] != "bdtns_works" or not rule:
            continue
        old, printed, registry, scope, ending = rule
        if display.get("year") != old or not item.get("citation", "").rstrip(".").endswith(ending):
            continue
        for other in accepted:
            if (other["source"], other.get("scope", "work"), str(other.get("year"))) == (registry, scope, printed):
                display.update(year=printed, date_basis=dict(edition="print", via=[
                    item["key"], other.get("ref") or other.get("url") or other["key"]]))
                return


# A repository or a digital journal platform may be credited as publisher
# of a digital copy. The original catalogue entry remains available.
REPOSITORIES = frozenset({
    "Heidelberg University Library", "Universitätsbibliothek der Universität Heidelberg",
    "Universitätsbibliothek der Ludwig-Maximilians-Universität München",
    "JSTOR", "CAIRN", "CAIRN.INFO", "PERSEE Program", "Agence Bibliographique de l'Enseignement Supérieur",
})


THESIS = re.compile(
    r", (?P<degree>Ph\.D\. Diss\.?|M\.A\. Thesis|Thèse de doctorat de troisième cycle)"
    r",? (?:soutenue à l')?(?:(?P<school>[^,]+?) )?(?P<year>(?:19|20)\d{2})"
    r"(?: \(Thesis nº [A-Z0-9]+\)| \[in Arabic\])?\.?$")


def dissertation(key, citation):
    """Keep the degree, institution and thesis date separate from repository metadata."""
    m = THESIS.search(citation)
    if not m:
        return {}
    degree = "mastersthesis" if m["degree"] == "M.A. Thesis" else "phdthesis"
    fields = dict(entry_type=degree, year=m["year"])
    school = m["school"]
    if school == "New York Columbia University":
        school = "Columbia University"
    _, title = bdtns_credit(key, citation[:m.start()], [])
    if key == "bdtns:B007225" and title.endswith(", Universidad Complutense de Madrid"):
        title, _, school = title.rpartition(", ")
    if school and re.search(r"\b(?:Universit|Universidad)", school):
        fields["school"] = school
    if title:
        fields["title"] = re.sub(r", \d+ vols?\.$", "", title)
    return fields

# Reviewed CDLI place names in the publisher field, with and without a firm.
PLACES = frozenset((
    "Barcelona", "Berlin", "Bethesda", "Boston", "Heidelberg", "Jerusalem", "Leipzig",
    "Leiden, The Netherlands", "Los Angeles", "Moscow", "Münster", "Naples", "New York (State)",
    "Poitiers", "San Diego", "Turnhout", "Paris", "Chicago", "Chicago, Illinois", "Bethesda, MD",
    "Malibu", "Rome", "Wiesbaden", "London", "Winona Lake, Indiana", "Bethesda, Md.", "Cham",
    "Chicago, Ill.", "Groningen", "Helsinki", "Istanbul", "Kevelaer", "Neukirchen-Vluyn", "Leiden",
    "New Haven", "New York", "Oxford", "Philadelphia", "Roma", "Sabadell-Barcelona", "München",
    "University Park, PA", "Winona Lake, Ind.",
))


def cdli_imprint(statement):
    """Split only unambiguous forms attested in the CDLI bibliography."""
    text = unescape(statement).strip()
    if text in PLACES:
        return [text], []
    if text == "Walter de Gruyter • Berlin • New York":
        return ["Berlin", "New York"], ["Walter de Gruyter"]
    if text == "Leiden ; Boston : Brill":
        return ["Leiden", "Boston"], ["Brill"]
    if text == "EISENBRAUNS Winona Lake, Indiana":
        return ["Winona Lake, Indiana"], ["EISENBRAUNS"]
    if text == "Napoli. Istituto Universitario Orientale di Napoli":
        return ["Napoli"], ["Istituto Universitario Orientale di Napoli"]
    if text == "s.n." or text.startswith("Distributed by "):
        return [], []
    places, firms = [], []
    for part in text.split(" ; "):
        # A comma may qualify a place (e.g. Chicago, Ill.).
        sep = next((s for s in (":", " · ", " . ", ", ") if s in part), None)
        if not sep:
            return [], [text]
        place, firm = (p.strip() for p in part.split(sep, 1))
        if firm in PLACES and place not in PLACES:
            place, firm = firm, place
        if place not in PLACES or not firm:
            return [], [text]
        places.append(place)
        if not firm.startswith("Lithographed by "):
            firms.append(firm)
    return places, firms


def credited_names(display, sources):
    """Expand a byline only from matching full forms in two scoped registries.

    The name list alone supplies no role. A byline supplies the role, order,
    surname and initials. Preserve abbreviated bylines in the source records.
    """
    for pos, short in enumerate(display.get("authors", ())):
        lead = re.fullmatch(rf"({SURNAME}), ((?:[A-Z]\.)+)", short)
        if not lead:
            continue
        family, initials = lead[1], lead[2].replace(".", "")
        versions = {}
        for record in sources:
            if (record.get("dataset") != "bibliography" or record["scope"] != "work"
                    or record["status"] not in ("confirmed", "asserted") or not record.get("ref")):
                continue
            for name in record.get("names", ()):
                if name.startswith(family + ", "):
                    given = name.removeprefix(family + ", ")
                elif name.endswith(" " + family):
                    given = name.removesuffix(" " + family)
                else:
                    continue
                if (not given.startswith(initials[0]) or given == lead[2]
                        or not re.fullmatch(r"[^\W\d_]+(?: [^\W\d_]+\.?)*", given)):
                    continue
                versions.setdefault(given, {})[record["source"]] = record["ref"]
        if len(versions) != 1:
            continue
        given, identifiers = next(iter(versions.items()))
        if (len(identifiers) < 2 or len(given.split()[0]) < 2 or
                "".join(s[0] for s in given.split()) != initials):
            continue
        # The display and the verbatim source may initially share a list.
        display["authors"] = list(display["authors"])
        full = family + ", " + given
        display["authors"][pos] = full
        display.setdefault("credit_basis", []).append(dict(byline=short, name=full,
            status="asserted", via=sorted(identifiers.values())))


# The volume contents (Tamburello IV, p. 1547 and Leichty, p. 259) and
# the contemporary review of 'Atiqot 4 (Syria 44, p. 424) support these
# sequences. Never sort a byline by a library's order of name headings.
REVIEWED_ORDER = {
    "publication_page:https://arpi.unipi.it/handle/11568/1035568": (
        "bdtns:B001114", ["Notizia, Palmiro", "Mander, Pietro"],
        ["Pietro Mander", "Palmiro Notizia"], "Mander, P., and Notizia, P., "),
    "crossref:10.1163/9789047408239_025": (
        "bdtns:B000906", ["Wasilewska, Ewa", "Owen, David I."],
        ["Owen, D.I.", "Wasilewska, E."], "Owen, D.I., and Wasilewska, E., "),
    "openalex:W601338720": (
        "bdtns:B000392", ["Artzi, Pinhas", "Levy, Selim J."],
        ["Salim Levy", "Pinḥas Artzi"], "Levy, S., and Artzi, P., "),
}


def reviewed_credits(display, sources, terms):
    """Reconcile the credited pair without changing any witness or its spelling."""
    authors = display.get("authors", ())
    if len(authors) != 2 or not display.get("title") or not display.get("year"):
        return
    work = [s for s in sources if s["scope"] == "work" and s["status"] in ("asserted", "confirmed")]
    citations = {s["key"]: s["citation"] for s in work if s["dataset"] == "bdtns_works" and s.get("citation")}
    records = {s["ref"]: s for s in work if s["dataset"] == "bibliography" and s.get("ref")}

    def credit(kind, names, via, detail, **roles):
        display.update(authors=names, **roles)
        display.setdefault("credit_basis", []).append(dict(kind=kind, byline=" and ".join(authors),
            name=" and ".join(names), status="asserted", via=via, detail=detail))

    for ref, r in records.items():
        if (r.get("year") != display["year"] or r.get("title", "").casefold() != display["title"].casefold()
                or r["source"] != ref.partition(":")[0]):
            continue
        if r["source"] == "cdli_article":
            # The article itself must give both exact names in the other
            # order. A reference to a different study in the article fails.
            issue = f'cdlb/{r["year"]}-{r.get("issue")}'
            if (ref == "cdli_article:" + issue and r.get("url") == "https://cdli.earth/articles/" + issue
                    and r.get("issue") == display.get("issue") and authors[0] != authors[1]
                    and all(name.count(", ") == 1 for name in authors)
                    and r.get("names") == [" ".join(reversed(n.split(", "))) for n in authors[::-1]]):
                credit("order", authors[::-1], [ref], "The article byline gives this order.")
                if (r["key"] == "bdtns:B007324" and issue == "cdlb/2023-3"
                        and display.get("designation") == "Molina CDLB 2023/003"
                        and r["key"] in terms.get(("abbreviation", "CDLB 2023/3", "work", "asserted"), ())):
                    display["designation"] = "CDLB 2023/3"
                return
        if ref in REVIEWED_ORDER:
            key, previous, names, opening = REVIEWED_ORDER[ref]
            if (r["key"] == key and r.get("names") == names and authors == previous
                    and citations.get(key, "").startswith(opening)):
                credit("order", authors[::-1], [key, ref], "The cited work and BDTNS agree on this order.")
                return
        if (ref == "medra:10.2143/BIOR.75.3.3285888" and r["key"] == "bdtns:B007554"
                and r.get("names") == ["NGAN-TILLARD, D.J.M.", "DE BOER, R."]
                and authors == ["D. J. M. Ngan-Tillard", "R. Boer"]
                and citations.get(r["key"], "").startswith("Ngan-Tillard, D.J.M., and de Boer, R., ")):
            credit("particle", [authors[0], "R. de Boer"], [r["key"], ref],
                   "The DOI registration and BDTNS preserve the surname de Boer.")
            return

    # Read the responsibility statements, not the order of the library
    # access points. The existing CDLI name/year searches remain valid.
    if display.get("contributors"):
        return
    tel = records.get("k10plus:113706403X", {})
    if (authors == ["Lambert, Maurice", "Virolleaud, Charles"] and not display.get("editors")
            and display["year"] == "1968" and display["title"].startswith("Tablettes économiques de Lagash")
            and tel.get("key") == "bdtns:B000414" and tel.get("responsibility") == "par Charles Virolleaud"
            and "par Charles Virolleaud. Ouvrage publié par M. Lambert," in citations.get("bdtns:B000414", "")):
        credit("roles", authors[1:], [tel["key"], tel["ref"]],
               "Charles Virolleaud made the tablet copies. The title credits Maurice Lambert with their publication.",
               editors=authors[:1])
    # CDLI also credits Cros as editor. The title page does not exclude
    # that role, so retain it alongside its explicit contribution statement.
    nft = records.get("k10plus:137368356", {})
    if (authors == ["Cros, Gaston", "Thureau-Dangin, François"] and display["year"] == "1910"
            and nft.get("key") == "bdtns:B000049" and nft.get("title") == display["title"]
            and nft.get("names") == ["Cros, Gaston", "Heuzey, Léon Alexandre", "Thureau-Dangin, François"]
            and nft.get("responsibility") == "par Gaston Cros. Publiées avec le concours de Leon Heuzey, François Thureau-Dangin"
            and "publiées avec le concours de Léon Heuzey, Fçois Thureau-Dangin," in citations.get("bdtns:B000049", "")):
        credit("roles", authors[:1], [nft["key"], nft["ref"], "https://archive.org/details/nouvellesfouille00crosuoft"],
               "Gaston Cros wrote the report. Léon Heuzey contributed the archaeological work "
               "and François Thureau-Dangin the epigraphy.", contributors=nft["names"][1:])
        terms["author_year", "Heuzey 1910", "work", "asserted"].add(nft["key"])
