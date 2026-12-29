"""Bibliographic identities. A source's *citation* ID need not identify a work."""
from __future__ import annotations

import csv
import hashlib
import re
from urllib.parse import parse_qs, urlsplit
from .access import scan_url
from .comment_references import comment_references
from .common import CONFIDENCE, ROOT, compact, normalize, status_of
from .locators import HLC_REGISTER, compact_location, leiden_item, printed_location
from .references import HLC, LEGACY, parts

# Catalogues of publication records are independent of per-tablet evidence.
WORK_TABLES = frozenset(('cdli_works', 'bdtns_works', 'work_links', 'literature', 'bibliography',
                         'afo_articles', 'cdli_bibliography', 'cdli_matches'))
KYOTO = 'bdtns-abbrev:kyoto-2000'  # internal designation, no supplied B number


def citation_key(text):
    return 'citation:' + hashlib.sha256(text.encode()).hexdigest()[:24]


def reviewed_heading(row, pub):
    """Keep the article's catalogue heading apart from a different cited item.

    CDLI 19761 lists P112391 under 47 54 and P135253 under 47 57.
    The printed inventory (p. 45) distinguishes grain and beverages.
    """
    if (row["source"] != "cdli" or row["source_id"] != "P135253"
            or pub.get("key") != "cdli:19761" or pub.get("link_id") != 276487388
            or pub.get("bibtexkey") != "Mercer1930JSOR14" or pub.get("type") != "history"
            or pub.get("designation") != "JSOR 14, 47 54" or pub.get("reference") != "47 57"):
        return
    return dict(pub, designation="JSOR 14 (pp. 45–50)", series="JSOR 14",
                source_designation=pub["designation"],
                locator_basis="CDLI 19761 assigns no. 54 to P112391 and cites no. 57 on P135253. "
                              "BDTNS 007046 also gives p. 47 no. 57.")


def reviewed_scans(db):
    """Lift only examined carriers with an accepted, currently present page witness.

    An unrelated study can quote the same item. Neither that study nor a
    title mentioned in its bibliography gains the other's digital edition.
    """
    with (ROOT / "acquire/work_scans.tsv").open(encoding="utf-8", newline="") as stream:
        for rule in csv.DictReader(stream, delimiter="\t"):
            wanted = set(rule["sources"].split(","))
            for hit in db.execute("""
                    SELECT c.id,c.evidence_id,c.url,e.source,e.source_id
                    FROM citation c JOIN evidence e ON c.evidence_id=e.id
                    WHERE c.work_key=? AND c.status IN ('confirmed','asserted')
                    AND c.key_status IN ('confirmed','asserted') AND c.url IS NOT NULL
                    AND c.type IS NOT 'reported_reference' ORDER BY c.id""", (rule["key"],)):
                source = hit["source"]
                if source not in wanted or scan_url(hit["url"]) != rule["url"]:
                    continue
                witness = dict(evidence_id=hit["evidence_id"], source_id=hit["source_id"],
                               citation_id=hit["id"], url=hit["url"])
                link = compact(dict(url=rule["url"], scope=rule["scope"], kind=rule["kind"],
                    part=rule["part"], basis=rule["basis"], status="asserted", witness=witness))
                yield dict(key=rule["key"], source=source, scope="work", status="asserted", links=[link])
                wanted.remove(source)
                if not wanted:
                    break


def enclosing_doi(row, key, registrations):
    """Keep the DOI for a book or a sequence of versions off the individual work."""
    source, details = row["source"], row.get("details", {})
    if source in ("zenodo", "zenodo_studies"):
        deposit = details.get("deposit")
        record = registrations.get(source, {}).get(deposit, {})
        doi = record.get("concept_doi")
        if (doi and key == "doi:" + record.get("doi", "") == "doi:10.5281/zenodo." + str(deposit)
                and re.fullmatch(r"10\.5281/zenodo\.\d+", doi) and doi != record["doi"]
                and details.get("concept_doi", doi) == doi):
            return "concept_doi", doi, "versions"
    if source == "paris_babylone" and (doi := details.get("volume_doi")):
        if details.get("publisher_url") == "https://doi.org/" + doi:
            return "doi", doi, "host"


def work_key(pub):
    """Retain the native key on the citation even when using another navigation key.

    ORACC and FactGrid identify individual occurrences. Louvre bibliography rows
    have a local sequence number and a full citation. Aggregate equality of the
    full string only. The citation: prefix is internal, never a museum identifier.
    """
    key = pub.get('key', '')
    if (not key and pub.get('authors') == 'Maekawa, K.' and pub.get('year') == '2000'
            and pub.get('designation') in ('Kyoto 2000', 'Kyoto 2000 no. 5')):
        return KYOTO
    prefix = key.partition(':')[0]
    if prefix in ('oracc', 'factgrid') or key == 'bm:bibliography:10121' or (
            pub.get('components') and pub.get('key_scope') == 'image credit'):
        return None
    if prefix == 'louvre':
        if text := pub.get('citation'):
            return citation_key(text)
        return None
    if prefix in ('bior', 'mesopoil', 'soas', 'aggt', 'doi', '') and pub.get('doi'):
        return 'doi:' + pub['doi'].lower()
    if prefix == 'oip138' and pub.get('designation') == 'OIP 138, Appendix B':
        return 'bdtns:B006362'
    if key == 'carmentis:KMKG&lang=fr':
        # The trailing interface language is shared by many records.
        ids = parse_qs(urlsplit(pub.get('url', '')).query).get('docid', [])
        return 'carmentis:' + ids[0] if len(ids) == 1 and ids[0] else None
    if not key and pub.get('title') and pub.get('authors') and pub.get('year'):
        if m := re.match(r'https://www\.academia\.edu/(\d+)/', pub.get('url', '')):
            return 'academia:' + m[1]
        if m := re.fullmatch(r'N\.A\.B\.U\. (\d{4})/\d+ no\. (\d+)', pub.get('designation', '')):
            return f'nabu:{m[1]}:{m[2]}'
        if pub.get('citation'):
            return citation_key(pub['citation'])
        if pub.get('designation') and pub.get('url'):
            # Shared download URLs can cover a book with several chapters.
            fields = ('authors', 'year', 'title', 'designation')
            # A BDTNS tablet page identifies the witness to a citation.
            if not re.fullmatch(r'https://bdtns\.cesga\.es/catalogo_directo_new\.php\?numBDTS=\d{6}',
                                pub['url']):
                fields += ('url',)
            return citation_key('\n'.join(str(pub[t]) for t in fields))
    return key or None


def reference_labels(pub, source=None):
    """Index the reported designation verbatim and its cited locator, where separate."""
    name = pub.get('designation')
    ref = pub.get('reference')
    if source == "cdli" and pub.get("key") == "cdli:19761" and pub.get("source_designation"):
        yield pub["source_designation"]
        yield f"{pub['source_designation']} {ref}"
    if source == "cdli" and (position := compact_location(source, pub.get("key"), ref)):
        if journal := re.fullmatch(r"((?:RA|JSOR) \d+) \(pp\. \d+[-–]\d+\)", name or ""):
            yield f"{journal[1]} p. {position['page']}"
            yield f"{journal[1]} {printed_location(position)}"
            if "item" in position:
                yield f"{journal[1]} no. {position['item']}"
    if source == "cdli" and pub.get("source_field") == "details.cdli_comments":
        yield pub["locator_source"]
    if source == "europe_omro" and (entry := leiden_item(source, pub.get("key"), ref)):
        # A journal volume is not a work key. Attach the exact coordinate
        # to the Leiden edition, leaving the journal label unqualified.
        page = f"OMRO {entry.volume} p. {entry.pages}"
        yield page
        yield f"{page} no. {entry.number}"
        if "-" in entry.pages:
            pages = f"OMRO {entry.volume} pp. {entry.pages}"
            yield pages
            yield f"{pages} {entry.number}"
            yield f"{pages} no. {entry.number}"
    if source == "literature_pages" and pub.get("type") == "scan_locator":
        if pub.get("key") == "cdli:1649743" and pub.get("printed_label"):
            yield "Comptabilité " + pub["printed_label"]
        # A parent key may span several separately paginated scans.
        series = {"cdli:17304":"HLC", "cdli:17906":"ITT", "cdli:18242":"ITT"}.get(pub.get("key"))
        if series and pub.get("part"):
            for key, prefix in (("printed_page","p."),("printed_plate","pl.")):
                if pub.get(key):
                    yield f"{series} {pub['part']} {prefix} {pub[key]}"
    if source == "reviewed" and pub.get("key") == "cdli:17304" and (
            entry := HLC_REGISTER.fullmatch(ref or "")) and entry[5].isdigit():
        yield f"HLC {entry[4]} (pl. {entry[5]})"
        yield f"HLC {entry[1]} {entry[4]} (pl. {entry[5]})"
    if name:
        yield name
        if ref and str(ref).strip() and normalize(str(ref)) != normalize(name):
            if (pub.get('key') or '').startswith('cdli:'):
                # MVN 2, 2 has two numbers, DAS 120 already contains its locator.
                if normalize(str(ref)).startswith(normalize(name) + ' '):
                    yield str(ref)
                elif source == 'cdli' or not normalize(name).endswith(' ' + normalize(str(ref))):
                    yield f'{name} {ref}'
    if pub.get('abbreviation') and ref:
        yield f"{pub['abbreviation']} {ref}"
        if source == "bdtns" and pub.get("key") == "bdtns:B000483" and (
                omro := re.fullmatch(r"(p\. \d+) no\. \d+", ref)):
            yield f"{pub['abbreviation']} {omro[1]}"
        if source == 'edition_suter' and pub.get('table_number') == 2:
            yield pub['abbreviation'] + ' ' + str(ref).rsplit(', ', 1)[-1]
        # A page range and a numbered text can share a locator. Expose the
        # explicitly numbered item as a lookup term, preserving the full form.
        if m := re.fullmatch(r'pp?\.\s*\d+(?:[-–]\d+)?,?\s+(no\. \d+[a-z]?\*?)', str(ref)):
            yield f"{pub['abbreviation']} {m[1]}"
    if pub.get('series') and ref:
        series = pub['series']
        if (pub.get('key') or '').startswith('ebl:') and pub.get('series_number'):
            series += " " + str(pub['series_number'])
            if not re.match(r"(?:no|pp?|pl)\.\s*\d", ref):
                return
        yield f"{series} {ref}"
    if source == "istanbul_itt" and name and ref:
        # The publication key covers both fascicles. Supply a short
        # fascicle-specific label only from the actual printed entry.
        if re.fullmatch(r"ITT II/[12]", name) and (m := re.fullmatch(
                r"(p\. \d+|pp\. \d+[-–]\d+|Appendix), no\. (\d+)", ref)):
            yield f"{name} {m[1]}" if m[1] != "Appendix" else f"{name} Appendix, {m[2]}"
            yield f"{name} {m[2]}"
            yield f"{name} no. {m[2]}"


def key_status(row, pub):
    status = status_of(row, pub)
    if pub.get('key_status'):
        status = max(status, pub['key_status'], key=CONFIDENCE.index)
    elif pub.get('key_basis') == 'unique author/year in BDTNS bibliography':
        status = max(status, 'candidate', key=CONFIDENCE.index)
    return status


def extra_citations(row):
    """Per-item publications recorded outside the normalized bibliography fields."""
    if row["source"] == "cdli":
        yield from comment_references(row)
    if row["source"] == "edition_oip104":
        # The main citation consolidates references but links to a single
        # PDF leaf. Index the other attested locations with their own URLs.
        main = row["publications"][0]
        for item in row["details"]["locations"]:
            if item["url"] == main["url"]:
                continue
            topic, group = item["topic"], item.get("printed_group")
            role = {"§5.3 concordance": "concordance", "§8.3 sale table": "table"}.get(topic, "discussion")
            yield compact(dict(key=main["key"], type=role, reference=f'p. {item["page"]}',
                               designation="OIP 104", topic=topic, url=item["url"],
                               scope="group_reference" if group else "record",
                               status="asserted", reference_scope=group,
                               locator_status="qualified in print" if item.get("qualification") else None))
    if row["source"] in ("american_haverford", "reviewed"):
        # Barton has a single sequence of text numbers but three
        # separately paginated registers. Index the printed part of
        # each entry, never all parts of a compound CDLI designation.
        for pub in row.get("publications", ()):
            if pub.get("key") != "cdli:17304" or pub.get("designation") != "HLC":
                continue
            match = HLC_REGISTER.fullmatch(pub.get("reference") or "")
            if not match or status_of(row, pub) not in ("asserted", "confirmed"):
                continue
            part, ref, page, number, plates = match.groups()
            if row["source"] == "american_haverford":
                expected = dict(part=int(part), page=int(page), number=number,
                                plates_as_printed=list(map(int, plates.split(", "))))
                entries = row.get("details", {}).get("register", ())
                if sum(all(r.get(k) == v for k, v in expected.items()) for r in entries) != 1:
                    continue
            name = "HLC " + part
            yield dict(type="work_locator", key=HLC[name.lower()], designation=name,
                       reference=ref, plates=plates.split(", "), url=pub["url"], status="asserted",
                       locator_source=pub["reference"])
    if row["source"] == "american_nies" and row.get("publications"):
        # Errata in the register, translation and text can refer to the
        # same number. Give each its own locator without creating an edition.
        pub = row["publications"][0]
        for note in row.get("details", {}).get("corrections", ()):
            if pub.get("key") != "cdli:43123":
                raise ValueError(f"Unidentified UDT correction on {row['source_id']}")
            item = pub["reference"].split(",", 1)[0]
            loc = f"{item}, p. {note['page']}, {note['section']}"
            if lines := note.get("lines"):
                loc += (", ll. " if "," in lines else ", l. ") + lines
            yield compact(dict(key=pub["key"], designation=pub["designation"],
                               reference=loc, type="correction", url=note["url"],
                               page=note["page"], section=note["section"], lines_discussed=lines,
                               status=status_of(row, pub)))
    if row["source"] in LEGACY:
        for index, pub in enumerate(row.get("publications", ())):
            yield from parts(row, pub, index)
    if row['source'] == 'literature_pages' and (number := row.get('publication_id')):
        details = row.get("details", {})
        fields = {k:v for k,v in details.items()
                  if k in ('part','section','printed_page','printed_plate','historical_note')}
        ref = row.get("reference")
        if number in (8213, 13235) and details.get("printed_secondary_label"):
            fields.update(printed_item=details["printed_item"],
                          printed_secondary_label=details["printed_secondary_label"])
        if number == 1649743 and fields.get("section") in ("transcription", "translation"):
            entries = details.get("entries", ())
            if len(entries) == 1 and re.fullmatch(r"[IVXL]+", entries[0].get("label", "")):
                fields["printed_label"] = entries[0]["label"]
        if number == 17304 and fields.get("printed_page") and ref in (
                "HLC 125 (pl. 095)", "HLC 183 (pl. 108)"):
            # The annotation, translation and erratum identify the text
            # independently of the disputed plate in CDLI's locator.
            item = ref.split()[1]
            if details.get("number") == item or [r["number"] for r in details.get("corrections", ())] == [item]:
                fields["source_reference"] = ref
                ref = item
        yield compact(dict(key='cdli:'+str(number), reference=ref,
                           type='scan_locator', url=row.get('url'), status=row['status'], **fields))
    if row['source'] == 'relations_keibi' and row.get('details', {}).get('key') == 'keibi:38:287':
        # A summary giving an inventory/accession pair is a different
        # bibliographic object from the article that it indexes.
        summary = row['details']
        yield dict(key=summary['key'], designation='KeiBi 38:287', citation=summary['credit'],
                   reference=summary['reference'], type='register_entry',
                   work_url=row['url'], url=row['url'], status=row['status'])
    if row['source'] == 'bdtns':
        for i, pub in enumerate(row.get('publications', ())):
            if (pub.get('abbreviation') == 'Kyoto 2000' and pub.get('key_scope') == 'individual entry'
                    and pub.get('key_status') == 'confirmed' and pub.get('authors') == 'Maekawa, K.'
                    and pub.get('key_evidence', {}).get('source_id') == row['source_id']):
                yield dict(key=KYOTO, designation='Kyoto 2000', authors=pub['authors'], year=pub['year'],
                           type='work_locator', reference=pub['reference'], via_key=pub['key'],
                           url=row['url'], status='asserted')
            for entry in pub.get('components', ()):
                yield {**entry, 'type': 'component_reference', 'parent_position': i,
                       'status': max(status_of(row, pub), status_of(row, entry), key=CONFIDENCE.index)}
    for r in row.get('resources', ()):
        for number in r.get('publication_ids', ()):
            if str(number).isdigit() and row['source'] == 'cdli_media':
                yield compact(dict(key='cdli:'+str(number), type='asset_publication',
                                   asset_id=r['asset_id'], url=r.get('url'),
                                   status=status_of(row, r)))


def page_range(s):
    """A final (journal) or marked (chapter) page range, never a date interval."""
    m = re.search(r'(?:\(\d{4}(?:[-/]\d+)?\)|\bpp\.)\s*(\d+)\s*[-–—]\s*(\d+)\.?\s*$', s)
    return (int(m[1]), int(m[2])) if m else None
