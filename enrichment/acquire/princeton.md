# Princeton Cuneiform Collection

[Princeton Cuneiform Collection, C0848](https://findingaids.princeton.edu/catalog/C0848),
Manuscripts Division, Department of Special Collections, Princeton University
Library. Sylvia Yu prepared the finding aid in 2010. The Chiera series draws
on the [1921 catalogue](https://archive.org/details/cataloguebabylo00chiegoog).
These are related sources. A match to both does not independently confirm a
tablet's description.

The [series list](https://findingaids.princeton.edu/toc?node=C0848_c000000001)
returned 1,227 components on 27 December 2026. A component link is the
library's own pointer to a finding-aid entry. It does not imply a digital image
or current physical availability. The collection history notes that some
tablets are missing. The component pages sampled for Ex 179 and Ex 930 both
redirected to an access challenge. Retrieval stopped there. No box number,
item-specific loan history or availability is inferred.

Single Ex numbers in CDLI collection 366 match 374 component headings. Of
these, 373 are unambiguous. Ex 930 remains a candidate for P362379 because
the designation disagrees with the inventory and text. Of the two unnumbered
records, P130354 has a separate proposal for Ex 182 in the [STA
review](american.md). P518038 remains unresolved. Neither receives a link
based on the absence of a number. The separate Peled, Walker/Banks and
Scheide series are excluded.

The input under `inputs/princeton.jsonl.gz` consists of retrieval receipts
and the 375 relevant Ex labels, component IDs, online flags and URLs.
It contains no finding-aid prose, media or other collections. Consult the
library's conditions of use before reproducing its materials.

From the repository root, run `python3 -m enrichment.acquire.princeton` to
rebuild from the scoped list. Add `--cache ../cache/princeton --fetch` for
a fresh public collection and series list. Omit `--fetch` to use a private
cache. Rebuild after the American inventory and STA comparisons.
