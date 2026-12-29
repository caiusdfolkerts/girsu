from copy import deepcopy
from unittest import TestCase

from maintenance import measured_contexts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class MeasuredContextTests(TestCase):
    def setUp(self):
        self.raw = (b"&P110068 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 1(bur3) GAN2\n2. 1(bur3) GAN2\n3. 1(bur3) GAN2\n"
                    b"4. 1(bur3) GAN2\n5. 1(bur3) GAN2\n6. i3-da-mu i3-gid2\n"
                    b"7. mu en eridu{ki}\n@reverse\n1. 1(bur3) GAN2\n2. 1(bur3) GAN2\n"
                    b"3. 1(bur3) GAN2\n4. 1(bur3) GAN2\n5. 1(bur3) GAN2\n"
                    b"6. 1(bur3) GAN2\n7. lu2-{d}nin-ildu3 i3-gid2\n8. mu ha-ar-szi{ki}\n")
        b = RecordBuilder("P110068", self.raw, document_type="account")
        self.record = r = b.record
        b.coverage("complete")
        b.add("parts", dict(id="tablet", kind="tablet", parent_id=None,
                            line_ranges=[dict(start=3, end=21)]))
        for n in range(5, 21):
            if n != 12:
                b.add("evidence", dict(id=f"ev{n}", spans=[dict(line=n, token_start=0, token_end=2)]))
        for j, n in enumerate([5, 6, 7, 8, 9, 13, 14, 15, 16, 17, 18], 1):
            marks = [f"ev{n}"]
            measure = dict(id=f"measure{j}", function="amount",
                           expression=dict(terms=[dict(id=f"term{j}", evidence=marks)]))
            r["entries"].append(dict(id=f"entry{j}", part_id="tablet", kind="detail",
                                     evidence=marks, measurements=[measure]))
        for j, n, keys in [(1, 11, range(1, 6)), (2, 20, range(6, 12))]:
            ref, host = f"date{j}", f"entry{11 + j}"
            marks = [f"ev{n}"]
            r["document"]["dates"].append(dict(id=ref, kind="calendar", evidence=marks))
            r["entries"].append(dict(id=host, part_id="tablet", kind="group", evidence=[f"ev{n - 1}"],
                                     dates=[dict(id=f"link{j}", role="document_date", ref=ref, evidence=marks)]))
            r["relations"].append(dict(id=f"rel{j}", type="unclassified", subject_id=host,
                                        scope_refs=[f"entry{k}" for k in keys],
                                        native_label="i3-gid2", evidence=[f"ev{n - 1}"]))
        for key in ["q3", "q5"]:
            r["qualifications"].append(dict(id=key, support="well_supported", targets=[]))
        self.ix = local_index(r)
        self.plan = measured_contexts._plan(r, self.raw)

    def reject(self, raw=None):
        prior = deepcopy(self.record)
        with self.assertRaises(ValueError):
            measured_contexts.repair(self.record, self.plan, raw or self.raw)
        self.assertEqual(self.record, prior)

    def test_faces(self):
        changes = measured_contexts.repair(self.record, self.plan, self.raw)
        self.assertEqual(len(changes), 11)
        for n in range(1, 12):
            link, = self.ix[f"entry{n}"]["dates"]
            self.assertEqual(link["role"], "document_date")
            self.assertEqual(link["ref"], "date1" if n <= 5 else "date2")
        self.reject()

    def test_crossed_faces(self):
        self.ix["rel1"]["scope_refs"][-1] = "entry6"
        self.reject()

    def test_existing_link(self):
        self.ix["entry6"]["dates"] = [dict(id="link3", role="reference_date", ref="date2", evidence=["ev20"])]
        self.reject()

    def test_changed_witness(self):
        self.reject(self.raw.replace(b"mu en eridu", b"mu en nanna"))

    def test_held_scope(self):
        self.record["qualifications"].append(dict(id="q6", support="ambiguous",
                                                  targets=[dict(record_id="rel2", field="/scope_refs")]))
        self.reject()

    def test_changed_role_or_evidence(self):
        self.ix["link2"]["role"] = "reference_date"
        self.reject()
        self.ix["link2"]["role"] = "document_date"
        self.ix["link2"]["evidence"] = ["ev11"]
        self.reject()

    def test_incomplete_plan(self):
        self.plan.pop()
        self.reject()

    def test_wrong_temporal_authority(self):
        self.ix["date1"]["kind"] = "duration"
        self.reject()

    def test_replaced_reason(self):
        self.plan[0]["reason"] = "The event happened then."
        self.reject()
