# Specialist editions, translations and study references

The seven specialist project exports cover 379 distinct CDLI P numbers.
An eighth export indexes 5,330 records with seal or envelope sections
in the ORACC editions. The scripts use
the Girsu CDLI JSONL gzip to limit their assignments. They preserve
factual links and bibliographic locators. No edition text, images,
translations or commentary are included. Run from the repository root
with Python 3.11+.

```sh
python3 enrichment/acquire/specialist_mesopoil.py --cdli ../cdli.jsonl.gz \
  --cache ../cache/specialist --download --output enrichment/evidence/specialist_mesopoil.jsonl.gz
python3 enrichment/acquire/specialist_aggt.py --cdli ../cdli.jsonl.gz \
  --cache ../cache/specialist --download --output enrichment/evidence/specialist_aggt.jsonl.gz
python3 enrichment/acquire/specialist_etcsl.py --oracc enrichment/evidence/oracc.jsonl.gz \
  --output enrichment/evidence/specialist_etcsl.jsonl.gz
python3 enrichment/acquire/specialist_leiden.py --cdli ../cdli.jsonl.gz \
  --output enrichment/evidence/specialist_leiden.jsonl.gz
python3 enrichment/acquire/specialist_palaeography.py --cdli ../cdli.jsonl.gz \
  --output enrichment/evidence/specialist_palaeography.jsonl.gz
python3 enrichment/acquire/specialist_adab.py --cdli ../cdli.jsonl.gz \
  --output enrichment/evidence/specialist_adab.jsonl.gz
python3 enrichment/acquire/specialist_armep.py --cdli ../cdli.jsonl.gz \
  --cache ../cache/specialist --download --output enrichment/evidence/specialist_armep.jsonl.gz
python3 -m enrichment.acquire.specialist_seals --cdli ../cdli.jsonl.gz \
  --cache ../cache/oracc --ur3 /path/to/epsd2-admin-ur3.zip \
  --output enrichment/evidence/specialist_seals.jsonl.gz
```

The MesopOil, AGGT and ARMEP scripts use curl and a local cache outside the repository.
The MesopOil script needs lxml. AGGT needs Poppler's pdftotext. Omit
`--download` for offline regeneration from a complete cache. Site checks
were performed on 2026-12-26.

## i3.MesopOil

The [LMU text index](https://www.i3-mesop-oil.gwi.uni-muenchen.de/texts/)
uses a public [data table endpoint](https://www.i3-mesop-oil.gwi.uni-muenchen.de/wp-admin/admin-ajax.php?action=st-ajax-endpoint).
Of 551 records in the table, 172 have Girsu in the provenance field.
The acquisition also checks all 103 CDLI i3.MesopOil keys. One extra
obsolete key, 11534, gives 173 distinct requests. The current record for
P110276 is 3560, with an explicit CDLI P number. The old URL returned
HTTP 404 and the discrepancy is recorded. In total 160 records returned
a page, three returned 404 and ten returned 500. Unavailable pages are
marked in the cache by their HTTP status. None of the other 12 unavailable
records had a direct CDLI key in Girsu. A later run may retry these
failures after deleting the matching status markers.

Links are assigned by reciprocal CDLI and project identifiers (92) or
a single explicit identifier (11), including P numbers within a heading.
The export gives 103 rows. Twelve have an original-language line table and
an English translation, seven of those with specified excerpt ranges.
References without a line table yield metadata, not editions. Links under
`details.related` reproduce links to the site's archive, topics and dossiers,
including different link forms of the same dossier. Dossier membership does
not imply translation of the entire item. The project is credited to
Walther Sallaberger as editor, with authors named on individual editions.
The [project](https://www.i3-mesop-oil.gwi.uni-muenchen.de/) displays
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Administration at Girsu in Gudea’s Time

Massimo Maiocchi and Giuseppe Visicato, 2020,
[AGGT](https://doi.org/10.30687/978-88-6969-412-7), CC BY 4.0.
The [catalogue](https://doi.org/10.30687/978-88-6969-412-7/001) and
[texts](https://doi.org/10.30687/978-88-6969-412-7/004) contain 593 numbered
headings each. Both PDFs are pinned by SHA-256. The script reads headings
with pdftotext and verifies consecutive numbering. It links the exact PDF
page and gives the printed page separately. The [concordance](https://doi.org/10.30687/978-88-6969-412-7/002)
was also checked for conflicting numbers.

Of 13 explicit CDLI AGGT references, ten agree with the printed inventory.
P115189 has an independent inventory and previous publication match. Two
inventory-only matches remain candidates. Three explicit references have
conflicting museum labels. AGGT 239 has L7667, which occurs at P114994,
whereas CDLI's AGGT reference occurs at P114992 with L7663. AGGT 185 and
479 also have discrepant labels. The evidence records the alternatives as
candidates. These links cover 16 P numbers. Many of the volume's examples
belong to Lagash II outside the Girsu corpus.

## ETCSL

The [ePSD2 composite Q000333](https://oracc.museum.upenn.edu/epsd2/literary/Q000333)
names P492733 as a witness to *Enki and Ninmaḫ* and cites ETCSL 1.1.2.
The script checks this explicit attribution in the ORACC evidence. The
[transliteration](https://etcsl.orinst.ox.ac.uk/cgi-bin/etcsl.cgi?text=c.1.1.2&display=Crit&charenc=gcirc)
and [translation](https://etcsl.orinst.ox.ac.uk/cgi-bin/etcsl.cgi?text=t.1.1.2)
are composite editions. [Oxford project credits and copyright](https://etcsl.orinst.ox.ac.uk/edition2/credits.php).

## Leiden

D. Ngan-Tillard and R. de Boer, [Two Ur III texts in the De Liagre Böhl collection at Leiden](https://doi.org/10.2143/BIOR.75.3.3285888),
*Bibliotheca Orientalis* 75 (2018), 283–286. The
[TU Delft copy](https://repository.tudelft.nl/file/File_26c5bc24-6909-4b0d-9b5b-6ff254ef372f#page=2)
has sections LB 2640 and LB 2720, including transliterations and translations
of tablets and envelopes scanned using micro-CT. The script checks the exact
inventory and collection name. In the archived CDLI input P525001 and
P525003 have no publication records. The authors identify LB 2640 as Girsu
and describe LB 2720 more generally as southern Iraq. The article is
copyrighted. Only references and links are retained.

## Palaeography

Mathilde Touillon-Ricci, [Individuality and Identity in Cuneiform](https://doi.org/10.25501/SOAS.00038334),
SOAS doctoral thesis (2022). Selected figure labels from the
[thesis](https://eprints.soas.ac.uk/38334/1/Touillon-Ricci_2022.pdf)
were checked by hand. The script records the figure numbers and available
printed page numbers, then matches exact British Museum inventories. The
21 matched records cover selected examples of writing and tablet profiles.
The sample is incomplete. A suffixed label such as BM 12481 A is excluded
if the CDLI inventory lacks the suffix. The thesis is copyrighted. No
figures are reproduced.

## Former Adab assignments

Benjamin Studevent-Hickman, appendix B in Karen L. Wilson,
[*Bismaya: Recovering the Lost City of Adab*](https://isac-assets.s3.amazonaws.com/isac-publications/oip138.pdf#page=174),
Oriental Institute Publications 138 (2012), pp. 143–145, tables B.2
and B.3. The script encodes manually checked inventory labels. Table B.2
gives Girsu as a probable origin for A635 and includes dimensions.
Table B.3 lists earlier reassessments of material once filed under Adab.
Of 43 Girsu entries in B.3, 36 have an inventory intersection with this
corpus. The combined 37 records include 34 exact inventory matches.
Three candidates preserve conflicting labels. A1145b lacks the suffix
in CDLI. A1146 has a proposed join with A1188 in the publication.
The inventory for A1149 and its joins differs from P209919 in CDLI.
The records preserve both sources without resolving fragment identity.

## ARMEP

The [Ancient Records of Middle Eastern Polities](https://www.armep.gwi.uni-muenchen.de/)
project is managed by Jamie Novotny and Karen Radner. The LMU website
and robots URL returned HTTP 403, so no further queries were sent there.
The source is the [independently published ORACC JSON archive](https://oracc.museum.upenn.edu/json/armep.zip).
Its catalogue and corpus members are marked CC0 1.0, dated 2024-06-19
and pinned by SHA-256. The script downloads only these two ZIP members
by byte range. The 51,019-entry catalogue includes 106 P-number
manuscripts, all 105 CDLI external links plus P234639.

For 105 of these manuscripts, the Q record's `related_manu` includes
the P number and the manuscript's `related_comp_id` points back to the Q
record. P498052 has no listed composite. A further 96 Q pages use a
CDLI P number from the Girsu corpus, including 66 named seal identifiers.
Three of those P numbers also occur among the manuscripts, yielding
199 distinct P numbers. A Q-level association is recorded as a
composite relation, with the original `text_equals_manu` field retained.
The four composite records outside the proxy list remain catalogue links.
The 92 matching proxies refer to ETCSRI. A non-unique association for
P472746 remains a candidate, as in the ORACC extract.

At indexing, a disputed ORACC assignment also qualifies an ARMEP
proxy for the same project, P number, Q number and role. A composite
assignment must agree on any seal identifier. For example, ARMEP
repeats ETCSRI's assignment of Q004423 to P458399, S005689. Both
links and the ARMEP Q identifier are candidates. The original catalogue
statement is preserved. A disputed exemplar listing does not qualify
the manuscript's own P identifier or a different project's edition.

The manuscript viewer for [P226241](https://oracc.museum.upenn.edu/armep/P226241)
shows catalogue data. Its [Q000952](https://oracc.museum.upenn.edu/armep/Q000952)
viewer displays a composite edition. There are no P-level proxies in
this export. No translation or edition resources are assigned by this
script. The separate ORACC evidence supplies the checked edition
links. The LMU URL from CDLI is retained only as a historical locator.

## Seal and envelope sections

The [ORACC acquisition](oracc.md) documents the three administrative
archives, rights and credits. The section script reuses their pinned
inputs. Omit `--ur3` if that archive is in the cache. Use `--download`
to obtain missing archives. Each row points to the exact CDL member.
The ordered `details.portions` array records object and surface labels,
surface references, the first and last line references, and counts of
line starts, numbered lines, word forms, citation forms and non-text
states. A surface is included only when the CDL marks it explicitly
as a seal section, or when its parent is an envelope, seal or sealing.
These headings give editorial structure. They neither identify a new
seal nor prove the presence of a physical impression.

Of 18,500 P-level CDL files, 5,330 contain relevant portions. There
are 3,832 records with an explicit seal section, 3,511 with word forms
in such a section and 3,501 with citation forms. There are also 1,000
records with an envelope marker and 1,480 with a seal-object surface.
The counts overlap. A heading can be empty, illegible or missing.
P205561 has a seal heading and an illegibility marker. P203399 distinguishes
the envelope's two faces and a four-line seal section. P113389 has a
three-line seal section and no CDLI seal relationship in the archived input.
P207683, P318361 and P480689 have marked portions but lack CDLI ATF.
No independent edition resource is counted here.

The [KIŠIB project](https://project.kishib.org/project/project-history)
describes the integration of DigANES and ACAWAI-CS data. Its public project
pages did not provide an object-level Girsu roster for this acquisition.
