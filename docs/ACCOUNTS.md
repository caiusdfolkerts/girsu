# Accounting checks

Run the full [record validator](VALIDATOR.md) on the canonical record and the bound original bytes. Its accounting pass uses [the V1 account conventions](schema/ACCOUNT_VALUE_CONVENTIONS_V1.md) and [runtime refinements](schema/SOURCE_RECORD_RUNTIME_REFINEMENTS_V1.md). It requires the maintenance dependencies in `requirements.txt`.

## Written quantities

`maintenance.accounts.expression_components(expression)` returns a native vector of canonical rational strings or `None` if an essential operand is missing or the expression is unresolved. The calculation uses exact fractions. It skips marked deletions, respects subtraction and keeps distinct native components separate. A cancellation can produce an explicit zero. A missing component never supplies a zero.

For example, the expression below evaluates to `{"gur": "2", "sila3": "-1/6"}`.

```python
from maintenance.accounts import expression_components

expression = {
    "rule": "native_vector",
    "terms": [
        {"op": "add", "number": "2", "unit": "gur"},
        {"op": "subtract", "number": "1/2", "unit": "sila3"},
        {"op": "add", "number": "1/3", "unit": "sila3"},
    ],
}
assert expression_components(expression) == {"gur": "2", "sila3": "-1/6"}
```

This function evaluates supplied operands. The validator separately checks the original signs against the evidence anchors, including exact native unit spellings. A compound sign can support several explicitly qualified operands. In P204466, the shared anchor `5(disz)+[3(disz)]` supports two ordered terms with coefficients 5 and 3. Comparing each term to the entire compound would give the wrong check.

The validator checks physical order using the first anchor of each known, operative term. It excludes later anchors used for shared units. For memberships it checks the first written operand of each member when all members have expressions. A calculation without a written position prevents this ordering test.

## Standards and rate bases

`UNITS` and `STANDARDS` expose the frozen V1 vocabulary. No unit conversion is defined. The royal designation `gur_lugal` requires the appropriate capacity components and evidence for the words `gur` and `lugal`. Inherited scope can supply those words separately. Open native labels must reproduce the selected evidence exactly. Arithmetic keeps each label's identity, including its editorial notation.

A scoped relation can carry the governing standard across a panel. For P110601, `rel1` identifies `gur lugal` on line 6 and names the entries within its scope. Inspect this relation alongside the quantities before inferring that a standard is absent.

A rate expression evaluates the numerator. The denominator, population and time basis are independent claims. An absent time basis supplies no period. For P111745, the two bird rates have numerators of 5 and 12 in the native `gin2-ta` unit. Qualification `q6` leaves their physical dimension unresolved while preserving both native values and per-animal bases.

Under the V1 runtime addendum, a non-null `population_ref` points to a local item or semantic group entry, whatever the denominator dimension. A measurement of the population uses the same endpoint as its `subject_ref`. For example, P141846's rate `measure126` applies to `item125` even though the count in `measure125` remains unresolved. When a named population has no written count, a group can record just that occurrence. The number of member references supplies no headcount. A shared period does not imply a shared beneficiary. Leave materially uncertain attachments held with their qualifications. An inapplicable population on a geometric rate can be null without implying uncertainty.

## Membership and calculation

`recipe_inputs(recipe, memberships)` resolves the authoritative ordered operands. For a recap it follows the membership ID. The written target remains a separate measurement.

`evaluate_recipe(recipe, measurements, memberships)` accepts dictionaries keyed by local IDs. It returns `(dimension, (standard_ref, native_standard_id), components)`, or `None` for a held input or incomplete membership. It raises `ValueError` on incompatible arithmetic. The function uses the supplied adopted inputs. The record validator checks their caches, dependencies and cycles independently.

Addition and subtraction require the same dimension and standard identity. A quotient requires scalar operands on the same axis and a nonzero denominator. Multiplication requires an explicit ratio or a compatible rate and population. A duration can supply the basis of a time rate whose population is absent. A recipe with a conversion standard fails because V1 defines no conversion factors.

Complete membership names an additive scope. Known dimensions of the target and its members must agree. An unknown dimension stays open. A rate is not an additive member. For a periodic subtotal the target may be a rate whose numerator is the subtotal. The rate must have a time denominator and a matching service-period link on the entry that owns the target measurement. In P205733, four and three ban2 form the seven-ban2 monthly numerator. Its thirteen-month counterpart is a separate written amount.

Nonadditive associations, such as a product block containing jar counts and grain quantities, use scoped relations and explicit use restrictions. A partial membership cannot authorize a complete sum. P110517 retains the first saga recap as written, even though its detail terms differ. The validator checks separately written values against their own expressions and calculated values against their recipes.

## Repetition and overlap

Membership and additive recipes must avoid overlapping operand branches. A written recap and its own details cannot contribute separately to one sum. A repeated pair inside one branch can describe the same posting in a detail and a recap. Adding the two branches independently would duplicate that posting.

A supported documentary correspondence identifies exact local item pairs across a tablet and envelope. P204992 preserves the shorter tablet skin designation and the fuller envelope designation separately. P116312 preserves the quality `gibil` only on the envelope. Its qualified repetition describes one account without supplying that quality to the tablet.

In P122885 the tablet writes `gurusz` and the envelope `erin2`. Correspondence for the headcounts and correspondence for the rate populations require separate assertions. Each cites two measurement witnesses and a supported local match between participants in the same specific role. The source readings, amounts, dimensions, attributes, units and standards remain separately checkable. The asserted item map applies only to the differing subject or population for that pair, in member order. Its assessment must address meaning and permitted use and cite the measurements and context relations as premises. Unresolved dependencies block this exception. Equal numbers alone establish no correspondence.

The validator checks the representations, not their historical interpretation. It cannot infer an omitted operand, a physical conversion or a missing association from numerical agreement. Source review remains necessary.

Run the accounting regressions from the repository root with `python3 -m unittest discover -s tests -p test_accounts.py`.
