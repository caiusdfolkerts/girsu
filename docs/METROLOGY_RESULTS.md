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
| Absent | 49,175 | 329 | 48,454 | 721 |
| Code | 6,769 | 6,394 | 6,734 | 35 |
| Native wording | 6,556 | 6,301 | 6,360 | 196 |
| Total | 62,500 | 13,024 | 61,548 | 952 |

Of the 49,175 unmarked amounts, strict mode uses scoped evidence for 329 and leaves 33,997
as single coefficients on their own local scales, including 18,863 in sila₃. The other 14,849
have no strict scalar. Even when two royal scales use the same factors, strict arithmetic
requires matching designations. Column totals count measurements, never pooled stocks.

The 952 conventional holds comprise 590 ladles, 205 competing measures, 38 qualified readings,
34 unrecognized standards, 29 unsupported unit combinations, 21 blocked recipes, 18 unresolved
relations, 10 withheld standards, six unverified codes and one unresolved gur qualifier.
The **separate** messenger-oil option adds 486 amounts, yielding 62,034 / 62,500 (99.25%).
It does not change the default index or authorize conversions of counted or undimensioned ladles.

## Other quantities

| Adopted dimension of amount | All | Conventional scalars |
| --- | ---: | ---: |
| Count | 44,773 | 44,566 |
| Mass | 8,756 | 8,709 |
| Area | 6,241 | 6,207 |
| Length | 1,229 | 1,214 |
| Relative work | 212 | 206 |
| Time | 121 | 121 |
| Volume | 65 | 65 |
| Ratio | 56 | 56 |
| Missing adoption or dimension | 22,739 | 0 |

Together with capacity, 122,692 of 146,692 amounts have scalars. This includes local units.
A count of gurdub, for example, supplies no weight. Among the 22,739 amounts in the final row,
16,416 lack an adopted result and 6,323 have an unresolved dimension. They include recurrent
id-gur₂ and gin₂ spellings. Neither the sign nor proximity to an oil or silver entry settles its use.

Across all functions strict mode returns 111,736 scalars, including unconverted coefficients.
The ordinary conventional calculation returns 134,058 scalars. In addition
to amounts these include 7,998 / 10,320 rates, 2,321 / 2,490 durations and 1,047 / 1,805
relative-work measurements. A further 4,652 measurements lack a function. The JSON inventory
breaks down holds by cause, written terms by unit, and adopted component and standard occurrences
by dimension, including both arms of rates. Component occurrences can exceed measurement counts.

With the [guide's filters](METROLOGY.md#search-the-corpus), completed incoming detail receipts
yield 1,768 barley measurements above 500 sila₃ in 1,413 sources and 187 literal `atf:siki`
measurements above three mina in 87 sources. The smallest hits are P317923 measure4 (504 sila₃)
and P317097 measure10 (195 gin₂). The literal bronze designation `atf:gur%20zabar-ta` finds
12 measurements. A hit can require review before aggregation.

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
| Equal native vector | 1,347 | 1,298 | 0 | 49 |
| Equal on trial conversion | 521 | 514 | 0 | 7 |
| Different on trial conversion | 224 | 0 | 209 | 15 |
| Unequal outside trial units | 101 | 62 | 34 | 5 |
| Different labels | 42 | 30 | 5 | 7 |
| Quantity unavailable | 258 | 0 | 0 | 258 |
| Mixed dimensions | 2 | 0 | 0 | 2 |
| Total | 2,495 | 1,904 | 248 | 343 |

Of the 848 preserved discrepancies, 521 and 224 are the two trial conversion rows, 101 are
outside trial units, and two lack a usable quantity. The seven withheld identities have
specific causes. P102401 has an ambiguous restoration. P203449 has an unresolved rate basis.
P203706 and P374782 have ambiguous memberships. P113368 has copies reading five and six gur.
Two P133118 recaps involve different literal wool readings across copies. Their equivalence
requires a vocabulary decision. The reconciliation CSV preserves each trial and production result.

An additional 576 partial memberships, 1,323 unresolved memberships and 28 with no state
stay open. Of 1,172 recorded recipes, 1,089 verify. The remaining 83 comprise 71 unavailable
operands, one unavailable target, eight qualified memberships, two qualified rules and one
partial membership. A reconstructed operand cannot independently verify its premise.

## Checks worth inspecting

* P100856 has a residual of one barig less five ban₂ and ten sila₃. It carries to zero.
  P116098 retains a residual of −300 sila₃. P100904 retains 59, −60 and zero in separate checks.
* [HSS 04, 024 (P110297)](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=004194)
  gives 112,901/6 − 46,565/3 = 19,771/6 sila₃. The balance includes ten capacity gin₂.
  Matching the two royal representations conditionally leaves the second total's membership open.
* P102542 measures irrigation work at 15 gin₂ per ninda in one segment. P102516's two
  work recaps retain differences of −5,887/20 and ⅓ sar. P107220 measure10 preserves the
  qualified six še reading. No missing calculation link is supplied.
* P202241 gives 6,790 × 11 = 74,690 sila₃. P203111 gives 55/2 workforce equivalents × 60 =
  1,650 sila₃. Neither case creates additional recipients, deliveries or time periods.
* The standard review lists 465 contextual and six unverified codes across 37 sources.
  These are review candidates. The separate cleanup list flags a possible omitted expression
  in P108786 and the attachment of a positive term after la₂ in P110112. No correction
  has been applied to any canonical record.
