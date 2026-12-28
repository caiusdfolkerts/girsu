from unittest import TestCase

from maintenance import movement_direction
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class MovementDirectionTest(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Test\n1. an-sza-an{ki} du\n"
        b = RecordBuilder("P999999", self.raw)
        place, clause = b.anchor(2, 0, 1), b.anchor(2, 0, 2)
        b.add("mentions", dict(id="m", kind="place", part_id="tablet",
                               literal="an-sza-an{ki}", evidence=[place]))
        b.add("entries", dict(id="e", kind="detail", part_id="tablet", evidence=[clause],
              action=dict(id="a", state="stated", type="other", evidence=[clause],
                          native_label="an-sza-an{ki} du"),
              places=[dict(id="p", role="destination", ref="m", evidence=[clause])]))
        text = "Anshan du is provisionally travel toward Anshan."
        self.q = b.qualify([dict(record_id="p", field="/role")], "unresolved",
                           ["meaning"], text, [clause])
        self.step = dict(host="e", claim="p", assessment=self.q, ref="m", reason=text, line=2)
        self.r = b.record
        self.x = local_index(self.r)

    def apply(self):
        self.step["pin"] = digest(encode(self.r))
        return movement_direction.repair(self.r, [self.step], self.raw)

    def test_holds_direction_only(self):
        self.apply()
        self.assertIsNone(self.x["p"]["role"])
        self.assertEqual(self.x["p"]["ref"], "m")
        self.assertEqual(self.x["a"]["state"], "stated")
        branch = self.x[self.q]["alternatives"]
        self.assertFalse(branch["exhaustive"])
        self.assertEqual(branch["options"][0]["assignments"], [
            dict(target=dict(record_id="p", field="/role"), value="destination")])
        with self.assertRaises(ValueError):
            self.apply()

    def test_supported_direction_remains(self):
        self.x[self.q]["support"] = "well_supported"
        with self.assertRaises(ValueError):
            self.apply()

    def test_other_disagreement(self):
        self.x[self.q]["targets"][0]["field"] = "/ref"
        with self.assertRaises(ValueError):
            self.apply()
