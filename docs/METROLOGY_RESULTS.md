# Metrology v1 results

[Guide](METROLOGY.md) · [Conventions and scholarship](METROLOGY_REFERENCE.md)

Base release `f22104f3deb148b2a05964afe0cff5b50e683e0d`, rules `ur-iii/1`. The current default
population contains **18,409 records and 165,959 measurements**. All three modes also run on the
three archival records with two further measurements. They are excluded from the following figures.
The inventory hashes each source ID, version, default and witness in release order. Its population
SHA-256 is `8f435d0081673d0126721283f1da1436c493b51528b980d16125e1bd93a5754d`.

**Upstream manifest discrepancy.** `python3 girsu.py verify` stops at `README.md` on this base.
[The pinned commit](https://github.com/caiusdfolkerts/girsu/commit/f22104f3deb148b2a05964afe0cff5b50e683e0d)
only edited that file. Its parent `1c43732` has the README named by the manifest. Of 592 entries
591 match in full, including every dataset. The exhaustive test checks the exact pinned manifest
and README hashes, reports the mismatch, and rejects other discrepancies. For a new manifest it
uses the original verifier. The published files and reader are unchanged.

## Capacity

**61,548 / 62,500 (98.48%)** of adopted capacity amounts can be expressed in sila₃ on the
conventional scale. This denominator excludes rates, missing adoptions and unknown dimensions.
Of the 61,548, 60,773 have no derivation and 775 have a verified recipe. Exactly 18,955 have
`sila3` as their only adopted unit, including 18,866 with no individual designation.

| Individual designation | Amounts | Strict royal scale | Conventional sila₃ | Held in conventional |
| --- | ---: | ---: | ---: | ---: |
| Absent | 49,175 | 315 | 48,451 | 724 |
| Code | 6,769 | 6,393 | 6,733 | 36 |
| Native wording | 6,556 | 6,115 | 6,364 | 192 |
| Total | 62,500 | 12,823 | 61,548 | 952 |

Of the 49,175 unmarked amounts, strict mode uses scoped evidence for 315 and leaves 33,997
as single coefficients on their own local scales, including 18,863 in sila₃. The other 14,863
have no strict scalar. Even when two royal scales use the same factors, strict arithmetic
requires matching designations. Column totals count measurements, never pooled stocks.

The 952 conventional holds comprise 590 ladles, 203 competing measures, 38 qualified readings,
32 unrecognized standards, 29 unsupported unit combinations, 21 blocked recipes, 21 unresolved
relations, 10 withheld standards, six unverified codes, one unresolved scope and one gur qualifier.
The **separate** messenger-oil option adds 486 amounts, yielding 62,034 / 62,500 (99.25%).
It does not change the default index or authorize conversions of counted or undimensioned ladles.

## Other quantities

| Adopted dimension of amount | All | Conventional scalars |
| --- | ---: | ---: |
| Count | 44,773 | 44,739 |
| Mass | 8,756 | 8,704 |
| Area | 6,241 | 6,214 |
| Length | 1,229 | 1,224 |
| Relative work | 212 | 208 |
| Time | 121 | 121 |
| Volume | 65 | 65 |
| Ratio | 56 | 56 |
| Missing adoption or dimension | 22,739 | 0 |

Together with capacity, 122,879 of 146,692 amounts have scalars. This includes local units.
A count of gurdub, for example, supplies no weight. Among the 22,739 amounts in the final row,
16,416 lack an adopted result and 6,323 have an unresolved dimension. They include recurrent
id-gur₂ and gin₂ spellings. Neither the sign nor proximity to an oil or silver entry settles its use.

Across all functions strict mode returns 112,218 scalars, including unconverted coefficients.
The ordinary conventional calculation returns 134,743 scalars. In addition
to amounts these include 8,178 / 10,320 rates, 2,321 / 2,490 durations and 1,365 / 1,805
relative-work measurements. A further 4,652 measurements lack a function. The JSON inventory
breaks down holds by cause, written terms by unit, and adopted component and standard occurrences
by dimension, including both arms of rates. Component occurrences can exceed measurement counts.

With the [guide's filters](METROLOGY.md#search-the-corpus), completed incoming detail receipts
yield 1,761 barley measurements above 500 sila₃ in 1,407 sources and 187 literal `atf:siki`
measurements above three mina in 87 sources. The smallest hits are P317923 measure4 (504 sila₃)
and P317097 measure10 (195 gin₂). Including uncertain posting links adds six barley hits in
five additional sources and leaves the wool result unchanged. The literal bronze designation
`atf:gur%20zabar-ta` finds 12 measurements. A hit can require review before aggregation.

## Replaying audit §08b

[The replay](../tests/replay_08b.py) reads the release shards directly. It computes the
signed difference of adopted component vectors, first requiring identical dimension and
designation fields. The trial carries only the audit's ordinary gur through sila₃, gu₂ through
gin₂, and plain counts. It independently locates the **848** preserved discrepancies.
All 2,495 complete classifications, dimensions and conditional residuals agree with the audit CSV.
The 521 conditional identities (403 capacity and 118 mass) occur in 361 sources.
The SHA-256 of their sorted source, tab, pointer, newline records is
`591dc0e2f9e79bb91860e52d8ac10c977f1e67998b2b0955bd54b110407d3732`.

| Independent trial | Complete | Conventional equal | Different | Held |
| --- | ---: | ---: | ---: | ---: |
| Equal native vector | 1,347 | 1,303 | 0 | 44 |
| Equal on trial conversion | 521 | 517 | 0 | 4 |
| Different on trial conversion | 224 | 0 | 210 | 14 |
| Unequal outside trial units | 101 | 63 | 35 | 3 |
| Different labels | 42 | 30 | 5 | 7 |
| Quantity unavailable | 258 | 0 | 0 | 258 |
| Mixed dimensions | 2 | 0 | 0 | 2 |
| Total | 2,495 | 1,913 | 250 | 332 |

Of the 848 preserved discrepancies, 521 and 224 are the two trial conversion rows, 101 are
outside trial units, and two lack a usable quantity. The four withheld identities have
specific causes. P102401 has an ambiguous restoration. P203449 has an unresolved rate basis.
P203706 and P374782 have ambiguous memberships. The reconciliation CSV preserves each trial
and production result.

In 60 complete memberships the target itself is calculated by a `sum_members` recipe.
Of these, 55 pass a consistency check and five are held. These 55 are included in the 1,913
equalities and supply no independent written confirmation. A further 576 partial memberships,
1,323 unresolved memberships and 28 with no state stay open.

Of 1,172 recorded recipes, 1,097 verify. The remaining 75 comprise 63 unavailable
operands, one unavailable target, eight qualified memberships, two qualified rules and one
partial membership. A reconstructed operand cannot independently verify its premise.

## Checks worth inspecting

* P100856 has a residual of one barig less five ban₂ and ten sila₃. It carries to zero.
  P116098 retains a residual of −300 sila₃. P100904 retains 59, −60 and zero in separate checks.
* NYPL 346 (P122884) gives 53,290 sila₃ on the tablet and 53,295 on its envelope.
  Checking each against its own members gives −5 and zero respectively. Qualification q6
  precludes pooling the recaps or choosing either one as the value of the pair.
* In MVN 02, 069 (P113368 q21, q26, q29) both witnesses total 24 gur. The tablet includes
  five gur for the Dada group and balances. The envelope includes six and is short by
  300 sila₃. In P133118 q39, q40 and q50 preserve two lists of six wool masses. Each sums
  to 77,910 gin₂. Checking the lists separately requires no vocabulary changes. The two
  witnesses of each account cannot be added as independent deliveries.
* In BM 19027 (P108470), measures 9 and 10 give 535,595 − 2,936,555/6 = 277,015/6 sila₃.
  The two written balances (11 and 21) have no adopted value. The eight millers' entries
  sum to 492,949/12 sila₃ against 41,079 at reverse iv 10, a shortfall of **five gin₂**.
  This reproduces [Ouyang, JNES 75 (2016), pp. 25–28, tables 1, 2 and 4](https://doi.org/10.1086/684975)
  directly from the stated amounts. At reverse iii 5, Girsu measure76 follows its witness
  with 293 gur where table 2 prints 296. This difference between editions is kept separate
  from extraction questions.
* [HSS 04, 024 (P110297)](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=004194)
  gives 112,901/6 − 46,565/3 = 19,771/6 sila₃. The balance includes ten capacity gin₂.
  Matching the two royal representations conditionally leaves the second total's membership open.
* P102542 measures irrigation work at 15 gin₂ per ninda in one segment. P102516's two
  work recaps retain differences of −5,887/20 and ⅓ sar. Its two standalone ten-gin₂
  adjustments have no adopted denominator. P107220 measure10 preserves the qualified
  six še reading. No missing calculation link is supplied.
* P112255 sums 736 gu-nigin₂ against 934 in the recap, leaving +198. P204092 gives
  82 gurdub including the restored first bundle entry. In P131513 the supported reconstruction
  gives 13/3 − 4 = ⅓ a₂ and leaves the lost numeral unread.
* P202241 gives 6,790 × 11 = 74,690 sila₃. P203111 gives 55/2 workforce equivalents × 60 =
  1,650 sila₃. Neither case creates additional recipients, deliveries or time periods.
* The standard review lists 465 contextual and six unverified codes across 37 sources.
  These are review candidates. The separate cleanup list flags a possible omitted expression
  in P108786, the attachment of a positive term after la₂ in P110112 and the scope of the
  two adjustments in P102516. No correction has been applied to any canonical record.
