"""Source-specific distinctions in the historical CDLI catalogue."""

from __future__ import annotations

import re

from ..common import compact

UNKNOWN = {'?', 'check', 'nn', 'nd', 'xxx', 'unknown', 'uncertain', 'unclear', '—', '–',
           'anonymous', 'missing designation', 'no accession no.', 'not listed in sicat'}
CAVEAT = re.compile(r'\b(?:wrong|incorrect|error|misnumbered|mislabelled|mistakenly|'
                    r'mistake|does not exist|not published in|cannot be correct|'
                    r'does not correspond|not corresponding)\b', re.I)
QUESTIONABLE = re.compile(r'\?|\b(?:possibly|probably|presumably|uncertain|missing|'
                          r'no record of ownership|duplicate|forthcoming|unusable|destroyed)\b', re.I)
INCOMPLETE_NO = re.compile(r'^(?:anonymous [0-9]{6}\s*\??|—.*|.*[—–]\s*\??|'
                           r'.*\b(?:nn|xx)\b.*|Harding-Smith)$', re.I)
FORMER = re.compile(
    r'(?:^was:? |^previously |\bno\. |\()'
    r'((?:Amherst|Pinches|AF|ZRL|Schollmeyer) V?[0-9]+|SM [0-9.]+bis|Clark collection [0-9/Y.]+)'
    r'(?=$|[,;)])')
# Only extract item locators when series and locator are structurally distinct.
# Punctuation, zero padding and qualifiers are also retained in the source field.
SERIES = re.compile(r'^(?P<series>(?:TCTI|MVN|PPAC|ITT|Nisaba|BPOA|SAT|ASJ|CT|RA|HSS|'
                    r'TCS|TLB|OrAnt\.?|Hermitage|JCS|TCL|TCT-SAMA|CM|CUSAS|TÉL|ZA|RTC|'
                    r'MCS|CCL|QNAR|SVS|NG|BagM|AnOr\.?|Sel|SEL|AOAT|AUCT|AAICAB|'
                    r'AfO|CBT|UCP|TMH|BSA|AOS|AS|YOS|CTMMA|BCT|NABU|BBVO|CBCY|JSS|'
                    r'JAC|JAOS|AION|FT|Orient|RT|RLA|MDP|SANTAG|Zinbun|LAOS|BAOM|AuOr|'
                    r'Anadolu Arastirmalari|Atiqot|Kaskal|OMRO|TMH NF|Ontario|Iraq|TIM|'
                    r'AJSL|PDT|RO|VS|CatBM|TBM|RevSem|HSAO|OLZ|AJA|BiOr)'
                    r'\s+[0-9]+(?:[/.-][0-9]+)*)\s*,\s*(?P<item>[^;]+)$')
SIMPLE = re.compile(r'^(?P<series>AAS|DAS|BM Messenger|CDLI Seals|CDLI School Texts|'
                    r'TUT|RTC|OTR|TÉL|SNAT|CTPSM|UNT|UDT|CST|STA|TSU|Berens|Amherst|'
                    r'Rochester|Princeton|HLC|MLVS|ICP|SET|DCS|DAA|Glyptique|'
                    r'Kennelmen|Metal|NATN|ICP varia|Borrelli diss\.|YRBC|Fs\.? [A-Z][\w-]+|'
                    r'NYPL|ABTR|DoCu|StLouis|Dec\.Chaldée|Letters|Mycenaean|CTNMC|NFT|'
                    r'Kalender|Labor|Einkommen|ENES|SITU|CBCT-PUL Ex|CDLN|NABU)'
                    r'\s+(?P<item>(?:Table |no\. |p\. )?[0-9][^;]*)$')
NAMED = re.compile(r'^(?P<authors>Figulla, H\. *H\.(?:, Sigrist, M\., (?:and )?Walker, C\.)?|'
                   r'Garfinkle, Steven, Sauren, Herbert & van de Mieroop, Marc|'
                   r'Genouillac, Henri de|Pettinato, Giovanni|Lafont & Yildiz|Nelson, Richard C\.|'
                   r'Lambert(?:, M\.| & Figulla)?|Speleers, Louis|Delaporte|Fischer|Fish|'
                   r'Altavilla|Parrot|P\. Mander|Lafont|Thureau-Dangin, François|Virolleaud, Charles|'
                   r'McNeil, Robert C\.|Waetzoldt, Hartmut|R\. K\. Englund|Radau|'
                   r'Maekawa Kazuya|Gomi|Buchanan|Frayne, Douglas R\.|Michalowski, Piotr|Fish, Thomas|'
                   r'Yoshikawa|Lafont, Bertrand|Sigrist, Marcel & Ozaki Tohru|Sigrist, Marcel|'
                   r'Englund, Robert K\.|Limet|Virolleaud|Allred, Lance|Ozaki, Sigrist & Tang|'
                   r'Goetze, Albrecht|Sallaberger|Garfinkle, Steven|Firth, Richard|Steinkeller, Piotr|'
                   r'C\. Wilcke|Chiera, E\.|Sollberger, Edmond|Foxvog, Daniel|W\. Sallaberger|'
                   r'Ozaki Tohru|Römer|Heimpel|Lieberman|van Driel)(?:,\s*|\s+)')
DATED = re.compile(r'^(?P<series>(?:CBT|ITT|CUSAS|AnOr\.?|BagM|ZA|AfO|RA|ASJ|MVN|FT)'
                   r'\s+[0-9]+(?:[/.-][0-9]+)*|pisan-dub-ba|Comptabilité|Yale Messenger|RIAA|EBH|'
                   r'(?:PPAC|CBCY|BBVO|CDOG|JCS|MCS|Al Rafidan|YOS|OMRO|OLZ)\s+[0-9]+|'
                   r'Fs [A-Z][\w-]+|Letters|53rd RAI)'
                   r'\s+\((?P<year>[0-9]{4}(?:-[0-9]{4})?)\)\s+(?P<item>[^;]+)$')
RIME = re.compile(r'^(?P<series>RIME [0-9]+/[0-9]+)(?P<item>\.[^;]+)$')
CDL = re.compile(r'^(?P<series>CDL[BJ] [0-9]{4}/[0-9]+)\s+(?P<item>[^;]+)$')
CBT_NUMBER = re.compile(r'\bCBT\s+\d+(?:\s*\(\d{4}\))?[, ]+BM\s+(\d{4,})')
ILLUSTRATION = re.compile(r'^(?P<type>photo|copy)(?: (?P<face>obv\.|rev\.))? ')
INVALID_REFS = ('remove:', 'duplicate entry', '(the reference to fish, mcs 3 3 is a mistake)',
                'maeda: "not able to check"', 'unpublished', 'assigned', 'unassigned')


def locator(text):
    """Split only recognized citation patterns. Never expand an abbreviation."""
    normalized = text.strip().strip('"')
    names = NAMED.match(normalized)
    if names:
        normalized = normalized[names.end():].lstrip()
    image = ILLUSTRATION.match(normalized)
    if image:
        normalized = normalized[image.end():]
    normalized = re.sub(r'^see\s+', '', normalized)
    found = next((m for pattern in (DATED, SERIES, SIMPLE, RIME, CDL)
                  if (m := pattern.fullmatch(normalized))), None)
    if not found or not re.search(r'[0-9]', found['item']):
        return {}
    return compact(dict(
        series=found['series'], reference=found['item'], year=found.groupdict().get('year'),
        authors=names['authors'] if names else None, illustration=image['type'] if image else None,
        face=image['face'] if image else None))


def citation_fields(note):
    """Keep compound entries intact, with offsets for individually parsed parts."""
    if ';' not in note:
        return locator(note)
    parts = []
    for part in re.finditer(r'[^;]+', note):
        if fields := locator(part[0]):
            parts.append(dict(start=part.start(), end=part.end(), **fields))
    return {'locators': parts} if parts else {}


def descriptive(row, details, issues):
    markers = details['markers']

    def value(key):
        text = row.get(key)
        if not text:
            return None
        lower = text.strip().lower()
        if (lower in UNKNOWN or
            key in ('date_of_origin', 'dates_referenced') and re.fullmatch(r'[-.0 ?]+', text) or
            key in ('designation', 'museum_no', 'accession_no') and INCOMPLETE_NO.fullmatch(text.strip()) or
            key == 'designation' and lower.startswith(('unpublished', 'assigned', 'unassigned')) or
            key == 'collection' and lower in ('unlocated', 'private: unlocated', 'unknown, unlocated',
                                              'private: unknown, unlocated') or
            key == 'provenience' and lower.startswith('uncertain (')):
            markers[key] = text
            return None
        return text

    truncated = [k for k, v in row.items() if isinstance(v, str) and len(v) == 255]
    if truncated:
        issues.append(dict(kind='history_possible_truncation', fields=sorted(truncated)))
    for field in ('condition_description', 'provenience_remarks', 'date_remarks', 'cdli_comments',
                  'publication_history', 'subgenre_remarks', 'citation'):
        note = row.get(field, '')
        if CAVEAT.search(note) and 'water by mistake' not in note:
            issues.append(dict(kind='history_source_correction', source_field=field, detail=note))

    for field in ('date_entered', 'date_updated', 'db_source', 'language', 'genre', 'subgenre',
                  'cdli_comments', 'text_remarks', 'subgenre_remarks', 'date_of_origin',
                  'date_remarks', 'dates_referenced', 'alternative_years', 'accounting_period'):
        if text := value(field):
            details[field] = text
    if row.get('genre') == 'fake (modern)':
        issues.append(dict(kind='history_flagged_fake', source_field='genre'))
    if raw := row.get('elevation'):
        # The two populated cells in this corpus are "check" and a P number.
        issues.append(dict(kind='history_unparsed_elevation', value=raw))
    if row.get('dumb2'):
        details['uninterpreted'] = {'dumb2': row['dumb2']}
    if author_note := value('author_remarks'):
        if 'Transliteración de ' in author_note:
            # Catalogue notes occasionally include an entire transliteration.
            details['author_remarks_credit'] = 'Transliteración de ' + author_note.split('Transliteración de ', 1)[1]
        elif 'ZURQIEH GIFTS' in author_note:
            details['omitted_auction_copy'] = 'author_remarks'
        else:
            details['author_remarks'] = author_note

    designation = value('designation')
    obj = compact({k: value(k) for k in ('museum_no', 'accession_no', 'excavation_no', 'collection',
                   'material', 'provenience', 'period', 'object_remarks', 'seal_information',
                   'provenience_remarks', 'period_remarks')})
    for key in ('museum_no', 'accession_no', 'excavation_no', 'collection', 'material', 'provenience'):
        if key in obj and QUESTIONABLE.search(obj[key]):
            obj[key + '_status'] = 'candidate'
    if obj.get('museum_no', '').rstrip().endswith('&'):
        obj['museum_no_status'] = 'unresolved'
        issues.append(dict(kind='history_incomplete_inventory', value=obj['museum_no']))
    parts = re.split(r'\s+[+&]\s+', obj.get('museum_no', '').strip())
    if len(parts) != len(set(parts)):
        obj['museum_no_status'] = 'candidate'
        issues.append(dict(kind='history_repeated_inventory_component', value=obj['museum_no']))
    if obj.get('period_remarks') or '?' in obj.get('period', ''):
        obj['period_status'] = 'candidate'
        issues.append(dict(kind='history_period_review', detail=obj.get('period_remarks') or obj['period']))
    obj['artifact_type'] = value('object_type')
    obj['preservation'] = compact({k: value(k) for k in ('condition_description',
                                                        'object_preservation', 'surface_preservation')})
    obj['dimensions'] = compact({k: value(k) for k in ('height', 'width', 'thickness')})
    if note := value('acquisition_history'):
        if note.startswith('www.'):
            details['acquisition_pointer'] = note
        else:
            obj['acquisition'] = note
            if QUESTIONABLE.search(note) or len(note) == 255:
                obj['acquisition_status'] = 'candidate'
            if former := FORMER.findall(note):
                details['former_labels'] = [dict(value=label, source_field='acquisition_history',
                    status=obj.get('acquisition_status', 'asserted')) for label in former]
    return designation, compact(obj)


def credits(row, details, issues):
    result = {}
    for key in ('atf_source', 'translation_source', 'atf_up', 'cdli_collation'):
        if raw := row.get(key):
            token = raw.strip().lower()
            if token in UNKNOWN or token.startswith(('no atf', 'partial atf', 'no translation')):
                details['markers'][key] = raw
            else:
                result[key] = raw
    for field, kind in [('photo_up', 'photo'), ('lineart_up', 'line_art')]:
        if raw := row.get(field):
            marker = re.fullmatch(r'([0-9]+)ppi(?: ([0-9]{8}))?', raw.strip())
            if not marker:
                issues.append(dict(kind='history_upload_format', source_field=field, value=raw))
                continue
            details.setdefault('image_uploads', []).append(compact(dict(
                kind=kind, source_field=field, value=raw, ppi=int(marker[1]), date_code=marker[2])))
    return result


def publications(row, details, issues):
    """One historical assertion per field, including the complete item reference."""
    out = []
    markers = details['markers']
    primary = row.get('primary_publication')
    author, date = row.get('author'), row.get('publication_date')
    if author and author.strip().lower() in UNKNOWN:
        markers['author'] = author
        author = None
    if date and (date.strip().lower() in UNKNOWN or not re.search(r'[0-9]{4}', date)):
        markers['publication_date'] = date
        date = None
    if primary and primary.strip().lower().startswith(('unpublished', 'unassigned', 'assigned')):
        details['publication_state'] = compact(dict(value=primary, assigned_to=author
            if re.fullmatch(r'unpublished assigned|assigned', primary.strip(), re.I) else None))
    elif not primary or primary == row.get('museum_no') or primary.strip().lower() in UNKNOWN:
        details['unresolved_primary'] = compact(dict(value=primary, author=author, publication_date=date))
    else:
        status = 'candidate' if QUESTIONABLE.search(primary) or 'XX1' in primary else 'asserted'
        fields = citation_fields(primary)
        fields.update(compact(dict(authors=author, year=date)))
        out.append(dict(type='primary', source_field='primary_publication', designation=primary,
                        status=status, **fields))

    for field in ('publication_history', 'citation', 'published_collation', 'electronic_publication'):
        note = row.get(field)
        if not note:
            continue
        token = note.strip().lower()
        if token.startswith(('http://', 'https://')):
            # Old auction links can carry session parameters and be truncated.
            # Keep the listing number, never a session string or a live link.
            lot = re.search(r'[?&](item|intObjectID)=([0-9]+)', note)
            details['sale_reference'] = compact(dict(source_field=field, host=note.split('/')[2],
                                         listing=lot[2] if lot else None))
            continue
        if (token in UNKNOWN or token.startswith(INVALID_REFS) or not re.search(r'[0-9]', note)
                or ('unpub. ms.' in token and ';' not in token)):
            details.setdefault('publication_notes', {})[field] = note
            if token.startswith('remove:'):
                issues.append(dict(kind='history_editorial_removal', source_field=field, value=note))
            elif token == 'duplicate entry':
                issues.append(dict(kind='history_duplicate_entry_note', source_field=field, value=note))
            continue
        doubtful = (QUESTIONABLE.search(note) or CAVEAT.search(note)
                    or len(note) == 255 or token.endswith('-'))
        catalogue = {int(n) for n in CBT_NUMBER.findall(note)}
        museum = {int(n) for n in re.findall(r'\bBM (\d{4,})', row.get('museum_no', ''))}
        if catalogue and museum and catalogue.isdisjoint(museum):
            issues.append(dict(kind='history_catalogue_inventory_conflict', source_field=field,
                               museum_no=row['museum_no'], detail=note))
            doubtful = True
        out.append(dict(type=field, source_field=field, designation=note,
                        status='candidate' if doubtful else 'asserted', **citation_fields(note)))
    return out
