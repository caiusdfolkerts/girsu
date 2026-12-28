from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import parcel_groups
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class ParcelGroupTests(TestCase):
    def setUp(self):
        rows = ["1(disz) ninda mer hi", "1(disz) ninda kur hi", "1(iku) GAN2 bar 2(iku) ki",
                "a-sza3 2(iku) GAN2", "1(iku) GAN2 1(barig)", "1(iku) GAN2 su3", "sze-bi",
                "a engar", "u3 b"]
        self.raw = ("&P999998 = Example\n" + "".join(f"{n}. {v}\n" for n, v in enumerate(rows, 1))).encode()
        b = RecordBuilder("P999998", self.raw)
        ev = [b.anchor(i, 0, len(row.split())) for i, row in enumerate(rows, 2)]
        self.record = r = b.record
        r["mentions"] = [dict(id="m1", literal="a"), dict(id="m2", literal="b")]
        caption = [ev[3], *ev[-2:]]
        main = dict(id="main", ref="g", role="associated_person", evidence=caption)
        r["entries"] = [dict(id="area", kind="subtotal", part_id="part", participants=[main]),
                        dict(id="g", kind="group", part_id="part", group_members=["m1", "m2"],
                             evidence=caption)]
        details = []
        for n in (0, 1, 2, 4):
            k = f"link{n}"
            link = dict(id=k, ref="m1", role="associated_person", evidence=[ev[-2]])
            entry = dict(id=f"e{n}", participants=[link], evidence=[ev[n]], kind="detail", part_id="part")
            if n == 4:
                entry["measurements"] = [dict(id="measure", adopted=None, function=None)]
            r["entries"].append(entry)
            details.append([entry["id"], k, ev[n]])
        for i, owner, field in [(2, "g", "/group_members"), (28, "area", "/kind")]:
            r["qualifications"].append(dict(id=f"q{i}", support="well_supported", reasoning_ref=f"reason{i}",
                                            targets=[dict(record_id=owner, field=field)]))
            r["reasoning"].append(dict(id=f"reason{i}", evidence_refs=caption))
        self.ix = local_index(r)
        self.plan = [dict(area="area", main="main", group="g", members=["m1", "m2"], claims=["q2", "q28"],
                          details=details, start=2, close=ev[5:7], reason="The caption covers one parcel.")]
        self.pin = digest(encode(r)), deepcopy(self.plan)

    def apply(self, renew=False):
        pin = (digest(encode(self.record)), self.plan) if renew else self.pin
        with patch.object(parcel_groups, "decisions", return_value={"P999998": pin}):
            return parcel_groups.repair(self.record, self.plan, self.raw)

    def test_one_caption_and_no_distribution(self):
        old = deepcopy(self.record["entries"])
        event, = self.apply()
        ix = local_index(self.record)
        self.assertEqual(self.record["entries"][:2], old[:2])
        for e in old[2:]:
            p, = e["participants"]
            p.update(ref="g", evidence=ix["g"]["evidence"][1:])
            self.assertEqual(e, ix[e["id"]])
        q = ix[event["qualification"]]
        self.assertEqual(q["targets"], [dict(record_id=k, field="/ref") for k in event["links"]])
        self.assertEqual(ix[q["reasoning_ref"]]["premise_refs"], ["main", "q2", "q28"])

    def test_different_group_or_plan(self):
        self.plan[0]["details"].pop()
        self.assertRaisesRegex(ValueError, "predecessor", self.apply)
        self.plan = deepcopy(self.pin[1])
        self.ix["g"]["group_members"].reverse()
        self.assertRaisesRegex(ValueError, "principal parcel", self.apply, True)

    def test_late_individual_caption_is_atomic(self):
        self.ix["link4"]["ref"] = "m2"
        before = encode(self.record)
        self.assertRaisesRegex(ValueError, "detail association", self.apply, True)
        self.assertEqual(before, encode(self.record))

    def test_unsettled_group_and_changed_partner(self):
        self.ix["q2"]["support"] = "ambiguous"
        self.assertRaisesRegex(ValueError, "parcel assessment", self.apply, True)
        self.ix["q2"]["support"] = "well_supported"
        self.ix["m2"]["literal"] = "c"
        self.assertRaisesRegex(ValueError, "survey sequence", self.apply, True)

    def test_changed_capacity_or_witness(self):
        self.ix["measure"]["function"] = "amount"
        self.assertRaisesRegex(ValueError, "grain reading", self.apply, True)
        self.ix["measure"]["function"] = None
        self.raw = self.raw.replace(b"u3 b", b"u3 c")
        self.assertRaisesRegex(ValueError, "mismatch", self.apply)
