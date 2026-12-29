# British Museum printed batches and registration review

These supplementary files retain the catalogue readings behind disputed links.
They are based on the 26–27 December 2026 evidence snapshot. The source credit,
terms and historical identifier conventions in [bm.md](bm.md) apply here too.
See [ebl.md](ebl.md), [bdtns.md](bdtns.md) and the ORACC evidence for each
catalogue's attribution and reuse terms. No images, manuscript excerpts or
curatorial descriptions accompany these records.

## Rebuild

Run from the repository root with the private cache used by the British Museum
build. This reuses the filtered 2014 N-Quads cache and CBT text layers. If they
are missing, see [bm.md](bm.md) for the source checksums and download details.

```sh
python3 -m enrichment.acquire.british --bm enrichment/evidence/bm.jsonl.gz \
  --cache "$CACHE" --output enrichment/evidence/british.jsonl.gz
python3 -m enrichment.acquire.british_review --evidence enrichment/evidence \
  --cache "$CACHE" --output enrichment/evidence/british_review.jsonl.gz
python3 -m unittest enrichment.tests.test_british enrichment.tests.test_bm
```

The second command reads the first output and the BM, CDLI, ORACC, eBL and BDTNS
evidence. The inputs are local. Later catalogue downloads may change which
disputed assignments have independent support. The following SHA-256 values
identify the uncompressed inputs for this snapshot.

| Evidence | SHA-256 |
|---|---|
| bm | `82fe6d1cf844a0ad1a58d9bf1acbe2f1728af424f7616ef775e484fb36518509` |
| cdli | `75e33399320b582f8ee6f01bc03d867b22f391e0469f494c616d4bf9e65e` |
| oracc | `01c644453eb1013fd9da82b144a760220b01d5062b39acbfe414b984e6aa90c1` |
| ebl | `f6f530661538d1fd2693317d13ae915d8b884560c2aa6c32bca2951ddee9c86d` |
| bdtns | `ce3d0de1a173d1806387307761f9fae54eeb6b49acf18ea21328f1edb368edb5` |

## Acquisition batches and printed entries

The Trustees of the British Museum published H. H. Figulla's
[Catalogue of the Babylonian Tablets in the British Museum, I (1961)](https://etana.org/sites/default/files/coretexts/20268.pdf)
and M. Sigrist, H. H. Figulla and C. B. F. Walker's
[volume II (1996)](https://etana.org/sites/default/files/coretexts/20240.pdf).
The ETANA scans were checked against the pinned PDF hashes. The measured
inches, registration readings and party names in `british_tables.py` were
checked against the page images. The remaining fields come from the PDF text
layers. Use the exact entry page in `url` and the separate foreword page in
`object.acquisition.url`. Page numbers following `#page=` count from the PDF
cover.

The [foreword, pp. ix–x](https://etana.org/sites/default/files/coretexts/20240.pdf#page=9)
lists purchases for both volumes. We read 56 named ranges. An inventory and
its registration must each fit the corresponding closed interval for the
printed date. Letter suffixes count at boundaries. We never infer a missing
sequence by subtracting inventory numbers. The party is the one named for
the purchase batch, with city or agency information as printed. An acquisition
batch provides no individual excavation provenance. The [foreword, p. x](https://etana.org/sites/default/files/coretexts/20240.pdf#page=10)
explicitly discusses the limitations of these provenances.

Of the 16,417 BM records in the corpus, 8,095 P identifiers have 8,103
printed observations. Eight have two entries. There are 8,069 confirmed
observations and 34 candidates. The printed batch supplies a named source
for 1,012 P identifiers with a confirmed match and no supplier in the
2014 export. Of 8,099 numbered entries, 40 have newly located pages
(31 confirmed, nine candidates). The other four observations have batch
evidence only. Repeated page links are included in the record URL but omitted
from the publication list when BM evidence already contains the same locator.

Volume I contributes 1,705 printed line count groups and 29 manually read
sets of dimensions. The quantities retain their printed order and original
units. The [catalogue conventions, p. ix](https://etana.org/sites/default/files/coretexts/20268.pdf#page=9)
describe the combined face and edge counts. We accepted unambiguous sums
between semicolons and a line-count abbreviation, including the OCR form
`11.`. The output gives no inferred faces or totals. The [volume II
conventions, p. xiii](https://etana.org/sites/default/files/coretexts/20240.pdf#page=13)
distinguish a visible tablet in its case from an unopened case. A seal
mention is a lexical observation and can include a damaged or illegible
impression. A catalogue label such as messenger text is the printed
classification. Missing fields mean no accepted reading.

### Discrepancies

Ten entries have registrations differing from BM evidence. The following
examples preserve the exact readings and their locators.

- [BM 21335–21337](https://etana.org/sites/default/files/coretexts/20240.pdf#page=215)
  have the heading 96-6-30 on p. 199. The foreword and 2014 registrations
  use 96-3-30.
- [BM 23027 and 23028](https://etana.org/sites/default/files/coretexts/20240.pdf#page=267)
  have sequences 27 and 28 where the graph gives 63 and 64.
- [BM 12360](https://etana.org/sites/default/files/coretexts/20268.pdf#page=24)
  and [BM 13553](https://etana.org/sites/default/files/coretexts/20268.pdf#page=134)
  have years 95 and 98 in the brackets. Their BM records give 94 and 96.
- [BM 14302](https://etana.org/sites/default/files/coretexts/20268.pdf#page=197)
  has sequence 403 in both the entry and the graph. The foreword stops at
  402. That record carries a range conflict and no purchase attribution.
- The [foreword, p. xiii](https://etana.org/sites/default/files/coretexts/20240.pdf#page=13)
  identifies a second use of inventory 23157. The transfer from Egyptian
  Antiquities has the prefix E. The duplicate number is preserved separately.

For the 20 Girsu records in the 1897-05-13 purchase batch we also cite
Nadia Ait Said-Ghanem, *Smuggling Cuneiform Tablets in Aniseed Bags*
([Bulletin of the History of Archaeology 32.1, article 2, 2022](https://doi.org/10.5334/bha-667),
[pp. 9–10, notes 60 and 65](https://reference-global.com/download/article/10.5334/bha-667.pdf#page=10)).
The article distinguishes 1896 correspondence from the May 1897 payment
and reports 186, 188 and 184 tablets in the dealer account, Trustees' report
and catalogue respectively. The £32 price and counts concern the batch.

## Disputed registrations

The review covers all 894 inventory conflicts, all 21 missing registrations,
one shared registration, 39 unlocated inventories and one further uncertain
inventory, plus the two disagreements between inventory and lettered
accession on [CBT II p. 65](https://etana.org/sites/default/files/coretexts/20240.pdf#page=81).
One further comparison concerns two BDTNS registrations for P375009.
For P207074 the rejected stamp seal and the confirmed Ur III tablet
are distinguished in the [museum inventory pass](bm.md).
The 960 P identifiers include 504 with a confirmed BM object from the
inventory pass. The review adds 415 confirmed catalogue associations,
of which 407 concern a component. The remaining 37 cases with no prior
confirmed match have candidates and four more remain unresolved. The
three disputed bare numbers coexist with confirmed lettered matches.
Combined BM coverage is 16,376 P identifiers with some confirmed match
out of 16,417, including components. Historical associations do not verify
the current web page.

Each review preserves the original inventory, linked registration and other
catalogue readings with their source URLs. Full inventory comparison strips
decimal padding and folds case and suffix separators. It preserves letters,
question marks, compound marks and prefixes such as E. A matching historical
inventory and registration must be unique in the 2014 department W graph.
A shared BM object or an explicitly uncertain CDLI inventory prevents
an upgrade. The accession checks below retain each source's reading.

- On 413 confirmed assignments the exact registration identifies the
  reviewed RDF subject. A query such as `W_1896-0330-540-a` retrieves
  P107216 through the 2014 registration of BM 21874,a (WCT60801).
  Of these keys 405 concern a component and eight concern the record.
  Original link cautions remain. The modern route has an unverified
  resolver status. A shared key can still retrieve more than one P.
  For instance, `W_1894-1015-104-a` identifies the case of BM 17844 on
  P317673 and occurs on P116508 with the enclosed tablet.
- P375009 has two distinct historical objects under consideration.
  BDTNS 067050 and the CDLI museum link support BM 94745 (WCT118336,
  1901,1012.398). BDTNS 066562 gives BM 93745 (WCT116039, 1901,0415.222).
  The second association remains a candidate. The measurements and
  acquisition details stay on their respective museum objects.
- A confirmed reciprocal eBL or BDTNS association with the full inventory
  and registration can corroborate an otherwise disputed BM link. A matching
  printed entry with the full pair also supports a CDLI registration when
  the accession or the ORACC inventory agrees. An exact ORACC inventory
  together with the complete matching CDLI accession and linked registration
  supports the same historical association.
- Two qualified registrations have the full pair in both BDTNS and eBL
  and only one historical object carrying either mark. On P202287 the
  queried CDLI accession agrees in full with [CBT II, p. 183](https://etana.org/sites/default/files/coretexts/20240.pdf#page=199),
  BM 20904a, case unopened (WCT59820). The association concerns the case.
  On P319306 [CBT II, p. 155](https://etana.org/sites/default/files/coretexts/20240.pdf#page=171)
  has 19960a with sequence 243. CDLI, the graph (WCT58872), BDTNS and
  eBL give 243a. The printed registration remains disputed.
- Where ORACC supplies the full alternate inventory and CDLI supplies only
  the registration link, the result stays asserted. Some ORACC catalogue
  records themselves derive from CDLI. A historical link does not establish
  a current museum page.
- A unique opposite suffix without a full external match is a candidate.
  For example, P374144 has the mark BM 093571A. The historical object
  WCT114625 is 93571, registration 1901,0415.48. The incomplete CDLI
  registration gives only the date. The result retains a possible object
  and its measurements under `details.alternative_inventory`.
- P202315 has the CDLI mark BM 020986a. The BDTNS record, the BM graph and
  [CBT II, p. 188](https://etana.org/sites/default/files/coretexts/20240.pdf#page=204)
  agree on 20986, registration 1895,1017.1026, a case fragment. This
  confirms a component association while preserving the disagreement. For
  P321102 the uncertain CDLI accession keeps the match a candidate.
- P377959 has a disputed CDLI number. The 2014 objects 86278 and 86279
  carry different registrations. The latter agrees with the linked
  registration, eBL and ORACC. Both readings remain visible. P207832 and
  P207833 point to the same historical object, so the review records the
  overlap without unifying the two P identifiers.

On 60 records the primary BM evidence names a case and the number of the
enclosed tablet in the physical description. The entry retains this
statement on the named case alongside the controlled type. A report such
as “Case of 13000” on P141892 (BM 13000,a) does not by itself identify
another P record. For P206913 the BM case and tablet numbers differ
(25102,a and 25108). The pairing remains a candidate.

The qualified inventory search accepts forms such as
`British Museum BM 17240 A` and `Louvre AO 27549.A`. It also searches
the corresponding museum inventory field and the printed inventories.
An explicit field restriction stays in effect. An inventory cited as a
seal carrier can return a seal in the search results, but only the
object's own marks can select it by inventory.

The historical graph and printed catalogues remain the sources of the
museum information. The project makes no changes to CDLI or to any museum
catalogue. No current British Museum web page or preview photograph was
retrieved for this review.
