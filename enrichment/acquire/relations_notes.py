"""Reviewed documentary pointers in CDLI catalogue comments.

The first string in each entry must occur in the named record. The collector
uses the current observation, including its link ID and JSON pointer. For a
resolved target the second string (if supplied) must match its actual
inventory, designation, or publication reference. These are source statements,
not a reason to redirect a P number or identify its contents with another.
"""

# Explicit P-number pointers. Order follows the source text.
P_NOTES = {
    # Two distinct candidates in one note. See the accompanying inventory rule.
    'P102401': ('consolidated account', 'passage_in_account', 'candidate'),
    'P110193': ('restoration based on', 'restoration_based_on', 'asserted'),
    'P110786': ('near duplicates', 'near_duplicate', 'asserted'),
    'P113340': ('parallel of', 'parallel', 'asserted'),
    'P114386': ('duplicate text entered', 'duplicate_text_in_edition', 'asserted'),
    'P119659': ('contents almost identical', 'near_duplicate', 'asserted'),
    'P123186': ('tablet&envelope', 'includes_passage_from', 'asserted'),
    'P127218': ('same text as', 'same_text_as', 'asserted'),
    'P128382': ('possibly same tablet', 'possible_same_tablet', 'candidate'),
    'P132391': ('near duplicate', 'near_duplicate', 'asserted'),
    'P132635': ('with small differences', 'variant_duplicate', 'asserted'),
    'P135253': ('c.f. PTS 1140', 'comparison', 'asserted'),
    'P145425': ('parallel of', 'parallel', 'asserted'),
    'P200490': ('probably =', 'possible_same_tablet', 'candidate'),
    'P202053': ('appears to be a copy', 'copy_of', 'candidate'),
    'P202528': ('contents almost identical', 'near_duplicate', 'asserted'),
    'P208254': ('cf. kiszib3', 'provenience_comparison', 'asserted'),
    'P210053': ('with small differences', 'variant_duplicate', 'asserted'),
    'P234841': ('BM 15257', 'provenience_comparison', 'asserted'),
    'P315520': ('P315519P315519', 'unexplained_reference', 'unresolved'),
    'P320470': ('near duplicate', 'near_duplicate', 'asserted'),
    'P388808': ('cf. P315711', 'seal_comparison', 'asserted'),
    'P413845': ('Perhaps within', 'possible_cast_group', 'candidate'),
    'P417348': ('entered to', 'passage_in_account', 'asserted'),
    'P432178': ('P432101', 'misplaced_reference', 'unresolved'),
    'P463991': ('P315509 lead', 'lead_reference', 'asserted'),
    'P463992': ('P315519P315519', 'unexplained_reference', 'unresolved'),
    'P475717': ('cf. P374318', 'provenience_comparison', 'asserted'),
    'P492207': ('matching known physical seal', 'physical_seal_match', 'asserted'),
    'P497995': ('appears to be a copy', 'copy_of', 'candidate'),
    'P524996': ('P204667 lead', 'lead_reference', 'asserted'),
}

# Non-P pointers, mostly to inventories and numbered editions. A blank
# target witness denotes a literal, non-P reference. Status concerns the
# association with that target, not scholarly consensus.
# pid, excerpt anchor, kind, target, required target witness, status
LINKS = (
    ('P102401', 'BM 13650+', 'passage_in_account', 'P108388', 'BM 013650 + JRL 0881', 'candidate'),
    ('P102403', 'copy of sections of BM 95898', 'copy_of_sections', 'P142875', 'BM 095898', 'asserted'),
    ('P102604', 'cp. BM 17742', 'comparison', 'P102171', 'BM 017742', 'asserted'),
    ('P102676', 'duplicate of Truro 1', 'duplicate', 'P100286', 'AfO 24, pl. 17 Truro 01', 'asserted'),
    ('P108485', 'BM 017752 obv.', 'corresponding_passage', 'P135695', 'TUT 122', 'asserted'),
    ('P108496', 'cp. RTC 407', 'comparison', 'P128560', 'RTC 407', 'asserted'),
    ('P109457', 'comparing to BM 109098', 'date_comparison', 'P102623', 'BM 109098', 'asserted'),
    ('P110316', 'see also the entry for 1899.2.77', 'inventory_correction', 'P405865', 'SM 1899.02.077', 'asserted'),
    ('P111280', 'cp. MVN 03, 217', 'comparison', 'MVN 03, 217', '', 'unresolved'),
    ('P111325', 'Sollberger AOAT 25, 1976, 439-440 no. 4', 'parallel', 'AOAT 25, 439-440 no. 4', '', 'unresolved'),
    ('P111325', 'Fs Greenfield, 1995, 612-613, no. 2', 'parallel', 'P101746', 'Fs Greenfield | 612-613, no. 2', 'asserted'),
    ('P111742', '//ITT 5, 06864', 'parallel', 'P111572', 'ITT 5, 06864', 'asserted'),
    ('P114748', 'as MVN 7, 305', 'cited_as', 'P115177', 'MVN 07, 305', 'candidate'),
    ('P114992', 'AGGT 239', 'discrepant_inventory', 'P114994', 'Ist L 07667', 'asserted'),
    ('P115794', 'should be EAH 163 (not 166)', 'inventory_correction', 'P115793', 'EAH 00166', 'asserted'),
    ('P116057', 'hsm 6203 = 1909.5.39', 'person_comparison', 'P116048', 'SM 1909.05.039', 'asserted'),
    ('P116082', '6328 but it is actually 6378', 'inventory_correction', 'P116099', '06378', 'asserted'),
    ('P116099', '6328 but it is actually 6378', 'inventory_correction', 'P116082', '06328 (SM catalogue: 1233)', 'asserted'),
    ('P116366', 'BM 12325 is MVN 12, 118', 'discrepant_reference', 'P116380', 'MVN 12, 118', 'candidate'),
    ('P116564', 'mistake for BM 93074', 'inventory_correction', 'BM 93074', '', 'unresolved'),
    ('P116568', 'cp. MVN 12, 425', 'comparison', 'P116687', 'MVN 12, 425', 'asserted'),
    ('P116687', 'cp MVN 06, 329', 'comparison', 'P114765', 'MVN 06, 329', 'asserted'),
    ('P116687', 'MVN 12, 306', 'comparison', 'P116568', 'MVN 12, 306', 'asserted'),
    ('P119679', 's. BM 19978', 'comparison', 'P142879', 'BM 019978', 'asserted'),
    ('P121375', 'NATN 682 is a duplicate copy of NATN 677', 'duplicate_in_edition', 'NATN 682', '', 'asserted'),
    ('P127824', 'relationship to HLC 1, 28', 'comparison', 'P109906', 'HLC 028 (pl. 066)', 'asserted'),
    ('P127907', 'under BM 16029', 'catalogue_attribution', 'P317335', 'BM 016029', 'asserted'),
    ('P127908', 'under BM 16127', 'catalogue_attribution', 'P317452', 'BM 016127', 'asserted'),
    ('P128543', 'AO 27553', 'discrepant_inventory', 'P112796', 'AO 27553', 'candidate'),
    ('P130360', '// MVN 02, 176', 'parallel', 'P113475', 'MVN 02, 176', 'asserted'),
    ('P131265', 'listed as SAT 1, 157', 'cited_as', 'P131266', 'SAT 1, 157', 'candidate'),
    ('P134009', '// Watson CBM 2, 049', 'parallel', 'Watson CBM 2, 049', '', 'unresolved'),
    ('P135583', 'comparing to BM 109098', 'date_comparison', 'P102623', 'BM 109098', 'asserted'),
    ('P135684', '// HLC 032', 'parallel', 'P109910', 'HLC 032 (pl. 067)', 'asserted'),
    ('P135695', 'BM 017752 obv.', 'corresponding_passage', 'P108485', 'BM 017752', 'asserted'),
    ('P142875', 'last sections nearly exact copy', 'near_duplicate_sections', 'P102403', 'BM 023694', 'asserted'),
    ('P143076', 'incorrect Erm no. 04123', 'discrepant_inventory', 'P211408', 'Erm 04123', 'asserted'),
    ('P202886', 'as CM 26, 120', 'cited_as', 'P205058', 'CM 26, 120', 'candidate'),
    ('P204816', 'as CM 26, 132', 'cited_as', 'P205683', 'CM 26, 132', 'candidate'),
    ('P204843', 'as CM 26, 131', 'cited_as', 'P207596', 'CM 26, 131', 'candidate'),
    ('P205058', 'as CM 26, 122', 'cited_as', 'P207448', 'CM 26, 122', 'candidate'),
    ('P234841', 'BM 21169', 'provenience_comparison', 'P131159', 'BM 021169', 'asserted'),
    ('P235082', 'HSS 4, 069, 08 & 11', 'conditional_person_match', 'P110342', 'HSS 04, 069', 'candidate'),
    ('P248966', 'AAICAB 1/3, pl. 181, Bod A 11', 'cast_edition_reference', 'AAICAB 1/3, pl. 181, Bod A 11', '', 'asserted'),
    ('P317335', 'under BM 016021', 'catalogue_attribution', 'P127907', 'BM 016021', 'asserted'),
    ('P317452', 'under BM 016267', 'catalogue_attribution', 'P127908', 'BM 016267', 'asserted'),
    ('P374120', 'includes BM 093387 (error?)', 'disputed_cast_reference', 'P374336', 'BM 093387', 'candidate'),
    ('P374322', 'BM 088972 (cast)', 'cast_comparison', 'P413845', 'BM 088972', 'asserted'),
    ('P388391', 'entered there as duplicate text', 'duplicate_text_in_edition', 'P114386', 'MVN 05, 166', 'asserted'),
    ('P405865', 'another tablet (1455)', 'inventory_correction', 'P110316', 'SM 1899.02.078', 'asserted'),
    ('P406186', 'originally 1899.2.484', 'former_inventory_collision', 'P406151', 'SM 1899.02.484', 'asserted'),
    ('P406424', 'cf. tablets 637', 'comparison', 'SM 637…', '', 'unresolved'),
    ('P406430', 'cf tablets 6374', 'comparison', 'P116096', '06374', 'asserted'),
    ('P406430', '6374 and 6455', 'comparison', 'P406424', '06455 (SM catalogue: 1360)', 'asserted'),
    ('P408162', 'second tablet labelled 1570', 'former_inventory_collision', 'TCS 5, 310', '', 'unresolved'),
    ('P458555', 'AO 04224 & AO 04226', 'seal_scene_comparison', 'P480689', 'AO 04224', 'asserted'),
    ('P458555', 'AO 04224 & AO 04226', 'seal_scene_comparison', 'P480690', 'AO 04226', 'asserted'),
    ('P458858', 'instead of Ist L 7505', 'corrected_inventory', 'P114871', 'Ist L 07505', 'asserted'),
    ('P458858', 'mistakenly refers to Ist L 7503', 'discrepant_inventory', 'P114869', 'Ist L 07503', 'asserted'),
    ('P463986', 'edition gives BM 19048', 'discrepant_inventory', 'P145428', 'BM 019048', 'asserted'),
    ('P480665', 'Same inscription as on cone', 'same_inscription', 'UT 1599-4', '', 'unresolved'),
    ('P480689', 'different scene to seal impression on Ist L 7478', 'different_seal_scene', 'P214728', 'Ist L 07478', 'asserted'),
    ('P480690', 'different scene to seal impression on Ist L 7478', 'different_seal_scene', 'P214728', 'Ist L 07478', 'asserted'),
    ('P499938', 'L. 3912 does not correspond', 'inventory_mismatch', 'P133108', 'Ist L 03912', 'asserted'),
    ('P500139', 'possibly AO 04623', 'possible_inventory', 'AO 04623', '', 'candidate'),
    ('P543407', '= LB 0112 ?', 'possible_inventory', 'LB 0112', '', 'candidate'),
    ('P543834', 'The envelope of this tablet is LB 0270', 'envelope_listed_in', 'P134298', 'LB 0270 & 0414', 'asserted'),
)

# Comments by the Semitic Museum. The same collection and the complete
# 1909.05 prefix must be present in the source row. Shorthand is confined
# to one catalogue sentence. 214 is not a unique current inventory in this
# slice and must not be resolved by interpolation from the preceding tablet.
SM_COMPARISONS = {
    'P116097': ('cf. tablets 1909.5.214, 219 & 232', (214, 219, 232)),
    'P116102': ('cf 1909.5.212, 214 and 232', (212, 214, 232)),
    'P116109': ('cf. texts 1909.5.212, 214, 219', (212, 214, 219)),
    'P116118': ('cf other worker texts 1909.5 # 212, 214, 219, 232, 270, 271 and 331',
                (212, 214, 219, 232, 270, 271, 331)),
    'P116121': ('cf. 1909.5. 212, 214, 219, 270, 271, 305, 331', (212, 214, 219, 270, 271, 305, 331)),
    'P406306': ('cf. tablets 1909.5.100 & 1909.5.113', (100, 113)),
    'P406308': ('cf. tablets 1909.5.96 & 1909.5.113', (96, 113)),
    'P406317': ('cf. tablet 1909.5.108', (108,)),
    'P406321': ('cf. tablets 1909.5.96 & 1909.5.100', (96, 100)),
}

# Explicit passage alignments. Keep the two spans in the same ambiguous
# note together. These locators describe the named tablets as cited by CDLI.
ACCOUNT = [
    dict(source='rev. i 1-3', target='obv. ii 9-16'),
    dict(source='rev. ii 4-8', target='obv. ii 29-36'),
]
SPANS = {
    'P102401': ACCOUNT,
    'P108485': [dict(source='obv. i 12 - rev. i 2', target='rev. i 3ff.')],
    'P135695': [dict(source='rev. i 3ff.', target='obv. i 12 - rev. i 2')],
    'P123186': [dict(source='obv. iii 20 - rev. i 2')],
    'P417348': [dict(target='obv. iii 20 - rev. i 2')],
}

# Exact shared object references. Page-only citations, composite seals
# published with tablets and plates showing several objects are excluded.
# An anchor must agree with the publication ID and both exact references.
SHARED_EDITION = (
    (27408, '6', 'P104869', 'P120132'),
    (27408, '7', 'P104870', 'P120133'),
    (16269, '182', 'P108934', 'P108941'),
    (21545, '144', 'P113386', 'P114364'),
    (21545, '166', 'P114386', 'P388391'),
    (220475, '1123', 'P114443', 'P507373'),
    (1653127, 'p. 204, no. 17', 'P131169', 'P145468'),
    (52976, '130-131', 'P200647', 'P500139'),
    (34642, '126', 'P218201', 'P330687'),
    (34642, '173', 'P218248', 'P330688'),
    (34642, '176', 'P218251', 'P330689'),
    (34642, '182', 'P218257', 'P330686'),
)
