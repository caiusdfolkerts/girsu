# Field and occurrence queries

`query_examples.py` provides six streaming retrieval patterns over the same single default used by `girsu.py`. They retrieve existing fields and kinds; they do not introduce a research classification, semantic taxonomy, or identity layer. The examples use Python's standard library.

## Starting with a source

Run these commands from the release root to inspect a single source:

```sh
python query_examples.py genre null --root . --source P100144
python query_examples.py date mu --root . --source P100144
python query_examples.py institution szabra --root . --source P100144
python query_examples.py commodity barley --root . --source P100144
python query_examples.py relation metrological_standard --root . --source P100144
python query_examples.py person 'ur-{d}nin-a-zu' --root . --source P100144
```

Repeat `--source` to inspect several exact IDs, or omit it for a streaming corpus scan. Repeated IDs are visited once. In Python, `source_ids=[]` selects no sources and `source_ids=None` scans the population. `--limit 10` returns a prefix, not a corpus count. Queries use current sources by default. Adding `--archival` explicitly includes selected archival sources and retains their `current:false` status.

## What a match represents

A genre query such as `genre receipt` matches the exact default controlled genre and returns one row per document. `genre null` matches an actual null rather than the string “null”, returning documents whose default genre is null.

The `date mu` recipe matches text in a calendar year formula or month name. Each row represents one matching calendar expression. Its `date_applicability` lists direct entry links. The context also includes relative dates and intervals that depend on the expression through one or more explicit bases or endpoints. Read `dependent_date_links` against `dependent_dates` by local ID. An interval with two matched endpoints can occur in two rows.

For example, compare the same month and elapsed wording in two sources.

```sh
python query_examples.py date amar-a-a-si --root . --source P100160 --source P380037
```

P100160 records day 20. P380037 links its posting to an offset of 20 days from the start of the named month. Preserve the two readings of `ba-zal`. Neither supplies an automatic day increment. In P380028, day one is the base of an offset, so counting it as a separate posting would double count. A month search cannot find an offset whose base is unresolved, as in P123118. For a census of day expressions, inspect all default `document.dates` for `calendar.day` and `relative.offset` with unit `day`, including those without a named month. Follow actual entry links and check the wording. A duration has a separate measurement authority.

The institution and person recipes match literal substrings in a mention's literal or search form. Each row represents a mention occurrence, not a uniquely identified historical institution or person. Matching both forms of the same mention still produces one row. A literal can match even when its interpreted search form is null; the output retains that null and its explanation. Personal occurrences must not be read as a count of people.

The `commodity barley` recipe matches a literal substring of an item type ID. Use `commodity atf:sze` to match the exact native-term ID. Native-term IDs are case-sensitive and retain their encoded spelling, including `%20` for a space. Each row represents one item, accompanied by directly linked measurements from the same entry. A measurement attached to a group or a different entry needs a separate lookup.

The `relation metrological_standard` recipe matches the exact `native_label` on an unclassified relation. Each row represents one source-local relation. Its context distinguishes endpoint pointers, scope references and any unresolved local references. The query uses the preserved label, including explanatory English labels where present, without reclassifying the relation.

Substring matching is case-insensitive. It does not normalize spelling or transliteration, equate synonyms, or merge identities.

## Reading the evidence in a result

Each result carries the source ID, current status, research population, layer, pointer, local ID where available and one default `value`. It also includes separate `has_branches` and `has_ambiguity` flags, applicable qualifications, labelled branch and qualification annotations, evidence pointers, and context.

Four SHA-256 digests identify the release and evidence. `manifest_sha256` hashes the exact root manifest, `version_hash` hashes the preserved canonical record bytes, `original_hash` hashes the cited original text, and `default_record_sha256` hashes the compact, sorted UTF-8 default record. Save the command and source filters with your results to reproduce the selection.

Direct source anchors give the exact original SHA and coordinates. Some fields, including genre, instead have indirect evidence through qualifications or reasons. Follow those pointers rather than assuming that an absent direct evidence list means there is no support.

Context matters because linked measurements, dates, and endpoints retain their own scoped qualification and branch maps. A quantity's qualification is not attached indiscriminately to the item noun, nor is one endpoint's uncertainty attributed to every participant in a relation. Inspect the context as well as the row target.

`has_branches` identifies choices. `has_ambiguity` also covers scoped qualification context. The annotation field `is_identified_branch` distinguishes a choice set from a qualification-only annotation. Check `status` for a selected or held decision and read the accompanying evidence.

An entry can have several participant and place links. Check the role on each link and the kind of its referenced mention. One caption can govern several postings. Repeating the caption does not multiply the number of people or events. Follow the measured subject and recap membership before adding quantities.

Calendar applicability retains roles such as document date, reference date, and service period. A rate’s numerator, denominator, population, and time basis remain distinct from an amount. Keep unlike native-vector components separate. A null is never zero.

For a held interpretation, compare the code and native wording on the same relation.

```python
from girsu import Graph

g = Graph()
title = g.research_value("P105740", "/relations/4/value/code")
assert title["value"] is None
print(g.pointer("P105740", "/relations/4/value/native_term"))  # sza3-[tam]
print([(x["qualification_id"], x["status"]) for x in title["branches"]])
```

The title code is held under `q12`. The field’s evidence leads to the seal and the competing editorial reading. The two sheep in the envelope correspond to the tablet’s one plus one, so the two witnesses supply a single count.

## Exporting JSON Lines or CSV

JSON Lines is the default output format. It preserves nested provenance and exact rational strings. For example:

```sh
python query_examples.py commodity barley --root . --source P100144 > barley.jsonl
python query_examples.py commodity barley --root . --source P100144 --format csv > barley.csv
```

Every CSV cell contains a JSON value, including strings and nulls. Decode each cell with `json.loads`, and import spreadsheet columns as text. This convention preserves `"1/2"` as an exact string rather than a spreadsheet date, distinguishes null from empty text, and prevents strings from beginning executable formulas. Nested provenance stays in JSON instead of expanding into duplicated rows.

```python
import csv, json
from fractions import Fraction

with open('barley.csv', newline='', encoding='utf-8') as stream:
    rows = ({key: json.loads(value) for key, value in cells.items()}
            for cells in csv.DictReader(stream))
    for row in rows:
        pass  # row['value'], row['qualifications'], row['evidence'] remain structured

exact_half = Fraction('1/2')  # exact arithmetic; no missing unit conversion is supplied
```

## Checking the release and following a predecessor

Run `python3 girsu.py verify` from the release root to check the file inventory, hashes and index bindings. Ordinary reads check the files they use. A reader pins the first manifest it opens. Start a new `Graph` after installing a different release.

```python
from girsu import Graph

g = Graph()
link = g.predecessor_link('P100144')
if link['resolution'] == 'exact_historical_version':
    target = link['target']
    revision = g.resolve_record_pointer(target['version_hash'], '/document/revision',
                                        target['source_id'], include_history=True)
    print(revision['value'])
```

By default, `resolve_record_pointer` searches only selected payloads. `include_history=True` allows an exact recovered revision. A predecessor may still be unavailable. Historical lookup leaves the ordinary default reading untouched. For the three archival selections use `current_only=False` on record access, or `--archival` for the query recipes.

For a field or its parent relation, `g.research_value(source_id, pointer).get("historical_captions", [])` lists available overlapping editorial replacements. Earlier labels are historical metadata outside scalar search.

`g.ledger_handle(source_id)["review"]` gives the current version binding, maintenance reviewers, any exact legacy decision, delivery and audit states, and matching holds. A null version means the registry has no current version. Use `g.rows("reviews", source_id, version_hash)` for assessments of those exact bytes, including adverse findings. An earlier verdict cannot establish acceptance of a later revision.

For general scalar search use `Graph.search_page`. An empty page can precede later matches. Pass its exact `next_cursor` and check `exhausted`. A limited page gives a prefix of matching scalar locations. The [README](../README.md) and [semantics](SEMANTICS.md) explain the broader interface.
