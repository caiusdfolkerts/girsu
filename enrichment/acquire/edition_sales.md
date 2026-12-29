# Historical sale catalogues

The reviewed table in [edition_sales.py](edition_sales.py) records factual observations from four public auction records checked on 26 December 2026. Each link points to a source catalogue or lot gallery. No photographs, translations or catalogue essays are reproduced. Rights remain with their holders. A historical listing alone does not establish a current owner or location.

[Christie’s lot 27](https://www.christies.com/en/lot/lot-6312721) and [lot 28](https://www.christies.com/en/lot/lot-6312722) in [Antiquities, sale 19738](https://www.christies.com/en/auction/antiquities-28980/) identify all eight tablets by Amherst inventory, MVN 5 item and BDTNS number. Each of the three lists states the order from left to right. The gallery order differs from the item numbers assigned to each lot in BDTNS. The evidence preserves both systems. The sale gives only the maximum length per lot, so no individual dimensions follow from those lengths. BDTNS labels the sale London. The [New York sale index, PDF p. 126](https://jegercatalogues.com/archives/content/CNY20231122.pdf#page=126) lists 19738 on 21 April 2021. The lots also mention the London art market in their earlier provenance.

[Artcurial sale 3851](https://www.artcurial.com/en/sales/3851) on 13 November 2018 includes [lot 94](https://www.artcurial.com/en/sales/3851/lots/94-a). BDTNS 022588 supplies the same catalogue link. The listing reports unfired clay, a two-sided inscription and dimensions with a missing separator. The French translation dated 1976 corresponds to P127994 in the opening quantities and the messenger’s return from Susa. Some personal names and amounts differ from CDLI, including the second grain quantity on obverse line 5. The evidence preserves the catalogue’s measurement string and flags both differences.

[Artemis Gallery lot 103](https://auctions.artemisgallery.com/auction-lot/old-babylonian-clay-tablet-dense-cuneiform-scri_e144f4688c) on 27 June 2025 matches the lot and item number 194837 in BDTNS 021020. Artemis identifies its tablet as Old Babylonian and supplies no independent concordance with MVN 5 no. 234. The association with P114454 and the dimensions and condition remain candidates.

The [Sotheby’s lot 42 landing page](https://www.sothebys.com/en/auctions/ecatalogue/2003/fine-books-and-manuscripts-including-americana-n07914/lot.42.html) checked on 27 December 2026 identifies the sale and lot. It does not display a description. [BDTNS 034618](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=034618) associates P128334 (Rochester 230) with this lot in New York on 20 June 2003. Its citation ends in “L42 3”. The lot description transmitted by BDTNS dates item iii to the Old Babylonian period, while P128334 is assigned to Ur III. The locator may refer to a picture sequence. The link remains a candidate on the BDTNS citation. No properties of item iii are assigned to P128334.

## Rebuild

Run from the repository root after generating the BDTNS evidence. The CDLI input is the full API JSON Lines archive, including inscriptions. The checks use edition numbers and museum marks and test the Artcurial comparison against selected features of the CDLI transliteration. The BDTNS resolver can use the reviewed lot links directly and preserves supplied third-party links in `source_url`.

```sh
python3 -m enrichment.acquire.edition_sales --cdli "$CDLI"
python3 -m unittest enrichment.tests.test_edition_sales
```
