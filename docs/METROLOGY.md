# Metrology for Girsu

AAS 183 (P100163) writes a barley amount with a subtraction. Under the attested royal standard its value is
2 × 300 + 60 + 3 × 10 − 1 = **689 sila₃**. The first example follows that quantity from the default reading
to its source. Use Python 3.11 or later from the repository root. The standard library suffices.

[Reference and sources](METROLOGY_REFERENCE.md) · [Coverage and reconciliation](METROLOGY_RESULTS.md)

```python
from girsu import Graph
from metrology import accounts

g = Graph()
book = next(accounts(g, sources="P100163"))  # strict
r = book["measure1"]
assert r.value.number == 689
print(r.native, r.measurement["expression"], r.rules, r.evidence)
print(r.source, r.version, r.default_hash, r.pointer, r.witness, r.rule_version)
field = g.research_value(r.source, r.pointer)
assert field["value"] == r.measurement
for key in r.evidence[0].anchors:
    print(key, book.context.literal(key))
```

A reading retains the expression, editorial deletions, adopted quantity or rate, evidence for each arm,
assumptions and recipe dependencies. The source, record version, default hash, pointer and witness hash
locate it. `field` gives the default branch and qualification annotations. Follow evidence IDs and
qualification targets in `book.row["record"]`. For the written amount use `r.measurement["evidence"]`
and the term anchors. A missing scalar has a `reason`. Never replace it with zero.

## Choose a calculation

| Mode | What it licenses |
| --- | --- |
| `native` | Read the written terms and adopted components. Add and subtract compatible `native_vector()` results without carrying. Membership checks distinguish equal and different component vectors. |
| `strict` (default) | Convert gur, barig, ban₂ and sila₃ on record-specific royal evidence. Keep literal, coded and scoped designations separate. Retain supported single units on a source-local scale when no conversion is licensed. |
| `conventional` | Select the ordinary Ur III tables in [the reference](METROLOGY_REFERENCE.md). Recognized royal designations and eligible unmarked measures can now share a scale. The reading records the applied convention. |

The further option `messenger_oil=True` is available only in conventional mode. It is off by default.
All modes use the same materialized default. They cannot fill a null adoption, settle an ambiguous membership
or change the original. `accounts(g, mode)` streams current records. Set `include_archival=True` explicitly
to include archival defaults, or pass `sources=` for indexed access to one ID or an iterable.

## Search the corpus

Generate a local index outside the repository. The command replaces an existing metrology index transactionally.
Close any open readers of that file before rebuilding. Live records need no index.

```sh
python3 -m metrology.index ../girsu-conventional.sqlite conventional
```

```python
from metrology.index import Index

completed = dict(function="amount", kind="detail", derived=False, posting_uncertain=False,
                 action="receipt", state="source_asserts_completed")
with Index(g, "../girsu-conventional.sqlite") as ix:
    assert ix.mode == "conventional" and not ix.messenger_oil
    barley = list(ix.search(**completed, item="barley", dimension="capacity",
                            unit="sila3", above=500, ordered=True))
    wool = list(ix.search(**completed, term="atf:siki", dimension="mass",
                          unit="gin2", above=3 * 60, ordered=True))
    print(ix.trace(wool[0]).value.to("ma-na"))
    bronze = list(ix.search(label="atf:gur%20zabar-ta"))
    ladles = list(ix.search(native_unit="atf:id-gur2"))
    held = list(ix.search(reason="withheld standard"))
    differences = list(ix.checks())
    detail = ix.account(differences[0]["source"])
    check = next(c for c in detail.checks() if c.pointer == differences[0]["pointer"])
    print(check, detail.support(check.operands))
```

These filters ask for incoming deliveries with completion asserted. `posting_uncertain=False`
excludes active uncertainty about the subject link, item or action. Magnitude and standard
restrictions are checked separately. Wool uses the exact term
`atf:siki`, often classified as `unclassified`. Broader searches can select other designations or
action predicates separately. The hits are measurements. Group postings, other spellings, outgoing
issues and other action states require different filters. No participant join multiplies a posting.

Filters are conjunctive. `above` is strict. `ordered=True` sorts exact rational values, then source and
pointer. Supply the output dimension, unit and function. For native and strict quantities specify
the exact `standard` as well, e.g. `royal:gur_lugal`. The default for conventional numeric comparisons
is `ur-iii`. Pass the standard from the reading for source-local comparisons. Use `label` for a literal designation or
relation cue and `native_unit` for an adopted component in either arm. Both searches include held
readings. A `royal` flag records evidence in either arm and can coexist with a veto. Use
`per_dimension` to find adopted denominators even on held rates. Filter by `population_ref` or
`time_basis_ref` only with a `source`, since the IDs are local. Use `reason` and `trace` to investigate.

## Arithmetic and scope

```python
from fractions import Fraction

def conventional(source):
    return next(accounts(g, "conventional", sources=source))

fields = conventional("P102273")
a, b, c, total = [fields[f"measure{i}"].value for i in range(1, 5)]
assert sorted([a, b, c]) == [a, c, b]
assert (a + b + c).to("iku") == total
assert total.number == Fraction(297573, 2)

rations = conventional("P100862")
assert rations.class_rate("measure2").ratio(rations.class_rate("measure6")) == Fraction(3, 2)
rate = conventional("P135575")["measure7"].value
assert rate.number == 25 and rate.per_unit("bur3").number == 450

ledger = conventional("P110297")
assert ledger["measure3"].value - ledger["measure12"].value == ledger["measure13"].value
```

Use integers, `Fraction` or reduced Girsu rational strings. `Value` supports addition, subtraction,
ordering, `times`, `ratio`, `to` and `per_unit`. Incompatible values compare unequal. Ordering and
arithmetic across incompatible dimensions, standards, periods or rate bases raise `Incompatible`.
The scalar carries its scale. Keep its reading for provenance. A quotient of measures is pure arithmetic
and establishes no commodity equivalence.

A rate uses its own [denominator](METROLOGY_REFERENCE.md#measured-rates). Population and period
references stay local. `class_rate` is an explicit
comparison of allocation descriptions (commodity, population class, attributes, action state and period).
It permits comparing two differently identified groups in the same stated period without merging them.
An absent period supplies no daily multiplier.

```python
# In AAS 183, q4 explains the subtraction, q5 the shared royal designation,
# and q6 the joint receipt. Review q4 and q6 before combining the four lines.
assert book.aggregate(book.readings, reviewed={"q4", "q6"}).number == 1283
with Index(g, "../girsu-conventional.sqlite") as ix:
    rows = ix.search(source="P100163", **completed, item="barley")
    subtotal, = ix.subtotals(rows, reviewed={"P100163": {"q4", "q6"}})
    assert subtotal.value.number == 1283
    print(subtotal.selected, subtotal.reason)
```

`aggregate` requires one compatible posting cohort. `reviewed` acknowledges specific permitted-use
qualifications, including those on expressions, terms, recipes and copies outside the selection.
It cannot remove a hold on a value, resolve a conflict or override overlap checks.
`subtotals` groups by source and returns the supporting readings or a reason for each hold.
Review documentary independence before adding values across sources. P129998, P205883, P321181 and
P321182 illustrate the risk of treating repeated text as independent deliveries.

`checks()` evaluates only complete, supported memberships as additive checks. A separate recipe owns
the signs and order for a balance, reconstruction or other calculation. A residual is always
**target minus expected**. A complete list may still have dependent members. Copies with supported
measurement-level correspondence contribute once. Entry-only links cannot pair individual numbers.
A written recap can be checked against its own written details when all are on one identified tablet
or envelope and every other copy of a member is on the other kind of witness. The check names the
part in its assumptions. The comparison licenses no choice between copies for a recipe or aggregate.
`support(ids)` follows the recorded links, including copies and premises, for inspection.
Reconstructed differences require a supported membership for the total, exact coverage by the
known operands and compatibility with all surviving written terms. A lost numeral remains null.
Written results stay visible when a check differs. An unverified computed result is withheld.

## Regenerate and verify

Use a fresh process and `Graph` after installing a corrected release. Rerun the same build command. The reader
rejects an index from a different manifest, reader or metrology implementation. There is no writable
overlay on the canonical record and no saved list of sources to update.

```sh
python3 -m unittest discover -s tests
python3 -m metrology.report > ../metrology-inventory.json
python3 -m metrology.report --review-standards > ../standard-code-review.csv
python3 tests/verify_metrology.py ../girsu-conventional.sqlite
python3 tests/replay_08b.py . --index ../girsu-conventional.sqlite --export ../08b-reconciliation.csv
```

The exhaustive check reports the upstream [README manifest mismatch](METROLOGY_RESULTS.md),
checks that file against the pinned commit and verifies every other file against the original manifest.
The last command checks the historical audit population and results.
An optional `--audit PATH/TO/econ-membership.csv` compares all complete memberships with the independent
audit table. A changed corpus should produce a fresh inventory and an explicitly reviewed baseline.
The historical replay intentionally checks the original release.
