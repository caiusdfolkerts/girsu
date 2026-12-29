# French collections and publication concordances

The twelve files below add evidence to the Girsu P records. Each preserves the
source’s own numbers. A disagreement calls for inspection of the named
sources. The CDLI record remains unchanged.

| Evidence file | Rows | What the row establishes |
|---|---:|---|
| `paris_louvre` | 8 | Additional museum entries for six confirmed matches and two candidates |
| `paris_louvre_relations` | 2 | Reciprocal catalogue links to an associated fragment and a reconstruction |
| `paris_publications` | 43 | Individual publication pages, illustrations, physical observations and comparisons, including an auction lot and one composite |
| `paris_notizia` | 108 | Page references and date readings in chapter 6 of Nisaba 22 |
| `paris_years` | 151 | Direct citations in Molina 2023, including seven explicit P labels |
| `paris_collections` | 156 | Context at collection, group or edition level, with no individual media claims |
| `paris_review` | 11 | Inventory and publication disagreements, four AF labels and two shared BDTNS records |
| `paris_excavations` | 85 | Comparison of field numbers and material descriptions, with published measurements and figure references for two objects |
| `paris_babylone` | 7 | Two 2025 articles on the Allotte de la Fuÿe material and on New Sumerian objects in the Jeu de Paume database |
| `paris_tello` | 14 | Find locations, copies, measurements and comparisons in Nouvelles fouilles de Tello |
| `paris_janneau` | 66 | Illustrated texts, seal legends, inventory citations and references in Janneau’s chronology |
| `paris_labels` | 28 | French inventory variants, component scope, accession numbers and five printed comparisons |

These are overlapping sets, with 575 observations on 498 distinct P records,
reviewed on 26–27 December 2026. Recorded page numbers refer to the printed work. PDF page
fragments count from one. The evidence includes links, credits and factual
observations only. Consult each source’s terms before reusing its text, images
or drawings.

## Rebuild

Run from the repository root with the distributed CDLI inputs, ORACC,
Louvre, BDTNS, BDTNS index, BDTNS work and `yale_delaporte` evidence in place.

```sh
python3 -m enrichment.acquire.paris_louvre --cache /path/to/paris-cache --download
python3 -m enrichment.acquire.paris_louvre_relations
python3 -m enrichment.acquire.paris_publications
python3 -m enrichment.acquire.paris_notizia
python3 -m enrichment.acquire.paris_years
python3 -m enrichment.acquire.paris_collections
python3 -m enrichment.acquire.paris_review
python3 -m enrichment.acquire.paris_excavations
python3 -m enrichment.acquire.paris_babylone
python3 -m enrichment.acquire.paris_tello
python3 -m enrichment.acquire.paris_janneau
python3 -m enrichment.acquire.paris_labels
python3 -m unittest enrichment.tests.test_paris
```

Only the first command needs a network connection on a fresh machine. It
fetches eight public Louvre JSON entries one at a time, observes a minimum
three-second interval and resumes from the local cache. Omit `--download`
for a cache-only build. The optional `--cache /path/to/paris-cache --download`
on the second command checks the two related entries against the museum JSON.
Each row gives the metadata digest and museum
revision date when available. The other commands reconcile the reviewed
tables in the modules with local evidence. No publication scans or
transliterations are required for these checks. If a checked locator,
inventory or inscription changes, review the source before updating the
table. Every command accepts `--cdli` and `--output`.

## Louvre coverage and exceptions

The additional entries use [the Louvre adapter](louvre.md) and its rights
handling. Together the two files cover 758 of the 870 CDLI Louvre records.
Of these, 752 have confirmed museum entries and six are candidates. A further
candidate, P115965, belongs to CDLI’s anonymous collection. Altogether
the eight additions contribute 14 credited photo links and eight sets of
measurements. The [Louvre terms](https://collections.louvre.fr/en/page/cgu)
distinguish entry text under the Etalab Open Licence from separately
controlled photography. Preserve museum attribution and revision dates.
Open the original links in a new window without embedding the photographs.

* P128479 has CDLI AO 03163. The [museum entry for AO 3463](https://collections.louvre.fr/ark:/53355/cl010159102)
  supplies RTC 326, T 639 and RA 5 p. 91. [ePSD2](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P128479)
  agrees on the RTC text and AO 03463. [Janneau, p. 41](https://archive.org/download/unedynastiechald00jannuoft/unedynastiechald00jannuoft.pdf#page=61),
  no. 6, also prints AO 3463 and RTC 326. Both inventory readings survive.
* P128476 already has [AO 3460](https://collections.louvre.fr/ark:/53355/cl010159069).
  P128442, RTC 289, has no Louvre assignment here. The old MIO 759
  reference belongs with the Istanbul evidence. The separate RTC scan
  evidence handles plate and index discrepancies.
* P200636 matches [SB 6727](https://collections.louvre.fr/ark:/53355/cl010180400)
  by inventory but remains a candidate because the museum reports Suse.
  TG 4023 alone does not distinguish an AO 13017b entry. No ARK was
  assigned by sequence alone. The 112 records without a match include
  missing, incomplete and unpublished inventories.
* P109176 and P109177 cite figs. 5 and 6 on plate 41 of *Découvertes
  en Chaldée*. Respectively, [BDTNS 000006](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=000006)
  and [BDTNS 000007](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=000007)
  also name P491804 and P491805. These second labels lead to external
  records. The candidate links carry no measurements or media from them.
* The Louvre links [AO 191](https://collections.louvre.fr/ark:/53355/cl010143866)
  and [AO 197](https://collections.louvre.fr/ark:/53355/cl010144428)
  as fragments. The entries reverse the roles of the people in the
  dedication, and the second entry’s bibliography concerns Akkadian
  royal inscriptions. No physical join is inferred. The museum links
  [AO 153](https://collections.louvre.fr/ark:/53355/cl010121690) to
  [AOmg 219](https://collections.louvre.fr/ark:/53355/cl010210609), a painted
  plaster reconstruction. Its 36 cm diameter applies to the cast.
* CDLI and [ePSD2](https://oracc.museum.upenn.edu/epsd2/catalogue/P254402)
  give P254402 the tentative accession AOTb 305 ?. The Louvre assigns
  [AOTb 305](https://collections.louvre.fr/ark:/53355/cl010155565) to
  AO 31469, dated to the Akkadian period. [Huber, catalogue p. 43](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=50)
  and [text no. 155](https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/a463ff06-c5be-4697-a786-8a9859927453/content#page=310)
  document an issue of fodder. CDLI gives a different date, language
  and classification. This comparison carries no museum assignment.

## Allotte de la Fuÿe and the André-Salvini volume

The [2025 volume](https://doi.org/10.32028/9781805830245) is available under
CC BY-NC-ND 4.0. The links use the publisher’s PDF.

* [Jaroslaw Maniaczyk, p. 169 and n. 1](https://www.archaeopress.com/Archaeopress/download/9781805830245#page=207)
  identifies MVN 10 no. 196 as AO 32471, supporting the BDTNS label on
  P115963. The article pairs nos. 198–199 with AO 32486 a and b. CDLI
  P115965 covers 198. The [Louvre entry](https://collections.louvre.fr/ark:/53355/cl010208779)
  pairs both numbers, labels the tablet B and its envelope A, and gives
  Drehem as the findspot. The entry cites p. 168. Its measurements and
  four images remain associated with the combined entry.
* Manuel Molina disputes the pairing of the tablet and envelope in
  [BDTNS 023293](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=023293).
  P115965 therefore has a candidate museum number. For P115963,
  [BDTNS 023291](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=023291)
  reports a sale description naming Drehem. CDLI gives Girsu.
* The paper lists Artcurial sale 2365 lots 1–17, 19–21 and 23–25 for
  24 acquired pieces. BDTNS gives the range AO 32469–32492 for two
  anonymous records. The ePSD2 lot for P472718 is 18, absent from the
  list. The [Artcurial description of lot 18](https://www.artcurial.com/en/sales/2365/lots/18-a)
  gives 4.8 × 3.7 cm for a tablet in a sealed envelope. It supplies no
  subsequent owner. P472721 has lot 20. No individual AO number was inferred.
* [Nicolas Benoit and Anne Dunn-Vaturi, p. 32 n. 55](https://www.archaeopress.com/Archaeopress/download/9781805830245#page=70)
  cite P108531, P135734 and P453060 in a name search. The exact string
  `lu2-ka-ni` could not be located in the supplied ATF for P453060.
  The cited searches do not establish personal identities or ownership.

The French union catalogue records family gifts to
[Versailles](https://ccfr.bnf.fr/portailccfr/ark:/16871/006FRFONDS-786466101-4216)
and [La Rochelle](https://ccfr.bnf.fr/portailccfr/ark:/16871/006FRFONDS-173006102-4777)
in 1962 and 1957 respectively. Eleven library records carry this context.
The BDTNS index explicitly pairs BV 15, BV 16 and CFC 106 with AF 308,
AF 303 and AF 330 respectively. None of the library notices establishes a
specific AF number.

## French inventory labels

The [Molina survey](https://www.academia.edu/10126771/_The_Corpus_of_Neo_Sumerian_Tablets_an_Overview_en_S_Garfinkle_J_C_Johnoson_eds_The_Growth_of_an_Early_State_in_Mesopotamia_Studies_in_Ur_III_Administration_Biblioteca_del_Pr%C3%B3ximo_Oriente_Antiguo_5_Madrid_2008_pp_19_53),
pp. 23–24 and n. 17, gives historical counts. The BDTNS index and ePSD2
agree on eight MVN 10 labels with alternate prefixes MP, M.d.S. and S-G
and on four numbered Aynard items. The AF reference on the Aynard items
has no number. P127824 retains Blanchet 2 and Chandon de Briailles 1 as
conflicting labels. The survey lists these collections separately.

* P108810 has two fragments, AO 447 and AO 448. Both museum entries
  give DAS 13 and AOTc 13. For P109077 the museum distinguishes the
  envelope AO 27549 A and tablet AO 27549 B. Both cite DAS 363 and
  T. 198. BDTNS and ePSD2 list tablet and envelope. CDLI gives the
  unsuffixed inventory AO 27549 and the AOTc 363 number of the envelope.
  The Louvre lists two heights under A without assigning each to a part.
* P109016 retains the uncertain CDLI suffix `bis ?`. The [Louvre
  entry](https://collections.louvre.fr/ark:/53355/cl010149235) with
  AOTc 287 and DAS 287 also cites E1.9.1.3 and ABW Ean. 1.
  [ETCSRI Q001056](https://oracc.museum.upenn.edu/etcsri/Q001056) and
  [ePSD2 P222399](https://oracc.museum.upenn.edu/epsd2/catalogue/P222399)
  give AO 02436 among the components of Eannatum's stele. The museum
  association remains a candidate for the administrative tablet.
* P226944 and P227480 share the AO 3298 A label. [Parrot p. 227 n. 387](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=257)
  cites AO 3298 a without distinguishing the exemplars. P315454 and
  P315455 share the museum entry for AO 13003 with field numbers TG 3013
  and TG 3012. No individual image assignment follows.
* [BDTNS 028409](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=028409)
  and [028664](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=028664)
  identify AOTc 037 and AOTc 369, grouped at Delaporte T. 113. RA 62
  p. 14 no. 22* and 22 concern different records. CDLI reports AO 2530
  missing. The impression attribution remains a source assertion.
  [BDTNS 000732](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=000732)
  and the Louvre agree on AOTc 332 for P128445. T. 309 is unresolved.
* Niederreiter p. 76 nn. 7–8 compares P480065 with five other P records,
  naming the editions and lines. Those locators apply to the comparisons.

## Excavations and materials

CDLI cites André Parrot, *Glyptique mésopotamienne* (1954), for 82 records
in the Louvre collection. Of these, 80 have a matching museum inventory.
The 1954 references here come from CDLI. The [1948 plates](yale.md)
were checked separately. P511527 and P512190 have no museum match.
The museum and CDLI agree on 74 field numbers. Four entries have no
Louvre field number. The two conflicts affect the following group.

| CDLI record | Louvre inventory | CDLI field number | Louvre field number |
|---|---|---|---|
| P511430 | [AO 15480](https://collections.louvre.fr/ark:/53355/cl010140233) | T 0331 | T. 299 |
| P511422 | [AO 15481](https://collections.louvre.fr/ark:/53355/cl010140234) | T 0299 | T. 504 |
| P511448 | [AO 15482](https://collections.louvre.fr/ark:/53355/cl010140235) | T 0504 | T. 504 |

Parrot’s earlier *Tello* discusses the motifs on
[p. 256](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=286)
and [p. 261](https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf#page=291).
The scorpions above swimming geese support T 0331 on P511430.
The motif occurs on other seals too. Parrot puts scorpions below an
intercession scene on TP 504, matching P511448. The Louvre describes
three geese in the lower register on P511422. Both of its field numbers
remain candidates. The 7.5 cm diameter on that 3.3 cm high cylinder
also merits review. For P511424 the Louvre
classifies [CCO T 301](https://collections.louvre.fr/ark:/53355/cl010140157)
as a catalogue number. CDLI cites a 1920 work, whereas the museum reports
excavation in 1931–1932.

Of the 80 material comparisons, 22 terms agree, 22 differ in specificity,
three are qualified by the museum and 33 give different materials. For 23,
CDLI has diorite and the Louvre has serpentine. These are catalogue
comparisons. They supply no new mineralogical identifications.

Five other material comparisons concern P226530, P234639, P315451,
P498052 and P538727. Two have further published evidence.

* [Claudia E. Suter, JCS 43–45, pp. 63–65](https://doi.org/10.2307/1359846)
  and [Suter 2010, pp. 322–323](https://www.academia.edu/3286879/Ur_III_Kings_in_Images_A_Reappraisal)
  explicitly join the upper fragment AO 36 and the Istanbul lower
  fragment EŞEM 438 on P226530. The approximate 20 cm height and the
  steatite identification refer to the joined pieces. The Louvre entry
  measures its own fragment. The two articles may repeat a drawing.
* [Desset, Marchesi, Vidale and Pignatti, JNES 75, pp. 71–84](https://doi.org/10.1086/684811)
  identify coral-bearing limestone for AO 153, P498052. CDLI gives clay
  and the Louvre gives marble. The measured fragment and reconstructed
  rim are separate. The museum and article give different dimensions.
  The figure references link to the papers, with credits for the named
  images. Some hosts restrict full-text access.

## Printed witnesses

[Gaston Cros, Léon Heuzey and François Thureau-Dangin, Nouvelles fouilles de Tello (1910)](https://archive.org/details/nouvellesfouille00crosuoft)
covers all eleven direct CDLI citations. Seven drawings on
[p. 185](https://archive.org/download/nouvellesfouille00crosuoft/nouvellesfouille00crosuoft.pdf#page=199)
have individual inventory captions. The excavator tentatively places AO 4198
in the 1904 campaign on p. 248. Plan E marks the AO 4194 and AO 4359 find
locations. Plan F locates a pair of inscribed door sockets. The measurements
of the 1903 discovery support P227481. Its 1904 counterpart remains a
candidate for P227482. The report discusses two earlier finds as a group
without mapping their AO suffixes.

[Charles Guillaume Janneau, Une dynastie chaldéenne (1911)](https://archive.org/details/unedynastiechald00jannuoft)
supplies figures for all ten direct CDLI citations. Fig. VII identifies
P109301 as a tablet in Paul Toscanne’s private collection at publication.
Fig. XI cites an unnamed private collection for P200613. Neither passage
establishes later custody. Sixteen entries on pp. 40–42 pair AO and RTC
numbers. The chronological comparisons retain their roles and the
positions of the printed year entries. A citation for a governor or a
spelling carries no new date assertion. Three records in the range
RTC 276–280 appear only as part of that comparison.

The [fig. XVIII notes](https://archive.org/download/unedynastiechald00jannuoft/unedynastiechald00jannuoft.pdf#page=74)
read the quantity and month on AO 2450 differently from CDLI. Janneau
treats RTC 429 as another witness. CDLI, BDTNS and the
[Louvre catalogue](https://collections.louvre.fr/ark:/53355/cl010123704)
associate both references with P128582. The differences are recorded
alongside the two faces and seal legend.

* [Henri de Genouillac, “Tablettes d’Ur” (1909)](https://archive.org/details/hilprechtanniver00leip/page/n180/mode/1up),
  pp. 137–141. The six Schlumberger hand copies and measurements are cited
  separately. P109335, no. II, begins on p. 138, although CDLI gives 140.
  The two widths on no. III remain widths. The 1909 collection name is
  historical, including for the Strasbourg tablet and envelope.
* [Paul Toscanne, RT 31 (1909)](https://archive.org/details/recueildetravaux31masp),
  pp. 129–132. Sections M, N, O and Q–R identify four different seals.
  The drawings at the top and bottom of p. 130 distinguish P500139 from
  P200647 despite overlapping CDLI page ranges. The linked translations
  cover the seal legends. The source supplies no AO number for N.
* [Charles-François Jean, Šumer et Akkad (1923)](https://archive.org/details/sumer-et-akkad-contribution-a-lhistoire-de-la-civilisation-dans-la-basse-mesopotamie),
  nos. 140–141, plates CXXV and LXVII, with French translations on p. 122.
  [Léon Legrain, Le temps des rois d’Ur (1912)](https://archive.org/details/letempsdesroisdu00legr),
  p. 63, no. 143, supplies an individual catalogue entry. Historical
  claims in the prefaces about acquisition and provenance concern groups.
* [Zoltán Niederreiter, Akkadica 135/1 (2014)](https://www.academia.edu/8112953/2014_Fourteen_Ur_III_texts_belonging_to_the_Biblioth%C3%A8que_de_l_Arsenal_and_the_D%C3%A9partement_des_Monnaies_m%C3%A9dailles_et_antiques_Akkadica_135_2014_73_106),
  p. 73 n. 2 and p. 74. Durand’s Collection E is reconciled with the BnF
  labels. The second printed 15, marked *sic*, gives H.878. The association
  with CDLI no. 16 remains tentative. The dimensions of AA.TC.66 are in
  millimetres. The publisher limits the offprint to private use.

[N.A.B.U.](https://sepoa.fr/nabu/) is published by SÉPOA. Authors retain
rights. The records cite [Lafont on Solesmes](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-1990-1.pdf#page=14),
[Pomponio on two barley accounts](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2012-2.pdf#page=7),
[Lion on Blois](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2012-2.pdf#page=17),
[Steinkeller on six irrigation declarations](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2015-3.pdf#page=10),
[Witzig on Lyon](https://sepoa.fr/wp/wp-content/uploads/2018/01/NABU-_2017-4_DEF.pdf#page=7)
and [Krebernik on AO 58](https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2018-1.pdf#page=9).
The six declarations share a formula. Its translations stay at group
level. Witzig’s proposed relationship between P235286 and P500226 is
tentative. The Lyon dimensions distinguish tablet and envelope. Lion’s
2012 credits apply to the materials she saw then.

## Dates, collections and conflicts

[Palmiro Notizia, Nisaba 22 (2009)](https://www.academia.edu/432544/I_testi_dei_messaggeri_da_%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur),
chapter 6, pp. 111–161, cites 43 DAS, 32 RTC, 31 Jean RA 19 and two
Hilprecht items checked here. The tables retain date variants across
pages. P108926 has a day reading of 12 on p. 115 and CDLI ATF reverse
10, compared with 22 in CDLI catalogue metadata. P108941 cites 182 in
one CDLI publication field but carries designation DAS 192, corroborated
by [Louvre AO 27425](https://collections.louvre.fr/ark:/53355/cl010151736).
[AO 27415](https://collections.louvre.fr/ark:/53355/cl010151726) is DAS 182.

[Manuel Molina, “I nomi di anno” (2023)](https://www.academia.edu/115342260/_I_nomi_di_anno_in_F_Pomponio_ed_Il_regno_della_Terza_Dinastia_di_Ur_Studi_Semitici_NS_25_Roma_2023_pp_259_298),
pp. 259–298, supplies local chronological labels. The article explicitly
names P491924 (AO 3366) on p. 261 and P453231 on p. 268. Confirmed
citations may contain tentative year assignments. The asterisk denotes
uncertainty in the source chronology. Ur-Namma letter labels cannot be
compared mechanically across systems.

The [additional index](paris_years.tsv) transcribes references from the
lists on pp. 261–269 and individual examples in the discussion through
p. 288. It adds 104 tablets to the 47 previously indexed.
The adapter checks 94 edition locators against CDLI and ePSD2. For ten
others it checks an exact publication and designation in a confirmed
BDTNS record linked to that P number, together with the CDLI and ePSD2
inventories. These include the seven CBT references. In the case of
P388794, Molina, BDTNS and ePSD2 agree on SEL 34–36, p. 277 no. 1.
The different CDLI locator remains in its source. BDTNS identifies
Studi Mayer p. 62 as the edition of P208505. It also lists that page
as a study of P200585. The check requires the correct publication role
and rejects an edition locator reused on a different P.

Each P number has one reference to the chapter. The 136 year-list entries have
140 observations of year labels, including 29 tentative ones. MVN 7,
61 occurs twice under SH08 A on p. 264 and is counted once. RTC 285
occurs under SH09 and SH10 on separate pages. RTC 284 has no such
citation. The question marks on RTC 232 and CBT 3 BM 25978 qualify the
citations themselves. No additional reference is assigned from a matching
date, an abbreviated formula or a catalogue number adjacent to a citation.

The other 15 entries have a blank label in the index and an empty
`year_name_observations` array. The source's discussion is recorded
separately. It concerns Šabanasig on p. 268, the oracle consultation
on p. 273 n. 8, the archive and messenger texts on pp. 283–284 and
AMB-08b on p. 288. P361973 occurs in the discussion on p. 268 and in
the list on p. 269. The dates in the list are unchanged. The six cases
on p. 273 remain open between AS03 and AS04. The author could not
verify the catalogue text cited on p. 283 n. 18. His classification
of BM 23446 as a messenger text on p. 284 is tentative. The aggregate
graphs at the end of the chapter provide no individual tablet references.

Institutional context comes from the [ECHO project history](https://echo.mpiwg-berlin.mpg.de/content/cdli.html),
[ICP rights notice](https://echo.mpiwg-berlin.mpg.de/content/cdli/icp.html),
[AOROC programme Manent](https://archeo.ens.fr/humanite-numerique/numerisation-des-tablettes-cuneiformes-de-l-ephe/),
[Molina’s 2008 survey](https://www.academia.edu/10126771/_The_Corpus_of_Neo_Sumerian_Tablets_an_Overview_en_S_Garfinkle_J_C_Johnoson_eds_The_Growth_of_an_Early_State_in_Mesopotamia_Studies_in_Ur_III_Administration_Biblioteca_del_Pr%C3%B3ximo_Oriente_Antiguo_5_Madrid_2008_pp_19_53),
[Lambert’s review](https://www.persee.fr/doc/syria_0039-7946_1972_num_49_3_8535_t1_0451_0000_1),
[the Annuaire notice](https://www.persee.fr/doc/ephe_0000-0001_1978_num_1_1_6515)
and [Lecompte and Pariselle’s abstract](https://doi.org/10.1017/irq.2017.8).
The 83 ICP and 11 EPHE records receive project context only. A collection
digitization project cannot establish a specific image, model or transfer.
Article and review metadata from Persée are limited to the public indexed
notices. No scan was acquired there.

The [Fels library notice](https://www.icp.fr/a-propos-de-licp/actualites/a-la-decouverte-des-tresors-de-licp)
reports nearly 800 cuneiform tablets across periods. For P127714, CDLI
gives ICP without a number, while [BDTNS 006107](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=006107)
gives Istanbul L –––. The shared TÉL citation remains tentative.

The [EPHE publication list, p. 3](https://www.ephe.psl.eu/sites/default/files/2023-02/Catalogue_HEO_2023.pdf#page=3)
dates Durand’s DoCu volume to 1981. CDLI, BDTNS and [A. Caron, MAGUR 2026 no. 5, p. 36 n. 2](https://www.academia.edu/164688968/R%C3%A9flexions_sur_le_prisme_Ninive_B_d_Assarhaddon_et_l_exemplaire_HE_323)
give 1982. Caron reports 628 entries and 486 items held at publication.
[Guichard, N.A.B.U. 2017/41, p. 75](https://sepoa.fr/wp/wp-content/uploads/2017/04/NABU-2017-2-DEF.pdf#page=23)
describes the Digibarchi photography campaign. The [AOROC report, p. 111](https://archeo.ens.fr/wp-content/uploads/2026/09/hceres2023-2024_activites_poleHN.pdf#page=7)
gives a separate project starting in 2019, with 630 tablets or envelopes
and about ten bricks. These counts refer to different surveys. The named
HE 259 and HE 323 examples lie outside this corpus.

ORACC and the BDTNS index agree on two Béghin numbers that conflict with
CDLI, with the original inventory still unchecked. Both sources also pair
ICP 449 with AF 192. Two references to RA 19 no. 72 and the competing
assignments of TÉL 051 remain separate. Catalogue agreement on a P number
does not independently prove a physical join.
