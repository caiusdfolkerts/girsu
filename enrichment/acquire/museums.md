# Museum and collection evidence

Run from the root of the Girsu repository with Python 3.12, requests and lxml.
Use the archived CDLI JSONL input. A local cache contains gzipped HTML and JSON
identified by SHA-256 of the source URL. The script checks robots before new
requests and waits at least three seconds between requests per origin. Recheck
site access before updating. These runs record factual metadata and locators,
without downloading the linked media.

```sh
for source in pushkin pushkin_history leiden istanbul carmentis commons strasbourg tcti_review ashmolean geneva chester_beatty rmo
do
  python3 enrichment/acquire/museums.py --cdli ../cdli.jsonl.gz \
    --cache ../cache/museums --source "$source" \
    --output "enrichment/evidence/museums_${source}.jsonl.gz"
done
python3 enrichment/acquire/museums.py --cdli ../newcdli.jsonl.gz \
  --cache ../cache/museums --source mkgh \
  --output enrichment/evidence/museums_mkgh.jsonl.gz
python3 enrichment/acquire/museums.py --cdli ../cdli.jsonl.gz \
  --cache ../cache/museums --source heicubeda \
  --hei-input /path/to/HeiCuBeDa_B_Hilprecht_Database_240121.json \
  --output enrichment/evidence/museums_heicubeda.jsonl.gz
python3 -m unittest enrichment.tests.test_museums
```

## Object evidence

- **Pushkin** (11 of 252). The [complete catalogue](https://cuneiform.pushkinmuseum.art/collection/catalogue/index.php?lang=ru)
  contains 41 entries. All 11 inventory matches occur on the [Girsu index](https://cuneiform.pushkinmuseum.art/reference/mesto_proishozhdeniya/girsu/index.php),
  which
  listed 14 objects, 11 with explicit CDLI fields and matching inventory.
  The other three lacked those identifiers and had no matching inventory.
  Six standard lighting views per object and two hand-copy labels for ten
  objects come from image tags. [P500267](https://cuneiform.pushkinmuseum.art/data/cuneiforms/i2b_1174/index.php?lang=ru)
  supplies one file under both obverse and reverse. Both assignments are
  candidates with a shared-file warning. Each standard image carries 16 alternate lighting
  URLs in `alternate_lighting`, retaining the original light codes.
  P200609 additionally links an interactive 360-degree viewer. The catalogue offers
  Russian translation and transliteration. The source credit and copyright
  notice refer to the site footer. Use the record page for those texts.
- **Carmentis** (35 of 41). [Royal Museums of Art and History, Brussels](https://carmentis.kmkg-mrah.be/en/catalog?q=Girsu).
  Search Girsu, Tello, cuneiform, then individual unmatched O. inventories.
  Read the museum's IIIF manifests. Require unique numeric agreement after
  removing padding, with the Brussels owner and matching O. series. Preserve
  museum spelling and catalogue references. Fourteen evidence rows flag Ur
  or Umma in the place field for review. A place field may refer to a different
  geographic context and does not change CDLI provenience. Five O. entries
  had no match. The BTT reference uses a different scheme. Eleven IIIF images
  appear on three records with rights and attribution as stated on the canvases.
- **Commons**. The [Girsu](https://commons.wikimedia.org/wiki/Category:Girsu)
  and [Tablets from Girsu](https://commons.wikimedia.org/wiki/Category:Tablets_from_Girsu)
  categories and inventory-labelled subcategories led to nine photos of five
  Louvre objects. Require a unique AO inventory in descriptive file metadata,
  a credit and a declared licence. The file page supplies attribution and
  alternative licences where applicable. Istanbul photographs lacked sufficient
  inventory evidence. Commons disallows the queried API path. Use public
  category and file pages subject to the site's rules.
- **HeiCuBeDa**. Hubert Mara, Heidelberg University, with Paul Victor Bayer,
  [HeiCuBeDa Hilprecht](https://doi.org/10.11588/data/IE8CCN), version 2.0,
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The
  [database](https://doi.org/10.11588/DATA/IE8CCN/RTJRZS) and
  [documentation](https://doi.org/10.11588/DATA/IE8CCN/ZAUSFA), sections 3–5,
  provide the processing metrics and bundle layout. Require matching HS
  inventory, GigaMesh and CDLI index. Twelve confirmed and two candidates
  among 15 Jena records. For HS 2264 and 2447 the HAO and CDLI fields disagree.
  The compound HS 1068a/b record lacks an exact database key. A1 and A2 are
  rendering archives. The mesh locator names the member and bundle series,
  with the specific ZIP part unverified. Bounding box dimensions follow the
  GigaMesh order and do not assign anatomical axes. This module uses metadata
  from the public Dataverse API. The project script's user agent was allowed,
  but the site lists ChatGPT-User and GPTBot as disallowed. Further acquisition
  stopped upon review. Regeneration requires a separate local copy with
  SHA-256 checked before processing. Do not fetch the multi-gigabyte archives.
- **TCTI review**. Walther Sallaberger, *Zeitschrift für Assyriologie* 82
  (1992), p. 137 and note 1. [Leaf 6 of LMU's deposited copy](https://epub.ub.uni-muenchen.de/6413/1/6413.pdf#page=6)
  names nine inventories in a discussion of accounting notation. The commentary
  is attributed to the reviewer. The nine entries overlap the systematic
  review index in `istanbul_reviews` and represent the same printed passage.
  The edition concordance on p. 138 begins on leaf 7.
- **Hamburg**. The December CDLI snapshot provides seven MKGH keys for four
  P IDs. The source prefix `/object/` returned 404 for the first key.
  The museum's [German catalogue](https://www.mkg-hamburg.de/sammlung/objekt/keilschrifttafel/1898.134.b/dc00123539)
  uses `/sammlung/objekt/` instead. Check the canonical URL and exact component
  inventory. Seven rows preserve tablet and envelope dimensions independently.
  Each page links one image under the Public Domain Mark. The source catalogue
  mentions research scans but gives no model file locator.
- **Ashmolean**. Five of 23 Ashmolean accessions matched in the public
  [Museum Data Service](https://museumdata.uk/object-search/?q=AN1974.365)
  search by year and number with the museum's AN format. Preserve the museum's
  record URL, MDS link, licence and minimal inventory facts. The records carry
  CC BY-NC. The remaining 47 Bodleian numbers follow a different numbering
  system. No bulk download, authenticated API or catalogue prose is used.
- **Geneva**. A possible inventory conflict is recorded for P113534.
  Cavigneaux's [publication](https://www.unige.ch/lettres/antic/application/files/5314/4101/7734/Orbis.pdf#page=7)
  names MAH 16247 in a literary context. The CDLI record is administrative.
  Treat this as a review prompt. The source is not proof of a physical join.
- **RMO**. The [Rijksmuseum van Oudheden open data service](https://www.rmo.nl/service/fotoservice/open-data/)
  documents a public HTTP API. The NINO query returned 463 records. One
  unique loan inventory, Brkl.LB 928, matches P389384. The source page states
  CC0 for object metadata. The XML record separately supplies a CC BY notice
  with attribution, which is retained. Empty image filenames are excluded.

## Collection history

These five sources apply a published collection statement to CDLI collection
and inventory fields. Their `details.scope` is `collection`. They are manually
curated source rules as checked on 2026-12-26. They belong outside independent
object confirmation counts.

- **Istanbul**. Muazzez Çığ and Hatice Kızılyay, [archival report](https://dergipark.org.tr/tr/pub/turkarkeolojidergisi/article/1048222),
  *Türk Arkeoloji Dergisi* VII-2 (1957), pp. 21–22, describes the Lagaş
  group. Sallaberger and Schrakamp's [inventory key](https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/wasa_schrakamp_2015_arcane1.pdf#page=12)
  identifies the L series. Apply only to 5,134 single numeric Ist L numbers
  or the two a/b suffixes, excluding uncertain or multiple numbers and
  other series. The report concerns the collection as a whole.
- **Leiden**. [NINO custody policy](https://www.nino-leiden.nl/collections/de-liagre-bohl-collection)
  puts clay tablets at Leiden University Libraries and cones at the
  Rijksmuseum van Oudheden. The 320 rows cover the relevant LB component
  only. Eight tags and an envelope lack an explicit category assignment.
- **Strasbourg**. [CCFr fonds notice](https://ccfr.bnf.fr/portailccfr/ark:/16871/006FRFONDS-674821001-228)
  and [Numistral collection history](https://www.numistral.fr/fr/tablettes-cuneiformes)
  establish the 396–484 Kocher range and 1970 bequest for 22 records.
- **Chester Beatty**. The [2014 report](https://chesterbeatty.ie/assets/uploads/2018/11/2014-Chester-Beatty-Annual-Report.pdf#page=29)
  credits Klaus Wagensonner for digitisation of CBL CT 001–144 on 20–22
  August. All 80 corpus records fall within that range. This is a collection
  credit, without individual image or rights claims.
- **Pushkin collection history**. The [museum's history](https://cuneiform.pushkinmuseum.art/collection/history/index.php?lang=ru)
  documents the lack of secure excavation contexts for the collection.
  Keep this caveat with the 252 Moscow records, distinct from the 11
  object pages. A Girsu attribution can come from internal textual evidence.
  The [museum's digitisation account](https://iaassyriology.com/pushkin-state-museum/)
  describes the EPOS imaging project and its internal archive.

The [Berlin registers](https://digi.ub.uni-heidelberg.de/de/hai/sammlungen/berlin/smb/vorderasiatisches_museum.html)
explain that the VAT numbering is sequential, with recording dates potentially
later than acquisition dates. The eBL module supplies the VAM folios. The
Heidelberg register catalogue itself returned a challenge page. No bypass was
attempted. The [Geneva MAH account](https://mah.wallstreet.support/quand-lunion-fait-la-force-mille-tablettes-cuneiformes-accessibles-a-tous/)
describes the Boissier collection digitization in collaboration with CDLI.
This does not establish membership for an individual MAH inventory. No
independently accessible object catalogue was found for Geneva or Chester
Beatty. No usable object index for Istanbul was found beyond the specialist
catalogues and historical editions.
