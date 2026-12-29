# Following the AfO Register into print

The [AfO Register](https://www.ebl.lmu.de/tools/afo-register) indexes
scholarly discussion. An entry, the study it cites and an edition of
the tablet are three separate things. See the [credits](../SOURCES.md)
and [request receipts](../evidence/afo.json).

This snapshot checked 61,448 search terms and recovered 373 distinct
register records. They give 375 assignments on 339 Girsu entries.
Splitting two compound references at the second identified heading
produces 377 discussion citations. Of these, 372 have an asserted work key,
three have a candidate key and two remain unassigned. A key does not
resolve any uncertainty in the tablet assignment. A reference to a series
or a page in the register supplies no additional evidence of what the
article actually says.

All 375 register references have a printed page. The
[17 register descriptions](../inputs/afo_registers.jsonl) distinguish
compilers, contributors, volume dates and page ranges. Follow the
[Vienna register guide](https://orientalistik.univie.ac.at/publikationen/afo/register/),
the [JSTOR index](https://www.jstor.org/journal/archorie) and the
specific witnesses in each record. Three details matter for lookup.

* eBL's “AfO 29” points to the [register](https://www.jstor.org/stable/41661951)
  for [volume 29/30](https://www.jstor.org/stable/i40078385). Both
  forms are indexed.
* For 48/49 and 53, a combined span in the authority data covers the
  register and the following bibliography. It cannot establish the last
  page of the register on its own.
* For 54 the [printed contents, p. IV](https://orientalistik.univie.ac.at/fileadmin/user_upload/orientalistik/Publikationen/AfO_54_Inhaltsverzeichnis.pdf#page=4)
  give 637–753. [Vienna's research portal](https://ucrisportal.univie.ac.at/de/publications/register-assyriologie-2/)
  gives 637–730. The five cited pages fall within the longer span only.
  The work record gives the printed span and records the discrepancy.

[Article metadata](../inputs/afo_articles.jsonl) records the authorities
used. [Heading rules](afo_works.tsv) apply to the supplied forms only.
The [passage index](afo_passages.tsv) records 48 passages on 47 P numbers
checked in the publications. For each passage the importer verifies the
P number, CDLI citation ID, publication and exact text or plate number
before emitting the locator. Printed and digital pages are separate.

* Tom B. Jones, “Sumerian Administrative Documents”, in
  [*Sumerological Studies*, AS 20](https://isac.uchicago.edu/research/publications/as/20-sumerological-studies-honor-thorkild-jacobsen-his-seventieth-birthday),
  pp. 41–61. The catalogue distinguishes 45 mentions, discussions and
  checked passages, including the list in n. 74. On p. 58 the body
  gives CT VII pl. 31b (P108534), while n. 74 gives 31a (P108533).
  The plate positions were checked. Whether both were intended remains
  uncertain. The references retain different assessments.
* I. M. Diakonoff, “Ancient Writing and Ancient Written Language”, in
  the same volume, § F. For ITT 3, 6021 (P111230), the
  [tablet on p. 107](https://isac-assets.s3.amazonaws.com/isac-publications/as20.pdf?VersionId=.qwVIfdMPXj9kNvYV3BoDcxluFq3jP86#page=121)
  and the [seal impression on p. 108](https://isac-assets.s3.amazonaws.com/isac-publications/as20.pdf?VersionId=.qwVIfdMPXj9kNvYV3BoDcxluFq3jP86#page=122)
  have separate ranges and links. The Chicago catalogue dates the book
  to 1976. A 1975 date carried by a reprint is preserved as cited.
* P. S. Vermaak, [“Guabba, the Meluḫḫan village in Mesopotamia”](https://journals.co.za/doi/abs/10.10520/EJC101094),
  *Journal for Semitics* 17 (2008), pp. 454–471. AfO gives 561.
  [The article, p. 462](https://www.ancientportsantiques.com/wp-content/uploads/Documents/PLACES/IndOc-Gulf/Lagash-Vermaak2008.pdf#page=10)
  gives MVN 7, 420 = ITT 4, 8024 (P115266), lines 1–9. The original
  register entry remains. The publisher's URL contains a DOI-shaped
  string for which the Handle API returned no record. It is not
  promoted to a work DOI.

For a replay from a populated eBL cache run
`python3 -m enrichment.acquire.afo --cache "$CACHE/ebl/afo"` from the
repository root. The [main pipeline](../ACQUISITION.md) includes this
step. Recheck changed source forms before editing either table.
No scan, register export or published translation is redistributed.
