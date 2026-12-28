from copy import deepcopy
from unittest import TestCase

from maintenance import field_counterparts, seal_pairs
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class SealPairTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n"
                    b"1. kiszib3 lu2-dingir-ra dumu ga-a-ni\n"
                    b"@seal 1\n"
                    b"1. lu2-dingir-ra\n"
                    b"2. dumu ga-a-ni\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        for key, kind in (("body", "tablet"), ("legend", "seal")):
            b.add("parts", dict(id=key, kind=kind))
        self.body, self.owner, self.parent, self.father = [
            b.mention("person", [b.anchor(line, start, start + 1)], part, name)
            for line, start, part, name in [
                (2, 1, "body", "lu2-dingir-ra"), (4, 0, "legend", "lu2-dingir-ra"),
                (2, 3, "body", "ga-a-ni"), (5, 1, "legend", "ga-a-ni")]]
        party = b.link(self.body, "document_party", [b.anchor(2, 0, 4)])
        b.add("entries", dict(kind="detail", part_id="body", participants=[party]))
        relations = [
            b.add("relations", dict(type=kind, subject_id=child, object_id=parent, evidence=[ref]))
            for kind, child, parent, ref in [
                ("seal_owner", self.owner, "legend", b.anchor(4, 0, 1)),
                ("child_of", self.body, self.parent, b.anchor(2, 2, 4)),
                ("child_of", self.owner, self.father, b.anchor(5, 0, 2))]]
        self.plan = dict(names=[self.body, self.owner, self.parent, self.father],
                         words=["lu2-dingir-ra", "ga-a-ni"], relations=relations,
                         party=party["id"], title=None, prior=None,
                         refs=[e["id"] for e in self.record["document"]["evidence"]],
                         lines=[[n, b.lines[n - 1]] for n in (2, 4, 5)],
                         basis="Both occurrences show the same name and explicit filiation.")

    def apply(self):
        return seal_pairs.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_owner_and_parent_remain_distinct_pairs(self):
        before = deepcopy(self.record)
        edits = self.apply()
        self.assertEqual([x["members"] for x in edits],
                         [[self.body, self.owner], [self.parent, self.father]])
        self.assertEqual(self.record["mentions"], before["mentions"])
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["relations"][:3], before["relations"])
        claim, = self.record["qualifications"]
        self.assertEqual(claim["targets"], [dict(record_id=e["id"], field="/members") for e in edits])
        self.assertEqual(claim["support"], "well_supported")
        self.rejected()

    def test_existing_owner_pair_can_support_parent_only(self):
        self.plan["prior"] = "previous"
        self.record["relations"].append(dict(id="previous", type="local_coreference",
            evidence=self.plan["refs"], members=[self.body, self.owner]))
        edit, = self.apply()
        self.assertEqual(edit["members"], [self.parent, self.father])
        self.assertEqual(self.record["qualifications"][0]["targets"], [
            dict(record_id="previous", field="/members"),
            dict(record_id=edit["id"], field="/members")])

    def test_same_name_does_not_override_competing_parent(self):
        index = local_index(self.record)
        index[self.father].update(literal="ur-mes", search_form="ur-mes")
        self.rejected()
        index[self.father].update(literal="ga-a-ni", search_form="ga-a-ni")
        self.record["relations"][-1]["object_id"] = self.parent
        self.rejected()
        self.record["relations"][-1]["object_id"] = self.father
        self.record["mentions"].append(dict(index[self.father], id="other"))
        self.rejected()

    def test_held_parent_or_documentary_role_blocks_pair(self):
        for key, field in [(self.father, "/kind"), (self.plan["party"], "/role"),
                           (self.plan["relations"][-1], "/object_id")]:
            with self.subTest(key=key):
                self.record["qualifications"] = [dict(id="q", support="ambiguous",
                    targets=[dict(record_id=key, field=field)])]
                self.rejected()

    def test_sole_seal_and_exact_witness_required(self):
        self.record["relations"].append(dict(self.record["relations"][0], id="second"))
        self.rejected()
        self.record["relations"].pop()
        self.plan["refs"].pop()
        self.rejected()
        self.raw += b"3. extra\n"
        self.rejected()

    def office_fixture(self, office, code):
        self.raw = (f"&P999998 = witness\n1. kiszib3 lu2-dingir-ra {office}\n"
                    f"@seal 1\n1. lu2-dingir-ra\n2. {office}\n").encode()
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        for key, kind in (("body", "tablet"), ("legend", "seal")):
            b.add("parts", dict(id=key, kind=kind))
        body = b.mention("person", [b.anchor(2, 1, 2)], "body", "lu2-dingir-ra")
        owner = b.mention("person", [b.anchor(4, 0, 1)], "legend", "lu2-dingir-ra")
        party = b.link(body, "document_party", [b.anchor(2, 0, 3)])
        b.add("entries", dict(kind="detail", participants=[party]))
        seal = b.add("relations", dict(type="seal_owner", subject_id=owner, object_id="legend",
                                       evidence=[b.anchor(4, 0, 1)]))
        title = dict(native_term=office, code=code)
        a, c = [b.add("relations", dict(type="title", subject_id=who, value=title, evidence=[ref]))
                for who, ref in [(body, b.anchor(2, 2, 3)), (owner, b.anchor(5, 0, 1))]]
        self.plan.update(names=[body, owner], words=["lu2-dingir-ra", office], party=party["id"],
                         relations=[seal], body_title=a, title=c, title_value=title,
                         refs=[e["id"] for e in self.record["document"]["evidence"]],
                         lines=[[n, b.lines[n - 1]] for n in (2, 4, 5)],
                         basis="The same name and office occur in both places.")

    def test_office_without_parent_requires_distinguishing_title(self):
        self.office_fixture("dub-sar", "scribe")
        self.rejected()
        self.office_fixture("engar", "farmer")
        edit, = self.apply()
        self.assertEqual(edit["members"], self.plan["names"])


class FieldCounterpartTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. 1(iku) GAN2\n2. 2(iku) GAN2\n"
                    b"3. sze-bi 3(asz) gur\n")
        self.builder = b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        for n, label, word in [(2, "land", 1), (3, "land", 1), (4, "barley", 0)]:
            refs = [b.anchor(n, word, word + 1)]
            item = b.item(label, refs)
            b.add("entries", dict(id=f"entry{n}", kind="detail", items=[item],
                                  evidence=[b.anchor(n, 0, 2 if n < 4 else 3)],
                                  measurements=[dict(id=f"measure{n}", subject_ref=item["id"],
                                                      function="amount", adopted={
                                                          "dimension": "area" if n < 4 else "capacity",
                                                          "components": {"iku" if n < 4 else "gur": str(n - 1)}
                                                      })]))
        self.step = dict(grain="entry4", fields=["entry2", "entry3"], relation="rel", q="claim",
                         anchor=refs[0], label="sze-bi", prior=[],
                         refs=[e["evidence"][0] for e in self.record["entries"]],
                         text="The grain caption follows both field lines.")
        self.bind()

    def bind(self):
        i = local_index(self.record)
        basis = [i[k] for k in [self.step["grain"], *self.step["fields"]]]
        if self.step["prior"]:
            q = i[self.step["q"]]
            basis.extend([i[self.step["relation"]], q, i[q["reasoning_ref"]]])
        self.step.pop("binding", None)
        self.step["binding"] = field_counterparts.signature(
            self.record, self.step, [basis, [i[k] for k in self.step["refs"]]])

    def apply(self):
        return field_counterparts.repair(self.record, [self.step], self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_new_relation_only(self):
        before = deepcopy(self.record["entries"])
        self.apply()
        i = local_index(self.record)
        self.assertEqual(i["rel"]["scope_refs"], ["entry2", "entry3"])
        self.assertEqual(i["claim"]["targets"], [dict(record_id="rel", field="/scope_refs")])
        self.assertEqual(i["reason_claim"]["evidence_refs"], self.step["refs"])
        self.assertEqual(self.record["entries"], before)
        self.rejected()

    def test_extend_existing_scope_without_resolving_held_claim(self):
        b = self.builder
        b.add("relations", dict(id="rel", type="unclassified", subject_id="entry4",
                                scope_refs=["entry2"], evidence=[self.step["anchor"]]))
        self.step["q"] = b.qualify([dict(record_id="rel", field="/scope_refs")], "unresolved",
                                   ["meaning"], "Further extent held.", [self.step["anchor"]])
        self.step["prior"] = ["entry2"]
        self.bind()
        before = deepcopy(self.record["qualifications"])
        self.apply()
        self.assertEqual(self.record["qualifications"], before)
        self.assertEqual(self.record["document"]["important_uncertainty"], [self.step["q"]])
        self.assertEqual(self.record["relations"][0]["scope_refs"], self.step["fields"])
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], self.step["refs"])

    def test_changed_amount_or_competing_panel_is_rejected(self):
        m = self.record["entries"][0]["measurements"][0]
        prior = deepcopy(m)
        m["adopted"] = None
        self.rejected()
        m.update(prior)
        self.record["relations"].append(dict(id="other", subject_id="entry4", scope_refs=["entry2"]))
        self.rejected()

    def test_wrong_crop_duplicate_field_or_witness(self):
        before = deepcopy(self.step)
        for change in (dict(label="sze"), dict(fields=["entry2", "entry2"]), dict(fields=["entry4"])):
            self.step = {**before, **change}
            self.rejected()
        self.step = before
        self.raw += b"4. extra\n"
        self.rejected()
