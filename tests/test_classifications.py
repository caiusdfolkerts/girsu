from copy import deepcopy
import unittest

from maintenance import classifications
from maintenance.storage import digest


class ClassificationTests(unittest.TestCase):
    def setUp(self):
        self.text = b"&P000001 = Test\n1. ugula\n2. zi-ga\n3. kaskal-sze3\n"
        self.role = dict(id="p", role="associated_person", ref="m")
        self.action = dict(id="a", type="issue", state="source_asserts_completed", evidence=["e3"])
        self.purpose = dict(id="t", category="other", native_term="kaskal-sze3", evidence=["e4"])
        self.entry = dict(id="detail", participants=[self.role], action=self.action,
                          purposes=[dict(id="link", ref="t")])
        self.title = dict(id="r", subject_id="m", type="title",
                          value=dict(code="overseer", native_term="ugula"))
        self.q = dict(id="q1", support="well_supported", targets=[dict(record_id="r", field="/value")])
        self.record = dict(
            document=dict(source_id="P000001", purposes=[self.purpose],
                          source_version=dict(sha256=digest(self.text), bytes=len(self.text)),
                          evidence=[dict(id=f"e{i}", spans=[dict(line=i, token_start=0, token_end=1)])
                                    for i in [2, 3, 4]]),
            entries=[self.entry], mentions=[dict(id="m")], relations=[self.title],
            qualifications=[self.q])
        self.changes = [
            ["state", "a", "source_asserts_completed", "stated", "balance", "Outlay before deficit."],
            ["role", "p", "associated_person", "supervisor", "implicit_q1", "Extend the inferred office."],
            ["purpose", "t", "other", "travel_provision", "travel", "The journey package."]]

    def apply(self):
        return classifications.repair(self.record, self.changes, self.text)

    def test_account_balance_requires_the_reviewed_line_and_amount(self):
        self.text = self.text.replace(b"zi-ga", b"la2-ia3 2(disz)")
        self.record["document"]["source_version"] = dict(sha256=digest(self.text), bytes=len(self.text))
        spans = [dict(line=3, token_start=1, token_end=2)]
        self.record["document"]["evidence"].append(dict(id="n", spans=spans))
        term = dict(number="2", evidence=["n"])
        self.entry.update(kind="detail", measurements=[
            dict(function="amount", expression=dict(terms=[term]))])
        self.changes = [["balance", "detail", "detail", "balance", "L3 la2-ia3",
                         "The deficit closes the preceding account."]]
        for context in ("L2 la2-ia3", "L3 diri", "L0 la2-ia3", "L99 la2-ia3"):
            self.changes[0][4] = context
            with self.assertRaisesRegex(ValueError, "marked account balance"):
                self.apply()
        self.changes[0][4] = "L3 la2-ia3"
        term["evidence"] = ["e4"]
        with self.assertRaisesRegex(ValueError, "marked account balance"):
            self.apply()
        term["evidence"] = ["n"]
        before = deepcopy(self.record)
        self.apply()
        before["entries"][0]["kind"] = "balance"
        self.assertEqual(self.record, before)

    def test_scoped_balance_uses_separate_physical_lines(self):
        self.text = b"&P000001 = Test\n1. la2-ia3 1(asz)\n2. 2(disz)\n3. la2-ia3-am3\n"
        self.record["document"]["source_version"] = dict(sha256=digest(self.text), bytes=len(self.text))
        self.entry.update(kind="detail", evidence=["e3"], measurements=[
            dict(function="amount", expression=dict(terms=[dict(number="2", evidence=["e3"])]))])
        self.changes = [["balance", "detail", "detail", "balance", "L3 la2-ia3@2",
                         "The second product shares the opening deficit caption."]]
        self.apply()
        self.entry["kind"] = "detail"
        self.changes[0][4] = "L3 la2-ia3-am3@4"
        with self.assertRaisesRegex(ValueError, "marked account balance"):
            self.apply()
        self.entry["evidence"].append("e4")
        self.apply()
        self.assertEqual(self.entry["kind"], "balance")
        self.entry.update(kind="detail", evidence=["e3"])
        status = dict(value="atf:diri", evidence=["e4"])
        self.entry["items"] = [dict(id="i", attributes=dict(status=status))]
        with self.assertRaisesRegex(ValueError, "marked account balance"):
            self.apply()
        status["value"] = "atf:la2-ia3-am3"
        self.apply()
        self.assertEqual(self.entry["kind"], "balance")

    def test_scoped_updates_and_inference_target(self):
        expected = deepcopy(self.record)
        self.assertEqual(len(self.apply()), 3)
        expected["entries"][0]["participants"][0]["role"] = "supervisor"
        expected["entries"][0]["action"]["state"] = "stated"
        expected["qualifications"][0]["targets"].append(dict(record_id="p", field="/role"))
        expected["document"]["purposes"][0]["category"] = "travel_provision"
        self.assertEqual(self.record, expected)

    def test_conflicting_scope_or_branch_rejected(self):
        for key, field in [("detail", "action"), ("detail", "participants"), ("p", "ref"),
                           ("p", "role"), ("t", "category"), ("a", "state")]:
            for support in ("ambiguous", "well_supported"):
                with self.subTest(key=key, field=field, support=support):
                    record = deepcopy(self.record)
                    q = dict(id="q2", support=support, targets=[dict(record_id=key, field="/" + field)])
                    if support == "well_supported":
                        q["alternatives"] = dict(options=[])
                    record["qualifications"].append(q)
                    with self.assertRaises(ValueError):
                        classifications.repair(record, self.changes, self.text)

    def test_office_of_another_person(self):
        self.title["subject_id"] = "someone_else"
        with self.assertRaisesRegex(ValueError, "bearer"):
            self.apply()

    def test_second_party_is_not_silently_removed(self):
        self.entry["participants"].append(dict(id="p2", role="document_party", ref="m"))
        with self.assertRaisesRegex(ValueError, "competing"):
            self.apply()

    def test_local_association_replaces_unsupported_external_party_only(self):
        self.role["role"] = "referenced_document_party"
        self.changes = [["role", "p", self.role["role"], "beneficiary", "account",
                         "Local account caption."]]
        with self.assertRaisesRegex(ValueError, "competing"):
            self.apply()
        self.changes[0][3] = "associated_person"
        self.apply()
        self.assertEqual(self.role, dict(id="p", role="associated_person", ref="m"))

    def test_role_wording_cannot_change_independent_claims(self):
        self.q["reasoning_ref"] = "note"
        self.record["reasoning"] = [dict(id="note", text="Association")]
        self.changes.append(["wording", "note", "Association", "Supervisor", "q1", "Office scope."])
        self.record["qualifications"].append(dict(self.q, id="q2"))
        with self.assertRaisesRegex(ValueError, "single accompanying"):
            self.apply()

    def test_roster_wording_preserves_the_local_name_hold(self):
        target = dict(record_id="m", field="/kind")
        self.q.update(reasoning_ref="note", support="unresolved", targets=[target])
        self.record["reasoning"] = [dict(id="note", text="Kind open. Party.")]
        self.entry["participants"][0]["role"] = "document_party"
        self.changes = [
            ["role", "p", "document_party", "associated_person", "list", "Roster context."],
            ["wording", "note", "Kind open. Party.", "Kind open. Local association.", "q1",
             "The named slot is clear."]]
        for field in ["/role", "/literal", "/type_id"]:
            record = deepcopy(self.record)
            record["qualifications"][0]["targets"][0]["field"] = field
            with self.assertRaisesRegex(ValueError, "single accompanying"):
                classifications.repair(record, self.changes, self.text)
        before = deepcopy(self.q)
        self.apply()
        self.assertEqual(self.q, before)

    def test_unrelated_evidence(self):
        self.action["evidence"] = ["e4"]
        with self.assertRaisesRegex(ValueError, "expenditure"):
            self.apply()

    def test_an_unlinked_purpose(self):
        self.entry.pop("purposes")
        with self.assertRaisesRegex(ValueError, "linked"):
            self.apply()

    def test_title_preserves_the_native_office_and_bearer(self):
        self.title["value"]["code"] = "unclassified"
        self.title["evidence"] = ["e2"]
        self.record["mentions"][0]["kind"] = "person"
        self.record["qualifications"] = []
        self.changes = [["title", "r", "unclassified", "overseer", "ugula", "L2 names the office."]]
        expected = deepcopy(self.title)
        expected["value"]["code"] = "overseer"
        for field in ["/value", "/value/code", "/subject_id"]:
            q = dict(id="q2", support="ambiguous", targets=[dict(record_id="r", field=field)])
            self.record["qualifications"].append(q)
            with self.assertRaisesRegex(ValueError, "office|disputed"):
                self.apply()
            self.record["qualifications"].pop()
        self.title["evidence"] = ["e3"]
        with self.assertRaisesRegex(ValueError, "office"):
            self.apply()
        self.title["evidence"] = ["e2"]
        self.assertEqual(self.apply()[0]["field"], "value/code")
        self.assertEqual(self.title, expected)

    def test_item_requires_the_anchored_form_and_an_adopted_type(self):
        self.text = self.text.replace(b"ugula", b"dabin")
        self.record["document"]["source_version"]["sha256"] = digest(self.text)
        item = dict(id="i", native_term_id="atf:dabin", designation=["e2"], type_id="unclassified")
        self.entry["items"] = [item]
        self.changes = [["item", "i", "unclassified", "flour", "dabin", "L2 names the flour."]]
        self.record["qualifications"].append(
            dict(id="q2", support="ambiguous", targets=[dict(record_id="i", field="/type_id")]))
        with self.assertRaisesRegex(ValueError, "disputed"):
            self.apply()
        self.record["qualifications"].pop()
        item["designation"] = ["e3"]
        with self.assertRaisesRegex(ValueError, "designation"):
            self.apply()
        item["designation"] = ["e2"]
        self.apply()
        self.assertEqual(item, dict(id="i", native_term_id="atf:dabin", designation=["e2"], type_id="flour"))

    def test_inferred_mixed_herd_keeps_its_assessment_and_has_no_literal(self):
        item = dict(id="i", native_term_id=None, designation=None, type_id="ox")
        self.entry["items"] = [item]
        self.q["reasoning_ref"] = "note"
        self.record["reasoning"] = [dict(id="note", text="Ox")]
        self.changes = [
            ["inferred", "i", "ox", "unclassified", "q1", "The subtotal includes cows."],
            ["wording", "note", "Ox", "Mixed cattle", "q1", "Name the actual group."]]
        with self.assertRaisesRegex(ValueError, "assessment"):
            self.apply()
        self.q["targets"] = [dict(record_id="i", field="/type_id")]
        self.apply()
        self.assertEqual(item, dict(id="i", native_term_id=None, designation=None, type_id="unclassified"))
        self.assertEqual(self.record["reasoning"][0]["text"], "Mixed cattle")
        self.changes = [["wording", "note", "Mixed cattle", "Ox", "q1", "Unrelated rewrite."]]
        with self.assertRaisesRegex(ValueError, "accompanying"):
            self.apply()

    def test_provision_is_not_an_assertion_of_receipt(self):
        self.role["evidence"] = ["e2"]
        self.entry.update(evidence=["e2", "e3"], measurements=[dict(id="amount", evidence=["e3"])])
        self.record["reasoning"] = []
        change = ["role", "p", "associated_person", "beneficiary", "provision",
                  "The named bearer closes this provision."]
        old = deepcopy(self.action)
        edit, = classifications.provisions(self.record, [change], self.text)
        self.assertEqual(self.action, old)
        self.assertEqual(self.role["role"], "beneficiary")
        q = self.record["qualifications"][-1]
        self.assertEqual(q["id"], edit["assessment"])
        self.assertEqual(q["targets"], [dict(record_id="p", field="/role")])
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], ["e2", "e3"])

    def test_missing_quantified_provision(self):
        change = ["role", "p", "associated_person", "beneficiary", "provision", "Assessed."]
        with self.assertRaisesRegex(ValueError, "quantified"):
            classifications.provisions(self.record, [change], self.text)

    def test_stock_caption_changes_stage_only(self):
        self.entry.update(kind="detail", evidence=["e3"])
        self.record["reasoning"] = []
        change = [*self.changes[0][:4], "shared_stock", "The outlay caption classifies this posting."]
        prior = deepcopy(self.action)
        self.role["role"] = "recipient"
        with self.assertRaisesRegex(ValueError, "stock stage"):
            classifications.stock(self.record, [change], self.text)
        self.role["role"] = "associated_person"
        self.q["targets"].append(dict(record_id="a", field="/state"))
        with self.assertRaisesRegex(ValueError, "stock stage"):
            classifications.stock(self.record, [change], self.text)
        self.q["targets"].pop()
        self.action["evidence"] = ["e2"]
        with self.assertRaisesRegex(ValueError, "stock caption"):
            classifications.stock(self.record, [change], self.text)
        self.action["evidence"] = prior["evidence"]
        edit, = classifications.stock(self.record, [change], self.text)
        self.assertEqual(self.action, dict(prior, state="stated"))
        claim = self.record["qualifications"][-1]
        self.assertEqual(edit["assessment"], claim["id"])
        self.assertEqual(claim["targets"], [dict(record_id="a", field="/state")])
        self.assertIn("permitted_use", claim["impact"])

    def test_a_postposed_deficit_needs_explicit_scope(self):
        self.text = b"&P000001 = Test\n1. 1(disz)\n2. la2-ia3-am3\n3. ugula\n"
        self.record["document"]["source_version"] = dict(sha256=digest(self.text), bytes=len(self.text))
        self.entry.update(kind="detail", evidence=["e2"], measurements=[
            dict(function="amount", expression=dict(terms=[dict(number="1", evidence=["e2"])]))])
        rel = dict(id="c", type="unclassified", native_label="la2-ia3-am3", evidence=["e3"],
                   scope_refs=["detail"])
        self.record["relations"].append(rel)
        context = dict(posting=2, line=3, word="la2-ia3-am3", relation="c", refs=["e3"])
        self.changes = [["balance", "detail", "detail", "balance", context, "Deficit under c."]]
        for field, value in [("scope_refs", []), ("evidence", ["e4"]), ("native_label", "diri")]:
            original, rel[field] = rel[field], value
            with self.assertRaisesRegex(ValueError, "marked account balance"):
                self.apply()
            rel[field] = original
        self.apply()
        self.assertEqual(self.entry["kind"], "balance")
