# Rechecking the three masked rounds

The [first](review.tsv), [second](review2.tsv) and [third](review3.tsv)
rounds contain independent masked model re-readings of selected passages.
Reviewers saw the target in its Girsu witness and the raw ePSD2 annotations
without the index's proposed alignment or decision. The later rounds
sampled changed and difficult readings, including reopened institutions,
marked forms, alternative publication numbers and translation conflicts.
These are model judgments on shared evidence. They supply neither human
adjudication nor a population accuracy estimate.

The first round selected 128 short texts across methods, then added
all 22 cases from six longer witnesses with anomalous repetition counts.
The second drew one case from each of 128 texts under 2,800 characters
and the third from 72 further texts under 3,000, excluding previous
sources in that round. Each draw took low SHA-256 ranks within fixed
method groups and skipped texts already used in that draw. The inputs
were `girsu-names-review-N|pool|source|line|start|end|owner`, where N is
the round. The tables record the original groups and selected cases.
Replay the frozen judgments because the eligible groups changed with
the index. Across the three rounds there are 114 personal, 118 place,
94 institutional and 24 divine cases.

Run `python3 -m names.validation.reviews --db ../girsu-names.sqlite3 --lexical ../girsu-name-sources.sqlite3`
from the package root. The check locates each source, category, line and
token span with its recorded owner. A formerly unowned first-round span
can acquire an owner through a prefix analysis only with the same word
references. The report lists these changes and all disagreements. Missing
or ambiguous cases count in the total without earning agreement.

All rounds compare ordered word references. The first uses the whole word
or phrase for citation form and part of speech when available. The later
rounds use the individual words throughout. The transcription column
requires agreement on all three fields together. The first decision
comparison treats support as a match, a candidate as open and a conflict
as a conflict. The later rounds distinguish supported levels, count an
attested base supporting a name as a variant and classify a reported
form without support as qualified.

| Round | Cases | Exact transcription | Decision agreement |
|---|---:|---:|---:|
| First | 150 | 150 | 148 |
| Second | 128 | 128 | 117 |
| Third | 72 | 72 | 72 |

These counts compare the frozen answers with the current index. In the
first round P123017 has a PN reading within a textile designation, so
the index now leaves it open. P204229 has lexical support for the
description despite the absence of a place name. The second round has
four reopened institutions where reviewers gave sequences, three whole
lexical phrases judged as sequences, two supported place sequences
judged open and two place class conflicts judged open. The original
answers and notes remain available for inspection.
