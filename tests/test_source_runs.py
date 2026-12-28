from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import source_runs
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class SourceScopeTests(TestCase):
    def setUp(self):
        self.raw = b"&P206166 = test\n@tablet\n1. ki a-ta\n2. ki b-ta\n"
        self.editor = RecordBuilder("P206166", self.raw, document_type="account")
        self.r = self.editor.record
        self.links = []
        for n in (1, 2):
            link = dict(id=f"link{n}", role="source", ref=f"m{n}")
            self.links.append(link)
            self.r["entries"].append(dict(id=f"entry{n}", participants=[link]))

    def test_paired_assignments_preserve_an_absent_second_source(self):
        targets = [source_runs._target(x["id"]) for x in self.links]
        options = [["m1", "m2"], ["m2", None]]
        key = source_runs._choice(self.editor, targets, options, "Two possible scopes.", [])
        q = local_index(self.r)[key]
        self.assertIn(key, self.r["document"]["important_uncertainty"])
        self.assertFalse(q["alternatives"]["exhaustive"])
        for opt, values in zip(q["alternatives"]["options"], options, strict=True):
            self.assertEqual(opt["assignments"], [
                dict(target=t, value=v) for t, v in zip(targets, values, strict=True)])

    def test_source_clause_cannot_shift_silently(self):
        def check():
            source_runs._sources(self.r, local_index(self.r), ["link1", "link2"],
                                 ["m1", "m2"], ["entry1", "entry2"])
        check()
        self.links[0]["ref"] = "m2"
        with self.assertRaisesRegex(ValueError, "changed source clause"):
            check()

    def test_predecessor_and_plan_are_both_bound(self):
        plan = [dict(first="link1")]
        decisions = {"P206166": (digest(encode(self.r)), plan)}
        with patch.object(source_runs, "decisions", return_value=decisions):
            for altered, steps in ((False, [dict(first="link2")]), (True, plan)):
                r = deepcopy(self.r)
                if altered:
                    r["entries"][0]["participants"].clear()
                before = encode(r)
                with self.assertRaisesRegex(ValueError, "changed source panel"):
                    source_runs.repair(r, steps, self.raw)
                self.assertEqual(encode(r), before)
