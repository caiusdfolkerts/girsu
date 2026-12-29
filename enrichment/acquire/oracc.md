# ORACC, ePSD2 and ETCSRI

Run from the repository root with Python 3.11+ and the CDLI JSONL gzip for the Girsu IDs.
The optional `orjson` package reduces parsing time and memory. Remove `--ur3` if
the archive is absent locally. With `--download`, curl fetches missing files to the
cache. Keep the cache outside the repository. Without that switch the run is offline.

```sh
python3 enrichment/acquire/oracc.py --cdli ../cdli.jsonl.gz \
  --cache ../cache/oracc --ur3 /path/to/epsd2-admin-ur3.zip \
  --download --output enrichment/evidence/oracc.jsonl.gz
```

[ORACC project ZIPs](https://oracc.museum.upenn.edu/json/) were checked on
2026-12-26. The script pins SHA-256 digests of the full archives or, for
the literary project, two decompressed members. It reads ZIPs in place.
The Ur III archive is 561,755,376 bytes. Its published size matched the
local archive, and the server reported 2024-03-13 as its last modification.
The catalogue and text timestamps inside are from 2022-12-07. The dates below
are the internal UTC catalogue stamps. Project names correspond to paths
inside the archives.

| Project | Date | Evidence |
| --- | --- | --- |
| epsd2/catalogue | 2023-01-19 | `catalogue.json` members keyed by CDLI P number |
| epsd2/admin/ur3 | 2022-12-07 | Administrative catalogue and CDL |
| epsd2/admin/lagash2 | 2022-12-07 | Administrative catalogue and CDL |
| epsd2/admin/oakk | 2022-12-07 | Administrative catalogue and CDL |
| epsd2/royal | 2022-12-07 | Composite witnesses and CDL |
| epsd2/literary | 2022-12-07 | Catalogue and Q000333 CDL only |
| etcsri | 2026-10-15 | Composite IDs, exemplar IDs, CDL and listed translation languages |

## Reading the evidence

Each row records explicit project links for a P number. The ePSD2 index
includes 30,014 of 30,256 CDLI IDs. Two further records occur only in
the Ur III edition archive and 23 more only as ETCSRI composite numbers.
The dataset thus covers 30,039 IDs, leaving 217 without a link in these
sources. The project path and ID form the ORACC identifier. An ePSD2
catalogue page can list a record without showing an edition. The catalogue
`status` and `project` fields are retained as source metadata. A resource
requires a matching `corpusjson/<ID>.json` with at least one word form.
A CDL word is a node of type `l` with a nonempty `f.form`. A citation form
is a nonempty `f.cf` on such a node. Line counts use `line-start` nodes.
An annotated edition has at least one citation form. These counts do not
measure completeness, readability or fidelity to a new collation.

The three administrative projects supply 18,500 P-level files, including
18,301 annotated editions, eight other transliterations and 191 files
without words. The 56 Ur III editions with citation forms and no CDLI ATF
are linked directly to their ORACC viewers. Empty files generate an issue.
A separate ORACC `cdli` package had 3,626 file names in the corpus, of which
all but 11 already occurred in the Ur III archive. Its catalogue was empty
and those 11 were tiny seal files. A checked example, P511435, contained
only structural and non-text nodes. The package is excluded.

Composite editions have a separate Q number. ePSD2 lists their witnesses
in `sources`. ETCSRI gives the CDLI composite P number in
`cdli_composite_id` and lists other P numbers in `cdli_id_numbers`.
The record link preserves this distinction. A resource with
`scope="composite"` and `target=Q…` belongs to that composite only,
including when a tablet bears a seal impression. ETCSRI `trans` lists
the translation languages `en` and `hun`. Those links point to the
composite viewer. The export does not supply individual translation
texts. A viewer can display one language by default. An exemplar may
carry several seals. P472746 is the CDLI composite for two different
Q numbers in ETCSRI. Both are flagged as candidates. Across these
projects, 356 distinct P records have at least one asserted composite
edition in the source extraction and 355 retain one after review.
Of those, 343 have links to a composite translation. The
counts overlap the P-level editions. In all, 18,448 P records have
one or more resources, including candidates.

An explicit ETCSRI exemplar assignment is checked against identified
CDLI seal events on the carrier. If none of its identified seals agrees
with the ETCSRI composite and seal number, the exemplar link and its
Q-specific resources become candidates. Absence from the list has no
effect. The check leaves each other carrier and the composite's own
resources unchanged.

[Q004342](https://oracc.museum.upenn.edu/etcsri/Q004342) lists P318768
under P478011, S005078, whereas [CDLI event 319275](https://cdli.earth/artifacts/318768)
gives P458878, S006168. Distinguish the ETCSRI editions from the
registered readings. Q004342 gives ensi₂ for Ur-Lamma and
[Q004340](https://oracc.museum.upenn.edu/etcsri/Q004340), linked to
P458878, gives di-kud. The [registered readings and Firth's note](glyptic.md)
provide further evidence for review. The ETCSRI catalogue assertion
creates no additional impression.

The [reviewed comparisons](reviewed.py) check each named carrier's
registered text, reciprocal CDLI event and seal legend against the
pinned project listings. Two ePSD2 royal listings and their corresponding
edition links are candidates. The [Q001799](https://oracc.museum.upenn.edu/epsd2/royal/Q001799)
vessel inscription differs from the seal of Ur-Baba on P110824
([ETCSRI Q001800](https://oracc.museum.upenn.edu/etcsri/Q001800)).
[Q004291](https://oracc.museum.upenn.edu/epsd2/royal/Q004291) names
En-igi-ni-ib-zu. P114843 (MVN 6, 450) has Lu-dingira, son of Ur-li.
The same Q listing for P141866 (MVN 6, 451) agrees with its seal.
These decisions leave the administrative editions and CDLI events intact.

P207514 preserves competing readings of Ur-Lamma’s title. Both
[ePSD2 Q004341](https://oracc.museum.upenn.edu/epsd2/royal/Q004341)
and ETCSRI Q004342 remain attributed listings. A difference between lists
can also reflect several impressions. P128584 has separate registered seal
sections corresponding to Q004970 and Q004972.

## Short seal editions

The [edition audit](edition_audit.py) retains its general word and line
comparison. It records an additional `seal_screen` on ePSD2 Ur III seal
composites whose two versions each contain at least two words and have
words unique to each version. The shared vocabulary must be confined
to dumu, dub-sar and arad₂-zu. This keeps such variants as P457441
(ur-zigum-ma and ur-zikum-ma) outside the screen. The text comparison
alone never changes the status of an edition.

The [review](reviewed.py) checks for agreement of the registered,
archived and current CDLI numbered text digests, matching S numbers and
a confirmed reciprocal impression event. A whole registered carrier
section must match the registered composite in order, including line
divisions. The warning `oracc_low_overlap` with
`reason=divergent_seal_legend` applies only to the edition in question.
In this snapshot 33 carrier observations support 32 such warnings.
The original CDLI attribution and both readings remain available.

For example, [P458149](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P458149)
reads Lu-ulu, son of Bi-du-ga. The registered text names Alla, son
of Kuda. The latter agrees with the registered impression and the
[ePSD2 carrier](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P202272),
CDLI event 110735. The separate disputed impression on P320170 supplies
no corroboration. On P456826 the shared words dub-sar and dumu account
for an entire line and part of another, but the owner and father differ.

There is a separate ETCSRI discrepancy for P458399. The registered
Lu-Ninšubur legend agrees with the carrier P204236, event 114604.
[Q004423](https://oracc.museum.upenn.edu/etcsri/Q004423) lists
[YBC 03915](https://oracc.museum.upenn.edu/epsd2/admin/ur3/P145132)
from Umma. That exemplar's ePSD2 seal section repeats the eight lines
of the royal ePSD2 composite on P458399. The Q association and its
edition and translations remain candidates on P458399. This check is
specific to the two catalogues' identifiers and text digests.

Run the following offline from the repository root after refreshing
the ORACC, CDLI, historical and registered evidence. The first step
uses the three pinned ePSD2 administrative archives. Routine catalogue
builds read the stored observations.

```sh
python3 -m enrichment.acquire.edition_audit --repository . --cache ../cache/oracc
python3 -m enrichment.acquire.seal_sections --repository .
python3 -m enrichment.acquire.glyptic_flags
python3 -m enrichment.acquire.reviewed
python3 -m unittest enrichment.tests.test_seal_editions
```

ETCSRI Q005026 has `seal_id=Sx` and lists 1,002 Girsu records across many
unrelated seals. This grouping is recorded only as a dummy-seal issue.
The catalogue fields for the group also reach 32,767 characters. No positive
relation or translation is assigned from this group.

The ePSD2 index supplies 28,039 BDTNS assertions, including 1,660 for
which CDLI had no BDTNS entry. The two additional Ur III records have
historical `external_id` values. Identifiers remain strings. For comparison
only, CDLI digit strings are stripped of surrounding whitespace and padded to
six digits. Differences generate a candidate and an issue. This yields
364 BDTNS discrepancies and 17 inventory review flags. Museum numbers
are retained as supplied. A review issue marks disjoint numeric components
under a shared initial alphabetic prefix. This is a conservative screening
rule, not an inventory identity test. Supplementary readings, aliases and
other label differences remain available in the raw object field.

## Credits and rights

[The ePSD2 credits](https://oracc.museum.upenn.edu/epsd2/Credits/index.html)
credit CDLI for the original administrative corpora and ePSD staff for
lemmatization. The literary corpus draws on ETCSL. The
[ETCSRI team](https://oracc.museum.upenn.edu/etcsri/staff/) is led by
Gábor Zólyomi, with Vera Benczik as English language editor and
Steve Tinney as ORACC liaison. These are project-level credits.
The JSON catalogue and CDL headers specify
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
The linked sites carry separate notices, including CC BY-SA for ePSD2 and
CC BY-SA 3.0 for ETCSRI. The evidence contains links, facts and counts.
No wording of translations, editions, or images is reproduced.
