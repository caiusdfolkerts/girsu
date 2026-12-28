from copy import deepcopy
from unittest import TestCase

from maintenance import flock_pairs
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FlockPairTests(TestCase):
    def fixture(self, first="u8", second="udu-nita2", code="sheep", middle=None):
        rows = [f"4(disz) {first}", f"3(disz) {second}"]
        if middle:
            rows.insert(1, middle)
        self.raw = ("&P999999 = Test\n" + "".join(f"{n}. {row}\n"
                    for n, row in enumerate(rows, 1))).encode()
        b = RecordBuilder("P999999", self.raw, document_type="account")
        self.r = r = b.record
        items, measures = [], []
        for n in (2, 1 + len(rows)):
            end = len(rows[n - 2].split())
            ref = b.anchor(n, 0, end)
            item = b.item(code, [b.anchor(n, 1, end)])
            m = b.quantity(item, [b.term([b.anchor(n, 0, 1)], "count")], [ref],
                           rule="entity_count", dimension="count", adopt=True)
            r["entries"].append(dict(id="entry" + str(n), kind="detail", items=[item],
                                     measurements=[m], evidence=[ref], part_id="tablet"))
            items.append(item["id"])
            measures.append(m["id"])
        self.step = dict(left=items[0], right=items[1], head=first, positions=[1, 1], line=2,
                         panel=[row.split() for row in rows], measures=measures,
                         entries=[e["id"] for e in r["entries"]])
        self.pin()

    def pin(self):
        self.step["pin"] = flock_pairs.binding(local_index(self.r), self.step)

    def reject(self, plan=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            flock_pairs.repair(self.r, plan or [self.step], self.raw)
        self.assertEqual(self.r, old)

    def verify(self, field, labels):
        old = deepcopy(self.r)
        edits = flock_pairs.repair(self.r, [self.step], self.raw)
        self.reject()
        index = local_index(self.r)
        self.assertEqual(len(edits), 2)
        for edit, value in zip(edits, labels, strict=True):
            self.assertEqual(edit["field"], field)
            item = index[edit["id"]]
            attr = item.pop("attributes")[field]
            self.assertEqual(attr["value"], "atf:" + value)
            for key in edit["added"]:
                self.r["document"]["evidence"].remove(index[key])
        self.assertEqual(self.r, old)

    def test_explicit_species_pairs_only(self):
        for x, y, code in (("u8", "udu-nita2", "sheep"), ("kir11", "sila4-nita2", "lamb"),
                           ("ud5", "masz2-nita2", "goat")):
            self.fixture(x, y, code)
            self.verify("sex", (x, y))
        self.fixture("u8", "masz2-nita2")
        self.reject()
        self.fixture("u8", "udu-nita2#")
        self.reject()

    def test_shearing_labels(self):
        self.fixture("sila4 ba-ur4", "sila4 nu-ur4", "lamb")
        self.verify("status", ("ba-ur4", "nu-ur4"))

    def test_intervening_class_and_foreign_panel(self):
        self.fixture(middle="2(disz) udu-gal")
        self.verify("sex", ("u8", "udu-nita2"))
        self.fixture(middle="2(disz) udu hi-a")
        self.reject()
        self.fixture()
        self.r["entries"][1]["part_id"] = "envelope"
        self.reject()

    def test_no_existing_or_held_descriptor(self):
        self.fixture()
        a = self.r["entries"][1]["items"][0]
        a["attributes"] = {"status": dict(value=a["native_term_id"], evidence=a["designation"])}
        self.pin()
        self.reject()
        self.fixture()
        self.r["qualifications"].append(dict(id="held", support="ambiguous",
            targets=[dict(record_id=self.step["right"], field="/type_id")]))
        self.reject()

    def test_stale_duplicate_or_unevaluated_count(self):
        self.fixture()
        self.reject([self.step, self.step])
        self.step["pin"] = "0" * 64
        self.reject()
        self.r["entries"][1]["measurements"][0]["adopted"] = None
        self.pin()
        self.reject()

    def test_no_repeated_measurement_or_partial_token_evidence(self):
        self.fixture()
        self.r["relations"].append(dict(id="rep", type="repeated_representation",
                                        members=self.step["measures"]))
        self.reject()
        self.fixture()
        term = self.r["entries"][0]["measurements"][0]["expression"]["terms"][0]
        anchor = local_index(self.r)[term["evidence"][0]]
        anchor["spans"][0].update(character_start=0, character_end=1)
        self.reject()
