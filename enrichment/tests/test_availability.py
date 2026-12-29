from unittest import TestCase

from enrichment.availability import observe, states
from enrichment.report import Coverage, CLASSES, entry_coverage


class AvailabilityTests(TestCase):
    def setUp(self):
        self.coverage = Coverage((f"P{i:06d}", "no_atf") for i in range(1, 13))
        self.view = lambda: dict(states(self.coverage, CLASSES))

    def test_explicit_and_unobserved_are_distinct(self):
        self.coverage.states["no_atf"] &= ~9
        observe(self.coverage, dict(source="girsu", details={"absence_note": "$ (no linguistic content)"}), 1)
        observe(self.coverage, dict(source="girsu", details={"availability_class": "questioned_tablet_unavailability"}), 8)
        self.assertEqual(self.view()["registered_text"][:4], [
            "source_reports_no_linguistic_content", "no_atf", "no_atf", "questioned_tablet_unavailability"])

    def test_fragment_and_reference_states_are_independent(self):
        observe(self.coverage, dict(source="ebl", details={"A.1":{"http_status":200},
                                                          "A.2":{"http_status":404}}), 1024)
        self.coverage.add("identifier", "ebl", 1024, "candidate")
        self.assertEqual(self.view()["ebl_detail"][10], "mixed_200_404")
        self.assertEqual(self.view()["identifier.ebl"][10], "candidate")
        self.assertEqual(self.view()["ebl_detail"][9], "no_lead")

    def test_an_unreadable_witness_is_present(self):
        observe(self.coverage, dict(source="girsu", details=dict(atf=dict(placeholders_only=True))), 1)
        observe(self.coverage, dict(source="oracc", details=dict(edition_project="epsd2/admin/ur3")), 1)
        self.coverage.add("issue", "unreadable_edition", 1, "asserted")
        self.assertEqual(self.view()["registered_text"][0], "unreadable_lines")
        self.assertEqual(self.view()["oracc_record"][0], "unreadable_edition")

    def test_text_rows_seal_credits_and_excerpts_keep_their_own_status(self):
        stub = dict(source_id="P000001", object={}, document={}, publications=[], relationships=[],
                    editorial_history=[], observations=[], resources=[
                        dict(kind="transliteration", status="asserted", url_basis="bdtns_display_rows"),
                        dict(kind="seal_transliteration", status="candidate", url_basis="bdtns_contributor_role"),
                        dict(kind="translation", status="confirmed", scope="excerpt"),
                        dict(kind="transliteration_excerpt", status="asserted", scope="excerpt")])
        entry_coverage([stub], [], self.coverage)
        view = self.view()
        self.assertEqual(view["bdtns_reading.text_rows"][0], "asserted")
        self.assertEqual(view["bdtns_reading.seal_credit"][0], "candidate")
        self.assertEqual(view["bdtns_reading.text_credit"][0], "not_observed")
        self.assertEqual(view["excerpt.translation"][0], "confirmed")
        self.assertEqual(self.coverage.rows["excerpt", "transliteration"], 1)

    def test_asset_facet_does_not_invent_a_link(self):
        observe(self.coverage, dict(source="cdli_media", status="confirmed",
            resources=[{"kind":"hand_copy", "url":"https://cdli.earth/dl/lineart/P000001_l.jpg"}],
            details={"asset_facets":["photo", "lineart"]}), 1)
        self.assertEqual(self.view()["cdli_photo"][:2], ["indexed_unlocated", "not_observed"])
        self.assertEqual(self.view()["cdli_hand_copy"][0], "direct_pointer")

    def test_pending_secondary_identifier_is_exposed(self):
        c = self.coverage
        c.add("source", "bdtns", 1, "confirmed")
        c.add("source", "bdtns", 2, "candidate")
        c.add("bdtns_retrieval", "not_cached", 1, "asserted")
        c.add("bdtns_retrieval", "not_cached", 4, "asserted")
        c.add("issue", "empty_catalogue_record", 2, "asserted")
        self.assertEqual(self.view()["bdtns_detail"][:4], ["matched", "empty_record", "not_cached", "no_lead"])
        self.assertEqual(self.view()["bdtns_uncached_lead"][:4], ["yes", "none_recorded", "yes", "none_recorded"])
