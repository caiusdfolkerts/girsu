# Inventory comparisons

Run `python3 -m enrichment.acquire.inventory_review` from the repository
root after the source imports. The module reads the local evidence streams
named in `DATASETS` and `registrations`, including the supplementary eBL
records, the CDLI archive and FactGrid. It emits
`inventory_review.jsonl.gz` without using the assembled catalogue, network
access or a separate source of inventory numbers.

Each warning depends on the named observations continuing to agree with the
reviewed readings. An output row documents a comparison. A `disputed_mark`
identifies an individual source, field and value. A `disputed_identifier`
identifies the competing scheme and key. These warnings qualify lookup and
leave the original records and their statuses available for inspection.

When a description also matches a different object, the comparison can
name its eBL key in `description_key`. The form, material, condition and
notes derived from that description then carry candidate status on the
named source and key. The crosswalk and other components keep their own
assessments. A disputed number alone is insufficient to qualify a
description.

## British Museum registrations

The comparison requires the same complete inventory number and a single
museum registration corroborated by eBL or BDTNS. A difference confined
to the lettered part of a registration is insufficient. The comparison
excludes missing serials such as `nn`, doubtful readings and ranges.
It found 33 records with competing registrations. Qualifying only one
occurrence can leave another occurrence searchable as an accepted alias.
Each repeated reading is therefore checked separately, including aliases
in FactGrid. The verifier tests the result through the public lookup API.

For example, the museum assigns 1906,0512.133 to BM 102212, P204857.
CDLI gives that accession to BM 102242, P380656. The museum, BDTNS and
eBL give the latter object 1906,0512.163. The old museum reference to
P380656 on the record for BM 102212 is a [disputed pointer](bm.md).
The inventory, accession and external identifier have separate assessments.

## Individual comparisons

- P203410 identifies a case, BM 21229,a, in CBT II p. 196, WCT60149 and
  eBL BM.21229.A. CDLI, the historical catalogue and ePSD2 cite the
  unlettered registration of the separate tablet WCT60148. Only that
  registration is qualified. BDTNS 041876 preserves the combined reading.
- P374249 has the reverse problem. The registration in the eBL record
  and search results belongs to WCT117208, BM 94153,a. Its fragment
  description agrees with the lettered object. The eBL link and BDTNS
  066856 point to WCT117196, BM 94153. That object is described as a
  tablet with five and six lines. The eBL description of numerous
  fragments remains a candidate on P374249. The record remains
  accessible under its own eBL inventory.
- Short L numbers receive an Istanbul lookup form only where the BDTNS
  record names the Istanbul museum or the reviewed NSGU reference gives
  the historical L 9009 on P133621. The latter remains distinct from
  P502343. The original source spellings, star and bis suffixes and
  Laval inventories retain their separate treatment.
- P123058 and P123085 have CULC 066 and 065 respectively. CDLI and ePSD2
  give 01.066 and 01.065. BDTNS 001420 and 001393 exchange the two accession
  numbers. Both BDTNS accession fields are flagged.
- P109949 has CDLI OIM A31740a and ISAC A31740A. BDTNS 000947, its index
  and ePSD2 give A31741, which the ISAC component records include under
  P109950. For P286094, eBL ISACM-A.31740.A cites the UUID that ISAC confirms
  for P109949. The different CDLI UUID on P286094 leads to A31740B and
  remains a candidate.
- P368705 has LB 3511 in CDLI, ePSD2 and BDTNS 174413. The eBL fragment
  LB.2779 supplies LB.3511 as its accession and reports P368705. CDLI assigns
  LB 2779 to P543413. The eBL account of the damage, contents and date
  agrees word for word with the CDLI comments on P543413. Both give
  Šulgi 15. The comparison marks the description and its corresponding
  year as uncertain on P368705. The same qualification follows an
  identical structured date repeated by eBL search on the same key.
- P316704 and P316705 have separate British Museum registrations and separate
  eBL keys. BDTNS 038937 names P316705 with the unlettered registration of
  P316704. The second record also has BDTNS 038938 and the lettered form.
  The contested key and the unlettered BDTNS marks remain visible. For
  P207832, eBL BM.28057 repeats a registration that the British Museum and
  eBL search assign to the lettered P207833. Its eBL accession is flagged.
- P375009 has BM 94745 on CDLI, the British Museum and BDTNS 067050.
  BDTNS 066562 and ePSD2 agree with the CDLI designation Nisaba 18 no. 180.
  BDTNS 066562 gives BM 93745 and registration 1901,0415.222. The
  supplementary eBL lead follows 066562 without a reciprocal P number.
  The disagreement concerns the object marks and the corresponding eBL and
  British Museum keys.
- P115793 has EAH 166 in CDLI and ePSD2. BDTNS 022517 suggests EAH 162,
  echoed in eBL. BDTNS 022518 also lists EAH 166 for P115794. The Yale
  photograph comparisons retain the uncertainty. See [Yale](yale.md).
- P135746 has VAT 2486 in CDLI, eBL and BDTNS 168243. BDTNS 000523 and
  ePSD2 give VAT 2487bis. The latter inventory remains a competing reading.

The comparisons use the existing observations described in
[BDTNS](bdtns.md), [British Museum](bm.md), [American collections](american.md),
[eBL](ebl.md) and [ORACC](oracc.md). Each source record retains its own
catalogue links. No object or P number is merged.
