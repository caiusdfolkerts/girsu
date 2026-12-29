# European museum inventories and editions

These tables keep modern museum, historical edition and discussion evidence separate.
The sources were checked on 26–27 December 2026. Images and publication text are linked
only. A positive match identifies the catalogue item or the citation. Reported
places, measurements and interpretations can still disagree.

Run from the repository root with Python 3.11 or later.

```sh
python3 -m enrichment.acquire.europe_leiden
python3 -m enrichment.acquire.europe_geneva
python3 -m enrichment.acquire.europe_bohl
python3 -m enrichment.acquire.europe_copenhagen
python3 -m enrichment.acquire.europe_cambridge
python3 -m enrichment.acquire.europe_lithuania
python3 -m enrichment.acquire.europe_leipzig
python3 -m enrichment.acquire.europe_groningen
python3 -m enrichment.acquire.europe_moscow
python3 -m enrichment.acquire.europe_montserrat
python3 -m enrichment.acquire.europe_notizia
python3 -m enrichment.acquire.europe_poland
python3 -m enrichment.acquire.europe_studies
python3 -m enrichment.acquire.europe_budapest
python3 -m enrichment.acquire.europe_birmingham
python3 -m enrichment.acquire.europe_rylands
python3 -m enrichment.acquire.europe_rouen
python3 -m enrichment.acquire.europe_judge
python3 -m enrichment.acquire.europe_scheil
python3 -m enrichment.acquire.europe_molina
python3 -m enrichment.acquire.europe_yoshida
python3 -m enrichment.acquire.europe_truro
python3 -m enrichment.acquire.europe_schoyen
python3 -m enrichment.acquire.europe_fitzwilliam
python3 -m enrichment.acquire.europe_durham
python3 -m enrichment.acquire.europe_greco
python3 -m enrichment.acquire.europe_cripps
python3 -m enrichment.acquire.europe_goskatalog --cache ../cache/europe --download
python3 -m unittest enrichment.tests.test_europe
```

All acquisition commands accept `--cdli`. The default is
`enrichment/inputs/cdli.jsonl.gz`. The Groningen and Russian state catalogue
modules accept `--output`. The other modules accept `--output-dir`.
To test the Russian archive locally, pass `--input-dir /path/to/archives`
instead of `--download` and supply the two original compressed files
described below. An existing cache takes priority. For the six modules
that check ATF readings, `europe_checks.py` compares the original
inscription digest to the compact input's profile digest. With the
unabridged input it checks the exact readings as well.

## Rijksmuseum van Oudheden, Leiden

The 17 CDLI records assigned to collection 1004 all have the placeholder
`NMA —`. Each has an exact primary publication reference. The concordance
checks its article ID, item number, page and designation. The historical
inventory printed at the item heading leads to an individual RMO record.
The extract preserves abbreviated years and the editorial correction to the
number of OMRO 66, no. 4. No inference from the order of CDLI numbers is needed.

- `europe_omro` contains 17 item descriptions, 21 transliteration links,
  17 German translation links and 29 plate locators covering 92 figures.
  The source is W.H.Ph. Römer in *Oudheidkundige Mededelingen uit het
  Rijksmuseum van Oudheden te Leiden*, [56 (1975), pp. 1–19](https://www.rmo.nl/wp-content/uploads/2026/04/NR_56_1975_1-19_-_Roemer_-_Keilschrifttexte_im_Leidener_Staatlichen_Altertumsmuseum.reduced.pdf),
  [66 (1986), pp. 31–76](https://www.rmo.nl/wp-content/uploads/2026/06/NR_66_1986_31-76_-_Roemer_-_Keilinschrifttexte_im_Leidener_Staatlichen_Altertumsmuseum_II.reduced.pdf)
  and [68 (1988), pp. 7–11](https://www.rmo.nl/wp-content/uploads/2026/06/NR_68_1988_7-11_-_Roemer_-_Addenda_zu_einigen_der_in_OMRO_66_1986_31ff_veroeffentlichten_und_bearbeiteten_Ur_III-Texte_im_Leidener_Staatlichen_Altertumsmuseum.reduced.pdf).
  Headings and plate captions were transcribed from the scans. Volume 66
  repeats pp. 58–59 in the PDF. The links use actual PDF pages.
  Items 6–9 in 1986 describe envelopes. Item 7 also has measurements
  of the partly exposed tablet. The 1988 paper reports subsequent firing
  and removal of the tablets from their envelopes and publishes the inner texts.
  The place attributions in the articles are editorial. In volume 56 the
  introduction explicitly cautions against assigning a secure findspot.
- `europe_rmo` contains 17 museum records, with permanent handles, measurements
  and 57 image associations. The [RMO open data service](https://www.rmo.nl/service/fotoservice/open-data/)
  describes CC0 access to metadata and images. Each XML record separately supplies
  a CC BY notice. Both sources of rights information are retained. Credit
  **Rijksmuseum van Oudheden, Leiden**. The image URLs use the service's
  published proxy pattern and exact case-sensitive filenames. Response
  headers on all 55 distinct image URLs were HTTP 200 and `image/jpeg`.
  Visual content remains unchecked. Two filenames occur on both A 1899/3.32
  and A 1899/3.33. Those four image associations remain candidates.
  Eight records cite volume 56 where the physical entry is in volume 66.
  P124376 has a specific RMO citation to OMRO 66, p. 33 and conflicting
  dimensions. Both measurements survive. P124371 has a Drehem attribution
  in both the museum entry and the edition. Four museum entries list Lagash.

`europe_leiden.py` includes the factual transcriptions so the tables rebuild
offline. To recheck the original inputs, save the three PDFs as `omro56.pdf`,
`omro66.pdf`, `omro68.pdf` and save the API responses under the filenames in
`QUERIES`. The first two searches cover all 959 hits for `spijkerschrift`
in the 1 December 2026 index. The third is an exact search for A 1899/3.8.
Run `python3 -m enrichment.acquire.europe_leiden --verify-cache /path/to/inputs`.
This optional audit validates all six file checksums and compares each selected
record to the XML. A newer API snapshot may differ and requires fresh review.

## Russian state catalogue

`europe_goskatalog` uses the Russian Ministry of Culture's
[museum exhibit data](https://opendata.mkrf.ru/opendata/7705851331-museum-exhibits)
in [Infoculture's 13 December 2021 release](https://github.com/infoculture/goscatalogru/tree/b5098b2dabda9e5e81b63eed6ba8606294166e1e).
The release specifies CC0 for the packaging and code, and
[Russian open-data terms](https://opendata.mkrf.ru/item/license) for the
source. Photographs retain the rights of their respective institutions.
The 83 image links are the supplied HTTP addresses in the historical
export. Availability is unchecked. Each record links to the specific
versioned archive and gives the registration number, GIK number, internal
ID and a digest of the parsed record in canonical JSONL format.

The acquisition checks the Git LFS pointers via `gh`, streams
`data_6.jsonl.gz` and `data_13.jsonl.gz` via `requests` and verifies the
complete compressed files against SHA-256, byte length and line count.
Together they are approximately 665 MB. Only the matching records are
cached externally. The local-cache route validates a digest of the complete
set of selected record hashes. Use a new cache directory to repeat a full
source audit.

The match requires both institution codes, the proper inventory series,
an exact numeric key, a compatible period and object class. The export
has 83 records for 82 P numbers with dimensions, covering 80 of the 84
State Hermitage records in collection 302, the explicit Hermitage member
of the P121373 group and one Moscow item. P212336 has separate measurements
for ДВ-19606 and ДВ-19607. P121373 describes only ДВ-4119. Firth (2015),
Table 1, n. iv leaves the role of this member in the cast group open.
Production place and GIK recording date remain separate from findspot and
acquisition. Two records list Umma as production place. I.2.б 1327 has a
damaged obverse. The numeric suffixes of other Pushkin series can coincide
with the intended inventories and are excluded.

## Russian museum scholarship

- `europe_perlov` records Boris Perlov's [edition of I 2 b 38](https://cuneiform.pushkinmuseum.art/science/publications/perlov_saveliev_cuneiform_texts/5732_file_1.pdf#page=1).
  The scanned title page and [museum bibliography](https://cuneiform.pushkinmuseum.art/reference/bibliography/index.php?lang=en)
  give 1980. CDLI publication 52957 gives 1988. The scan omits the cited
  plate. The [museum object page](https://cuneiform.pushkinmuseum.art/data/cuneiforms/i2b_38/index.php?lang=ru)
  gives a width differing by 1 mm from Perlov's measurement.
- `europe_sologubova` records the seven distinct BDTNS numbers cited by
  M. V. Sologubova, [*Reports of the State Hermitage Museum* 82 (2024), p. 6](https://www.hermitagemuseum.org/uploads/files/i8fyr5h23t7r51ruy238rj16.pdf#page=6).
  The list was checked against the [author's copy](https://www.academia.edu/126580215/)
  and the indexed publisher text. The publisher site failed certificate
  verification on direct retrieval. The eighth number repeats 173620.
  Only bibliographical references are assigned. The author rejects a
  proposed identification of the seal user in that document with the
  owner of the Hermitage seal.

## Musée d'art et d'histoire de Genève

`europe_mah` covers the 256 explicit MAH inventory components on 251 P
records. It preserves the exact span for each assertion from an acquisition
range. The 1938 purchase is only one part of the Geneva corpus. The mixed
P145700 row concerns MAH 16278 alone.

| Report in *Genava* | MAH numbers | Matched components | Published acquisition |
|---|---|---:|---|
| [4 (1926), pp. 10–11](https://www.e-periodica.ch/download/gen-001:1926:4::336/pdf#page=5) | 11762, 11764–11766, 11769 | 5 | Gift of Alfred Boissier, exact year left open |
| [17 (1939), p. 2](https://www.e-periodica.ch/download/gen-001:1939:17::332/pdf#page=3) | 15849–16682 | 248 | 1938 purchase from Boissier in Geneva |
| [NS 1 (1953), p. 1](https://www.e-periodica.ch/download/gen-001:1953:1::225/pdf#page=2) | 19351–19355 | 1 | 1952 gift of M. Garabedian |
| [NS 3 (1955), p. 63](https://www.e-periodica.ch/download/gen-001:1955:3::231/pdf#page=2) | 19463–19473 | 2 | 1954 acquisition, no named source |

`europe_deonna` adds ten individually attested items from W. Deonna,
[*Genava* 17 (1939), pp. 28–34](https://doi.org/10.5169/seals-727667).
Page 31 independently states the 1938 inventory range. Page 29 lists
MAH 11766 as no. 10. CDLI cites no. 11, which belongs to MAH 11767.
The P113534 / MAH 16247 association stays a candidate pending resolution
of the [literary reference](https://www.unige.ch/lettres/antic/application/files/5314/4101/7734/Orbis.pdf#page=7).
`europe_sollberger` cites Edmond Sollberger, [*Genava* 26 (1948), p. 63
and fig. 5](https://doi.org/10.5169/seals-727497) for MAH 16104. The
dimensions have no explicit unit. The facsimile covers only two year
formulae. Credit ETH-Bibliothek Zürich, [E-Periodica](https://www.e-periodica.ch/terms).
The links address the original articles. The PDF cover records the access
date, so the recorded digests identify the particular files consulted.

## Moscow inventory concordance

`europe_ctpsm` uses B. Perlov and Yu. Saveliev, [*CTPSM* I (Moscow,
2014)](https://cuneiform.pushkinmuseum.art/science/publications/perlov_saveliev_cuneiform_texts/index.php?lang=en),
ed. Natalia Koslova, ISBN 978-5-89189-009-1. The [published excerpt](https://www.academia.edu/12077083/Administrative_Texts_from_Tello_from_the_Ur_III_Period_by_B_Perlov_Yu_Saveliev_Cuneiform_Texts_in_the_Collection_of_the_Pushkin_State_Museum_of_Fine_Arts_Volume_I_Moscow_2014)
includes table 1 on p. xiii with acquisition years and discontinuous
inventory ranges. Page xiv n. 9 specifies the omitted series prefix.
The three relevant table totals are recomputed from the individual
intervals. Each component retains its exact matching interval.
There are 255 in-scope component numbers for 251 P records. The table
attributes 186 numbers to N. Likhachev, 68 to V. Golenishchev and one
to P. Ernstadt. The 1911 Golenishchev transfer date in the table and
on p. xi differs from the preface's 1912. The [launch announcement](https://www.sbl-site.org/assets/pdfs/AGADE/AGADE_Archive_2015_Feb22-Feb28.pdf#page=131)
generalizes the Likhachev attribution to all 251 edition numbers. The
inventory-level evidence is preserved with conflict notes.

The 251 edition numbers span 250 P records, including the combined
reference 65 and 66. Section headings come from the contents. P200609
has a matching inventory but no edition assignment here. P121941 lacks
an inventory number and is excluded from that table. `europe_nik` uses
the [museum's history of research](https://cuneiform.pushkinmuseum.art/science/index.php?lang=ru)
and the full title of its primary publication, Nikolsky 1915, no. 258.
These support a former collector only. `europe_ctpsm_texts` adds the eight
individual measurements visible under texts 16–23 in the excerpt.
The publication text and images are copyright the museum, publisher and
authors. Only article and book metadata, factual observations and links
are included.

## Groningen and the Böhl catalogue

`europe_weidner` distinguishes the copies of Peiser P 310 and P 351
in E. F. Weidner, [*Alter und Bedeutung der babylonischen Astronomie
und Astrallehre* (1914), pp. 78–79](https://archive.org/download/alterundbedeutun00weiduoft/alterundbedeutun00weiduoft.pdf#page=90).
Note 1, continued on p. 79, attributes these two drawings to Peiser's
collection. The [history of the collection in *ARTA* 2004.001, pp. 2–4](https://www.academia.edu/23429748/Clay_Tags_with_Achaemenid_Seal_Impressions_in_the_Collection_of_the_Dutch_Institute_of_the_Near_East_NINO_and_Elsewhere)
places its acquisition in stages. The individual transfer dates are
unknown. BDTNS 014494 has two P links. Its LB 260, TLB 3 148 and
P 310 references support P134289. The CDLI historical reference
ends in a capital O, whereas the scan has a zero. P100193 has an
independent primary reference to P 351 with LB 238 and BDTNS 003781.

The same export also covers [Peiser P. 284 in *OLZ* 15, no. 9, cols.
392–393](https://archive.org/download/orientalistische-literaturzeitung_1912-09_15_9/orientalistische-literaturzeitung_1912-09_15_9.pdf#page=4).
Both faces, transliteration and German translation were checked in
the original issue. The [publisher](https://www.degruyterbrill.com/document/doi/10.1524/olzg.1912.15.16.196/html)
uses pp. 196–197 and a different issue grouping. The historical year and
month do not supersede the modern dating. No LB number is assigned.

`europe_melcom` links to the RMO photograph of LB 3511 in [M. Keuken
and A. Keizers, May 2024, slide 11](https://melcominternational.eu/wp-content/uploads/2024/09/Middle-Eastern-Library-in-Leiden_Keuken_Keizers.pdf#page=11).
The slide gives the measurements, material and an individual location.
The [NINO collection page](https://www.nino-leiden.nl/collections/de-liagre-bohl-collection)
also identifies this tablet. The item-specific RMO location and
the general policy for clay tablets differ. Both reports retain
their own dates. To check the PDF inputs, use
`python3 -m enrichment.acquire.europe_bohl --verify-cache /path/to/inputs`
with `weidner1914.pdf`, `olz1912issue9.pdf` and `melcom.pdf`.

`europe_groningen` covers the six entries in Niek Veldhuis,
[*Zeitschrift für Assyriologie* 93 (2003), pp. 53–65](https://lcm2.web.rug.nl/wp-content/uploads/2018/04/Cuneiform-tablets-Groningen.pdf)
that match primary publication references in this corpus. The 2003
collection statement on p. 53 excludes GIS 21 from Böhl's acquisitions.
It describes conservation of the entire collection. The individual
entries identify GIS numbers and the pages of the copies, readings
and six photographs. The older edition of [GIS 9, p. 103, §5.2](https://www.academia.edu/509393/A_Multiple_Month_Account_from_the_Guabba_Rest_House)
gives three dimensions and a column count. [NABU 1994/64](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-1994-3.pdf#page=11)
reports the condition of GIS 12, previously VAT 2267.
The historical Groningen holding and the LB number are recorded
separately. The 2003 article identifies P135693 by number and P141939
by its exact entry. P543774 and P543401 have the same respective LB
numbers. Neither receives a transferred measurement or history.

## Leiden and London in SEL 34–36

`europe_notizia` reconciles eleven primary edition numbers with the
catalogue and item headings in Palmiro Notizia, [*SEL* 34–36, pp. 269–285](https://www.academia.edu/44490683/I_prestiti_%C5%A1e_ur5_ra_di_periodo_neo_sumerico_da_%C4%9Cirsu_Laga%C5%A1_Gli_anni_%C5%A0ulgi_12_39_e_nuove_fonti_documentarie).
The author names P388794 directly and gives the full British Museum
registrations of the other ten pieces, including suffixes. The export
keeps BM 20994A, 20858A and 85421A distinct from unsuffixed numbers.
The printed entries start on pp. 277–282, fourteen pages after the
respective CDLI locators. Each record links to the transcription and
Italian translation by section, page and item number. Text 2 preserves
separate qualified measurements of the envelope and inner tablet.

`europe_notizia_citations` records 38 additional matches to cited
editions. Of these, 21 also occur in table 1 on p. 285. The three
matched entries with an asterisk retain the editor's qualification.
The MTBM 181 concordance uses [AST, p. 9623](https://mcdci.pages.uni-marburg.de/dnms-data/ast/transliterationen-2.pdf#page=9624)
and the local BDTNS cross-reference. The table also includes LB 261
in the edition set above and PDT 2 910, which has no secure match here.
All readings, translations and illustrations remain with their rights
holders. The tables store references and short factual observations.

## National Museum of Denmark

`europe_copenhagen` covers NMC 15355 from C. Halvgaard and C. Johansen,
[*Revue d'assyriologie* 98 (2004), pp. 2 and 10](https://doi.org/10.3917/assy.098.0001).
The [indexed Cairn copy](https://www.cairn.info/load_pdf.php?ID_ARTICLE=ASSY_098_0001&download=1)
gives measurements, condition, the unopened envelope, a provisional
Lagash attribution and separate readings of the tablet, envelope and seal.
The item heading appears on p. 10, one page after the CDLI locator.
The account of Alfred Haldar's 1981 gift on p. 2 specifies 24 objects
across a span of 25 possible numbers. It explicitly includes editions
12–14, so text 13 is covered even with that discrepancy.
`europe_copenhagen_citations` records the eight cited comparisons.
The one seal comparison is also supported by S005009 on both CDLI
records. The remaining seven are comparisons of terminology.

`europe_copenhagen_catalogue` provides the six Danish tablets with
collection-level bibliography for [*Cuneiform Texts in the National Museum
of Denmark* (2026)](https://www.mtp.dk/details.asp?eln=203944). The
[distributor](https://press.uchicago.edu/ucp/books/book/distributed/C/bo249114844.html)
lists copyright 2025. The new book's per-item numbers and illustrations
were unavailable. References to Jacobsen 1939 use CDLI numbering,
with historical scope from the *RA* 98 introduction, p. 1.

## Cambridge University Library

`europe_cambridge` records the two tablets in the British and Foreign
Bible Society deposit described by E. Robson and G. Zólyomi,
[*Iraq* 76 (2014), pp. 199–202](https://www.academia.edu/9979362/Mesag_reports_a_murder_cuneiform_tablets_in_the_collections_of_Norwich_Castle_Museum_and_Cambridge_University_Library).
The [article](https://doi.org/10.1017/irq.2014.7) gives the width
before the height. The CDLI axes for Artefacts.14 run the other way
and its measurements recur on Artefacts.15. The second piece is a
substantially larger, abraded lower half. Its missing reverse and
the qualified measurements are preserved. The edition uses the
parallel text P109950 to restore uncertain readings. Its dates
are kept as comparative evidence. `europe_cambridge_citations`
includes eight P numbers explicitly cited on p. 200. One other
reference in n. 12, P108822, lies outside this corpus.

## Montserrat

`europe_montserrat` maps all 23 MM inventories to the numbered entries
in Manuel Molina, [*Aula Orientalis*, Supplementa 11 (1996)](https://www.academia.edu/10125289/Tablillas_Administrativas_Neosumerias_del_Museo_de_Montserrat_Transliteraciones_e_%C3%8Dndices_Aula_Orientalis_Supplementa_11_Editorial_AUSA_Barcelona_1996_483_pp_con_un_Ap%C3%A9ndice_de_H_Waetzoldt_Katalog_der_Siegelabrollungen_auf_den_neusumerischen_Texten_aus_Montserrat_ISBN_84_88810_31_8).
The table gives the catalogue page, the first page of the transliteration,
and measurements in printed order for 19 tablets and two envelopes.
Four dimension strings have ambiguous digits in the indexed author copy.
The catalogue note on p. 17 gives millimetres and specifies surviving
dimensions for fragments. It cannot establish individual preservation.
No. 608 and no. 668 each have two sets of measurements.
Waetzoldt's appendix records seal impressions for these two and no. 732.
For no. 668 the legend dimensions stay separate from the object dimensions.

The chronological group on p. 66 includes uncertain Lagaš attributions.
Where the OCR obscures the qualifier the individual place field is omitted.
The preface on p. 7 allows more than one acquisition route and assigns
neither to individual MM numbers. Only catalogue observations and links
are included. The text and illustrations remain with the rights holders.

## Šiauliai Aušros Museum

`europe_limis` covers both Šiauliai objects in scope. The Lithuanian
national catalogue lists [ŠAM I–A 120/1033](https://www.limis.lt/valuables/e/805391/5270205)
and [ŠAM I–A 120/1035](https://www.limis.lt/valuables/e/805391/5281611)
with their GEK register numbers, dimensions in length, width and thickness
order, condition, provenance qualifications and image files. Its old link
to P431428 for 1033 repeats the link for 1034. The inventories, image
filenames and primary edition support P431427 for 1033. No reassignment
is made. The national catalogue itself gives two possible sites for
1035. [Liu (2015), pp. 215–219](https://www.ub.edu/ipoa/wp-content/uploads/2021/08/20152AuOrChangyu.pdf)
states Puzriš-Dagan for text 3 and qualifies Girsu for text 1. The
separate edition rows in `europe_liu` link to each text, translation and
drawing. `europe_liu_citations` records comparisons with ITT 3 6592
and BCT 1 134.

The [museum's collection history](https://www.ausrosmuziejus.lt/archeologijos-skyriaus-rinkiniai/)
identifies three tablets in the Žiogas collection. The
[2016 account](https://www.snaujienos.lt/kultura-ir-pramogos/1261-siauliu-ausros-muziejaus-molines-dantirascio-lenteles-aprasomos-kinijos-moksliniame-leidinyje)
explicitly references Liu's publication. Both it and
[Sireika (2026)](https://www.radviliskiokrastas.lt/kas-bendro-tarp-siauliu-ausros-muziejaus-ir-buvusio-sirijos-kataliku-patriarcho-ignace-denis-ephrem-ii-rahmani/)
report acquisition in 1961. Liu's earlier proposal predates the
[museum's founding](https://www.ausrosmuziejus.lt/apie-mus/). The
individual route into Žiogas's collection and the method of transfer
to the museum remain open.

The public [LIMIS search](https://www.limis.lt/valuables) for
`dantiraščio` returned three exhibits from museum 805391. For optional
verification, cache the three exhibit JSON records at
`https://www.limis.lt/api/valuables/EXHIBIT/805391/{id}?language=lt`
as `limis-public-{id}.json` for IDs 5270205, 5279386 and 5281611.
For the first and last, cache each resource's `credit_url` under
`limis-desc-{descriptionId}.json` and the article PDF as
`Lithuania2015.pdf`. The module accepts `--verify-cache DIR` and
checks the hashes and key source fields. Each image record specifies
CC0. All eight highest-resolution JPEG links returned HTTP 200 on HEAD
with matching filenames. Credits and dates come from the individual
description records. No image bytes are included.

## Warsaw and Toruń

`europe_poland` reads the local `evidence/bdtns.jsonl.gz` in addition
to the CDLI input. Use `--bdtns FILE` for another copy.
The [National Museum in Warsaw](https://cyfrowe.mnw.pl/pl/zbiory/485467)
identifies 199655 MNW as the former inventory 42788. The two numbers in
BDTNS 006714 point to this same record. Its measurements, 1921 gift,
techniques and five images are in `europe_mnw`. Both the museum and
its [OAI record](https://cyfrowe-oaipmh.mnw.art.pl/?verb=GetRecord&metadataPrefix=oai_dc&identifier=oai:cyfrowe-oaipmh.mnw.art.pl:485467)
identify the work as public domain. The five gallery links returned HTTP
200 and JPEG headers. No face or photographer is inferred from image order.
Exact searches in the current and prewar inventory fields returned no
matches for the other three Warsaw records.

The [Toruń Scientific Society](https://www.tnt.torun.pl/pl/zbiory/zbiory-archiwalne-i-muzealne-towarzystwa)
lists Sumerian tablets in the 1931 Amrogowicz gift and describes a
museum deposit. [Stępień, pp. 37–39](https://kpbc.umk.pl/Content/208801/PDF/Czasopisma_POPC_001_200_42_HD_008.pdf#page=39)
identifies ten published Neo-Sumerian tablets in the collection and
associates them with the 1935 edition. `europe_torun` retains his
different donor name, chronology and group provenance. His 1989
report appeared in 1990. It has no item concordance for the 1935
edition. No individual shelfmark or revised place is inferred.

For `--verify-cache DIR` save the [Warsaw JSON](https://cyfrowe-api.mnw.art.pl/api/object/485467?extractDepartments=1),
OAI XML and 1989 report as `mnw-485467.json`, `mnw-oai485467.xml` and
`torun1989.pdf`. These checks apply to the observed snapshots. Live
JSON or XML can change independently of the object facts.

## Leipzig

`europe_leipzig` uses the SIL catalogue by Michael P. Streck and
Carsten Tardi in [*LAOS* 1 (2011), pp. 3–5](https://api.pageplace.de/preview/DT0400.9783447395984_A62997308/preview-9783447395984_A62997308.pdf#page=12).
All twelve Leipzig tablets match exact catalogue numbers and inventories.
The [publisher's overview](https://www.harrassowitz-verlag.de/Die_Keilschrifttexte_des_Altorientalischen_Instituts_der_Universit%C3%A4t_Leipzig/title_2088.ahtml)
and [Münster bibliography](https://www.uni-muenster.de/Altoriental/forschung/laufend/EditionBearbeitung.html)
identify the volume and the plates associated with Neumann's study.
Individual plate and page locators come from the printed catalogue.
The preview ends on p. 9, so no direct image or reading is recorded.
To verify that preview's hash, save it as `laos1.pdf` in the directory
passed to `--verify-cache`.

The history on pp. 1–3 reports assignment of SIL 1–6 in 1957.
It also cites no. 37 for SIL 306 where the catalogue has no. 36.
The latter is consistent with the CDLI primary reference. The note on
the restoration record leaves the origin of SIL 306's number open.
Collection-wide statements about restoration do not establish which
individual tablets were treated.

## Budapest and the Amherst collection

`europe_budapest` follows János Everling, [*Specimina Nova* XIX
(2005), pp. 25–30](https://real-j.mtak.hu/29878/1/speciminia_19-20.pdf#page=31),
cross-checked against the [museum bibliography, p. 54](https://bibliografia.szepmuveszeti.hu/honlap_gyujtemenyi_osztalyok/Egyiptomi_Gyujtemeny.pdf#page=54).
The paper identifies Amherst 20 as 51.2392 and describes the damage
visible when compared with Pinches's 1908 copy. The author dates the
assignment of the Budapest number to 1951. His proposed connection with
the 1940 auction remains tentative. Appendix 2 compares a separate
circular tablet, MVN 5, 203. It provides readings and an English
translation. The indexed version raises a question about the first
two counts. The export preserves the reading issue without changing
the values. The museum's main collection site disallows GPTBot.
The bibliographical PDF can be checked with `--verify-cache DIR`
as `budapest-biblio.pdf`.

## Birmingham and Manchester

`europe_birmingham` records five BCT 2 items in [Walther Sallaberger's
review in *Orientalistische Literaturzeitung* 89 (1994), cols. 538–545](https://www.assyriologie.uni-muenchen.de/personen/professoren/sallaberger/publ_sallaberger/wasa_1994_rez-birmingham2.pdf#page=8).
Col. 545 explicitly links the volume's seal S36 to no. 200. The
corresponding CDLI record has S004948. Col. 540 compares the accounting
of beer bread in BCT 2 49 with four references, matched by publication,
plate and the term for the container. The last comparison concerns
Cugnin 042–043 within a larger CDLI group. Other glossary notes with
incompatible line numbers are omitted. For the optional hash check,
save the review as `bct2.pdf`.

`europe_rylands` checks all 15 John Rylands records against the
[library's catalogue guide](https://www.library.manchester.ac.uk/rylands/special-collections/search/published-catalogues/cuneiform/).
The guide specifies ranges for Fish (1932), Gomi (1981–82) and
[Al-Rawi (2000)](https://doi.org/10.2307/4200481). The latter's
publisher gives pp. 21–63 where the guide gives pp. 21–64. The
guide does not supply individual renumbering history. JRL 1039
and CST 728 lie in different ranges. Two historical references
give the same catalogue number 1029. The Rylands member of each
compound record is identified separately. For the optional hash
check, save the HTML as `rylands2.html`. The library's LUNA links
could not be checked independently.

## Rouen

The [French network for Near Eastern antiquities](https://archeologie.culture.gouv.fr/antiquites-orientales/fr/musee-des-antiquites-de-rouen)
distinguishes Henri de Genouillac's 1941 bequest from the gift by
his nephew Michel in 2017. The [*Iraq* 79 article abstract](https://doi.org/10.1017/irq.2017.8)
defines the nephew's group. Nine primary CDLI references to this
article establish the relevant collection for `europe_rouen`.
The 2017 gift is a group statement. No new inventory is assigned.
[Andersson (2012), Abbreviations and Sigla, HG](https://uu.diva-portal.org/smash/get/diva2%3A503415/FULLTEXT01.pdf#page=37)
supports a historical private collection for three other entries.
The available sources leave their individual transfer dates open.

## Lu-Ningirsu

`europe_judge` covers 13 non-Istanbul links to Table 4 and five
additional comparisons in Gábor Zólyomi, [*CDLB* 2017:2](https://www.academia.edu/34428312/The_Secret_Life_of_Lu_Ningirsu_the_Judge).
It records date proposals for six undated or broken documents,
including VAT 12823, and the author's distinction between possible
namesakes. The cited seal numbers for MVN 12 78 and Rochester 216
differ, while the current CDLI records have the same number. The
paper's date for BM 19472 differs from CDLI. A locator for NYPL 391
also requires review. The rows record the published discussion and
its qualifications. No personal identity is assigned.

## Munich and Scheil's copy

`europe_scheil` checks P332631 against V. Scheil, [ZA 12 (1897),
p. 261 no. 5](https://archive.org/download/zeitschriftfuras1218deut/zeitschriftfuras1218deut.pdf#page=271)
and the discussion on p. 263. This is the fifth example in the same paper
used by the Istanbul review. Scheil gives Mosul and says the tablet's
whereabouts were unknown. The later catalogue reference is ZA 91, p. 211,
ÄS 1305 in Munich. The seven printed lines include an indented fifth line
and the first line uses x for the disputed sign. The CDLI text has six
lines excluding the seal. To verify the Getty scan digest pass
`--verify-cache ../cache/istanbul` with `za12full.pdf`.

## Dispersed collections

`europe_molina` transcribes references from Manuel Molina,
[*The Corpus of Neo-Sumerian Tablets: An Overview* (2008)](https://www.academia.edu/10126771/_The_Corpus_of_Neo_Sumerian_Tablets_an_Overview_en_S_Garfinkle_J_C_Johnoson_eds_The_Growth_of_an_Early_State_in_Mesopotamia_Studies_in_Ur_III_Administration_Biblioteca_del_Pr%C3%B3ximo_Oriente_Antiguo_5_Madrid_2008_pp_19_53),
pp. 40–42, nn. 94, 97 and 101. Twenty-nine named items match the
CDLI publication numbers and collection records. These include the
16 Amherst tablets cited in Watson's Birmingham inventory list and
three with BCT 2 concordances. BCT 2, 190 appears under two former
collections. The seven other MVN 5 entries catalogued under Harding-Smith
and the eight Wengler entries in OrSP 5 and 6 have collection-level
references only. Auction or publication totals refer to the groups.
No lot number or subsequent transfer is inferred. The survey's
Amherst–Yoshida references are handled below.

`europe_yoshida` checks 20 records against the local BDTNS export,
supplied by default at `enrichment/evidence/bdtns.jsonl.gz` or via
`--bdtns`. Eighteen CDLI records assigned to collection 852 carry
Yoshida labels even though the collection metadata names the National
Postal Museum in Ottawa. The survey identifies the Hiroshima collection
on p. 28 and names individual former Amherst items on p. 40 n. 94.
For 12 ASJ 10 items the table preserves the divergent page references
in CDLI and BDTNS. The item numbers agree. Only two have explicit
concordances in n. 94. The other ten have collection-level evidence.
For no. 19, Yoshikawa's later reference to pp. 254–255 supplies a third
locator. The ASJ issue itself was unavailable for comparison.

The [Kokushikan University archive](https://www.kokushikan.ac.jp/research/ICSAI/publication/)
provides Mamoru Yoshikawa, [*Al-Rāfidān* IX (1988), pp. 195–200](https://www.kokushikan.ac.jp/research/ICSAI/publication/pdf/0285_4406_009.pdf#page=250).
The catalogue on p. 195 specifies Keiryoh Yoshida, Hiroshima, and
provides seven pairs of dimensions and the author's dates. The scan
contains the editions and English translations on pp. 195–197 and
copies on pp. 198–200. The PDF page is the printed page plus 55 in
this article. No. 6 is Amherst 80 Right, day 10. [Mander (1994),
nos. 33–34](https://www.academia.edu/9805816/An_Archive_of_Kennelmen_and_Other_Workers_in_Ur_III_Lagash_Supplemento_80_Annali_dellIstituto_Universitario_Orientale_di_Napoli_54_1994_)
distinguishes the day 8 and day 10 entries. The edition, measurements
and figure links therefore go to P100919, Amherst 80b. P100918 retains
the competing citation for review, with the 80a entry from Mander.
Use `--verify-cache ../cache/europe` with the full issue named
`raf_ix.pdf` to check the digest. The issue is 163 MiB.

## Truro and the Schøyen Collection

`europe_truro` links P100286 to the [Kassiteros Project draft](https://kassiteros.org/research/cuneiform-in-cornwall/)
by Ben Sumpter, September 2026. The first worksheet of the v0.4 workbook
names Truro 01, CMAG 1923.32.00 and Walker's publication pages and plates.
The history section identifies Harding Smith and the gift by de Pass.
The purchase route remains open. The project discusses 19 objects.
Only one of its records matches the Girsu corpus by P number and
inventory. The workbook's provisional summaries and other media are
excluded. Use `--verify-cache ../cache/europe` with `truro.xlsx` to
verify the file digest, first worksheet size and identifying cells.

`europe_schoyen` links P114422 to the [collection bibliography](https://www.schoyencollection.com/120-about-schoyen-collection?start=8)
under Sollberger, *The Pinches Manuscript*, tablet 202. CDLI and BDTNS
give MS 1726 and the later CUSAS 39 reference. The [series list](https://www.schoyencollection.com/bibiolgraphy-images-pictorial-reference/schoyen-collection-series)
supplies the volume's MSC number. The second Girsu record, MS 4340,
lacks an individual reference in these sources. The local BDTNS input
is checked as for `europe_yoshida`. Optional `--verify-cache` checks
the HTML files `schoyen` and `schoyen2`.

## Fitzwilliam accounts

`europe_fitzwilliam` checks both Fitzwilliam records against
Palmiro Notizia, [*I testi dei messaggeri da Ĝirsu-Lagaš della Terza Dinastia di Ur*](https://www.academia.edu/432544/I_testi_dei_messaggeri_da_%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur),
Nisaba 22 (2009), p. 312. The references to FM 56 and FM 57 in
Szlechter, RA 59, match the inventories and distinctive text anchors.
The table under *Prodotti ittici* identifies the six-day allocation
in FM 56. Table 4 gives 19 sila of beer for two people in FM 57.
CDLI gives separate readings of one and nine sila. The first numeral
requires collation. The Fitzwilliam catalogue host failed certificate
verification during the robots check. These records use the scholarly
citations only.

## Durham

`europe_durham` uses the project's local copy of Marcos Such-Gutiérrez,
[*CDLJ* 2015:3](https://cdli.earth/articles/cdlj/2015-3), §§1.2–1.3,
2.3, 2.22–2.25 and 2.36. The paper covers 39 objects. Six match the
Girsu corpus by direct P links and inventory, covering all six CDLI
entries for collection 64. Its tables give 1,266 numbered lines
with parallel English cells, excluding a numbered blank line in
§2.22 and unnumbered lacunae. The counts agree with the CDLI
translation lines. Five ATF headers cite 2015/002. The article itself
and publication 1777543 specify 2015:3.

The paper records the Northumberland acquisition for five entries.
The sixth, P114408, has separate measurements for the tablet and the
reassembled envelope. P361740 has a sealed, unopened envelope. Its
dimensions and edition refer to the outside. The paper's historical
sale attribution for P114408 is qualified in light of Everling's
account. The article carries CC BY 4.0 with separate terms for images.
Optional `--verify-cache ../cache/cdli` uses lxml to check the
uncompressed SHA-256, issue, licence, section headings and line counts
of `cdlj-2015-3.gz`. The table rebuilds from the transcribed facts
without a network request.

## Pasture plots

`europe_greco` checks Angela Greco, [*CDLJ* 2021:2](https://cdli.earth/articles/cdlj/2021-2),
published online on 24 January 2022. The 29 numbered texts in §5
include 27 corpus P IDs with 798 numbered lines and parallel English
columns. The count includes a numbered blank line and a numbered
lacuna without English text. Texts 10 and 16 cite P209417 and P109005,
outside the corpus. P100286 is a comparison in §5.1.2.1.2. The
collection list repeats no. 17. The edition identifies TCTI 2, 4177
as no. 18. The two section mismatches in BDTNS 031727 and 044519
are checked against the exact edition headings for texts 11 and 18
in [the locator reviews](publication_reviews.jsonl). Rerunning
`acquire.reviewed` qualifies only these references while retaining
the BDTNS work and format credits. Dates for texts 2, 3 and 21 preserve the alternatives
in the article. The square form of text 21 is a proposal in n. 4.

The herd counts retain the author's plus signs and distinguish totals
derived from the published species counts. Text 2 gives 2025+ against
subtotals of 923 and 1104. Texts 8 and 19 have conflicting totals
in the subsequent comparisons. Text 5 has a separate lower estimate.
For text 22 only a partial figure is given. The licence is CC BY 4.0
with separate image terms. Optional `--verify-cache ../cache/cdli`
checks `cdlj-2021-2.gz` with lxml, including the direct links, edition
headings, numbered rows and reported counts.

## Barley and silver

`europe_cripps` uses Eric L. Cripps, [*CDLJ* 2017:2](https://cdli.earth/articles/cdlj/2017-2).
The 157-row appendix contains 71 Girsu observations on 40 tablets.
The export preserves the row order within each tablet, including repeated
values. Each locator counts from the first data row in the complete
appendix. The ratios and summary means are the author's values in
sila of barley per shekel of silver. The additional discussion of
CTNMC 53 in §8.1.7 is separate from the appendix. Eight further
comparison records have no ratio assignment. Four items link to
translated passages, including the excerpt from MVN 8, 179.

Table 2 links HLC 270 to P109917 and Nisaba 18, 95 to P374364.
The printed references, appendix and CDLI agree on P110144 and
P374634 respectively. P109917 receives only its own HLC 39 entry.
The appendix cites Table 1 for MVN 9, 96, which appears in Table 2.
The link to P102770 remains a candidate because the cited plate
differs. The article carries CC BY 4.0 with separate image terms.
Optional `--verify-cache ../cache/cdli` checks `cdlj-2017-2.gz`
with lxml, including the linked records, all 71 appendix rows and
the summary means.

## Access and coverage checks

The Russian open-data export's section 9 (documents and rare books)
was checked separately. It has 2,965 rows and no matching inventory
in either museum's relevant series. The main archives cover sections
6 and 13 as described above. The four unmatched Hermitage records
are P211408, P211409, P211468 and P212338. The last carries the
placeholder `Erm AAA`.

The [Berlin search](https://search.smb.museum/?q=Girsu) returned a
statuette and the Telloh search returned no results. The catalogue
search for VAT 2200 did not establish the tablet. The Berlin
registers and Reisner's publication are covered by other modules.
NINO's public page describes an internal catalogue and the Leiden
library's ongoing work to connect it to public finding aids. The
library restricts automated access. Geneva's museum catalogue was
unavailable for direct checks. [Numistral's collection history](https://www.numistral.fr/fr/tablettes-cuneiformes)
documents the Strasbourg holdings. It gives no individual measurements.
The [Liverpool article](https://doi.org/10.5356/orient1960.16.1)
is indexed by J-STAGE. Its PDF path is excluded by robots rules.
The UK Museum Data Service search for 51.63.167 and A.1236_1982
returned no objects.
Direct checks of the Durham and Edinburgh museum sites stopped at
the robots checks. The local Durham article supplies the six matches above.
