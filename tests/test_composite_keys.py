from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import composite_keys
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class CompositeKeysTest(TestCase):
    def setUp(self):
        line = "ma2 ur-mes? dumu lugal-im#?-[...]"
        self.original = f"&P999999 = Test\n1. {line}\n".encode()
        b = RecordBuilder("P999999", self.original)
        self.r = r = b.record
        clause = b.anchor(2, 0, 4)
        targets, rows = [], []
        for k, pos, value, mode in (("actor", 1, "ur-mes", "hold"), ("parent", 3, "lugal-im-...", "retain")):
            literal, ref = line.split()[pos], b.anchor(2, pos, pos + 1)
            r["mentions"].append(dict(id=k, kind="person", literal=literal, search_form=value,
                                      part_id="tablet", evidence=[ref]))
            targets.append(dict(record_id=k, field="/search_form"))
            rows.append(dict(mode=mode, key=k, value=value, literal=literal, refs=[clause, ref],
                             marks=[[ref, "queried"]], reason="Queried complete name or local fragment."))
        r["relations"].append(dict(id="kin", type="child_of", subject_id="actor",
                                   object_id="parent", evidence=[clause]))
        q = b.qualify(targets, "ambiguous", ["meaning"], "Two distinct readings.", [clause])
        self.plan = [dict(claim=q, lines=[[2, line]], rows=rows)]

    def apply(self):
        bound = {"P999999": (digest(encode(self.r)), self.plan)}
        with patch.object(composite_keys, "decisions", return_value=bound):
            composite_keys.repair(self.r, self.plan, self.original)

    def test_fragment_and_family_survive_separate_choice(self):
        old = deepcopy(self.r)
        self.apply()
        ix = local_index(self.r)
        self.assertIsNone(ix["actor"]["search_form"])
        self.assertEqual(self.r["relations"], old["relations"])
        self.assertEqual(self.r["mentions"][1], old["mentions"][1])
        q, other = self.r["qualifications"]
        option, = q["alternatives"]["options"]
        self.assertFalse(q["alternatives"]["exhaustive"])
        self.assertEqual(option["assignments"], [dict(target=dict(record_id="actor", field="/search_form"),
                                                      value="ur-mes")])
        self.assertNotIn("alternatives", other)
        self.assertEqual(other["targets"], [dict(record_id="parent", field="/search_form")])

    def test_rebound_partial_and_competing_plans(self):
        parent = self.plan[0]["rows"].pop()
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)
        self.plan[0]["rows"].append(parent)
        self.r["qualifications"].append(dict(self.r["qualifications"][0], id="competing"))
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)
