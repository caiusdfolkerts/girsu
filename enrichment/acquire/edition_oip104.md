# OIP 104, Text volume

[The Institute for the Study of Ancient Cultures](https://isac.uchicago.edu/publications/earliest-land-tenure-systems-ancient-kudurrus) distributes the two volumes of Gelb, Steinkeller and Whiting, *Earliest Land Tenure Systems in the Near East: Ancient Kudurrus*. The [Text imprint](https://isac-assets.s3.amazonaws.com/isac-publications/oip104_text.pdf?VersionId=GjXcNjK8AIiZYvc3lC7Kjk1sokiIHptg#page=4) says published 1991. The institutional description gives 1989 and 1991 for the set. BDTNS tablet citations use 1989, while the work record B001115 gives 1991. Both dates survive in those records.

## Coverage

The numbered catalogue in §5.2, pp. 191–193, and concordance in §5.3, pp. 194–197, identify 15 records in the fixed Girsu corpus. Fourteen agree with earlier Girsu editions by book and item, one with the unique BM 15464 inventory mark. The control file retains CDLI publication identifiers and link numbers. Its additional six rows identify explicit line references in discussions on pp. 34, 54, 55, 99, 249 and 296. These are separate from the numbered sale catalogue. The search did not attempt to identify every unnamed textual parallel or indirect bibliography reference.

Locations include the numbered sale entries, concordance, operative section classification, terminology, sealing and sale tables when present. The classification and sale objects report the authors’ interpretation. Sale prices and property areas do not provide tablet dimensions. For nos. 259 and 326, the sources name NSGU **III** plates 8 and 1. These remain separate from the corresponding texts in NSGU **II**. The labels here are citations through OIP 104 and point to the [Bavarian Academy volume record](https://publikationen.badw.de/de/009605842).

P142554 (no. 203) has a Sargonic attribution in this edition, against CDLI Ur III. Three ZA 53 items are given as Nippur or Nippur(?) and two of them differ by a page from the CDLI locator. The catalogue's Girshu spelling and the use of Lagash in chapter 6 remain attached to their own passages. The reconstructed sealing of no. 342 is a proposal. None of these observations reassigns or merges an object.

## Reproduction

Run from the checkout root.

```sh
python3 -m enrichment.acquire.edition_oip104
python3 -m unittest enrichment.tests.test_edition_oip104
```

With `--scans DIRECTORY`, the builder also verifies the SHA-256 digest of the local institutional PDF named `oip104_text.pdf`. Printed pages in the reviewed range start 18 leaves after the first PDF page. The export contains links and factual observations only. The Text volume is © 1991 The University of Chicago, all rights reserved. The edition was checked on 27 December 2026.
