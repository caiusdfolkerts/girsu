from copy import deepcopy
from unittest import TestCase

from maintenance import wage_fields
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class WageFieldTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n1. 2(bur3) GAN2 1(asz)-ta\n"
                    b"2. 4(disz) a2 hun-ga2\n3. a-sza3 du6\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = r = b.record
        a, w, p = refs = [b.anchor(n, 0, count) for n, count in [(2, 3), (3, 3), (4, 2)]]
        r["mentions"].append(dict(id="field", part_id="part1", kind="place", evidence=[p]))
        r["document"].setdefault("purposes", []).append(dict(id="purpose", category="remuneration"))
        r["entries"].extend([
            dict(id="area", part_id="part1", kind="detail", evidence=[a],
                 places=[dict(id="link", role="reference_location", ref="field", evidence=[p])],
                 measurements=[dict(id="amount", function="amount", adopted=dict(dimension="area"))]),
            dict(id="work", part_id="part1", kind="detail", evidence=[w],
                 purposes=[dict(id="pay", ref="purpose", role="purpose")],
                 measurements=[dict(id="hire", function="amount", adopted=None)])])
        self.step = dict(area="area", work="work", place="field", link="link", purpose="purpose",
                         refs=refs, context=[], lines=[2, 3, 4], text="Field closes the hire panel.")
        self.bind()

    def bind(self):
        self.step["pin"] = wage_fields.binding(self.r["document"], local_index(self.r), self.step)

    def test_only_the_field_reference(self):
        before = deepcopy(self.r)
        events = wage_fields.repair(self.r, [self.step], self.raw)
        ix = local_index(self.r)
        self.assertEqual(events, [dict(id="wage_field_work", work="work", place="field")])
        self.assertEqual(ix["work"].pop("places"), [dict(ix["link"], id="wage_field_work")])
        self.assertEqual(self.r["qualifications"].pop()["targets"],
                         [dict(record_id="wage_field_work", field="/ref")])
        self.assertEqual(self.r["reasoning"].pop()["evidence_refs"], self.step["refs"])
        self.assertEqual(self.r, before)

    def reject(self, plan):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            wage_fields.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, before)

    def test_pin_and_duplicate(self):
        self.reject([self.step, self.step])
        self.reject([dict(self.step, text="Different interpretation.")])
        local_index(self.r)["hire"]["adopted"] = {"dimension": "count"}
        self.reject([self.step])

    def test_different_role_or_endpoint(self):
        link = local_index(self.r)["link"]
        link["role"] = "destination"
        self.bind()
        self.reject([self.step])
        link.update(role="reference_location", ref=None)
        self.bind()
        self.reject([self.step])

    def test_competing_scope(self):
        self.r["relations"].append(dict(id="rel", evidence=self.step["refs"][2:], scope_refs=["work"]))
        self.reject([self.step])

    def test_replay_and_bad_anchor(self):
        wage_fields.repair(self.r, [self.step], self.raw)
        self.bind()
        self.reject([self.step])
        self.setUp()
        self.step["refs"].reverse()
        self.bind()
        self.reject([self.step])
