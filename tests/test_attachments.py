from copy import deepcopy
import unittest

from maintenance.attachments import redundant_items, redundant_mentions, redundant_purposes, share


class MentionOccurrenceTests(unittest.TestCase):
    def setUp(self):
        self.anchors = [dict(id=k, spans=[dict(line=23, token_start=1, token_end=2)])
                        for k in ("a", "b")]
        name = dict(literal="ur2-ra-dingir", kind="person", part_id="tablet",
                    search_form="ur2-ra-dingir")
        self.second = dict(name, id="m2", evidence=["b"])
        self.record = dict(document=dict(evidence=self.anchors),
                           mentions=[dict(name, id="m1", evidence=["a"]), self.second])

    def test_same_token_under_two_evidence_ids(self):
        self.assertEqual(list(redundant_mentions(self.record)),
                         ["duplicate mention occurrence m1 and m2"])

    def test_separate_words_parts_and_kinds(self):
        for change in (dict(line=24), dict(token_start=2, token_end=3)):
            self.anchors[1]["spans"][0] = {**self.anchors[0]["spans"][0], **change}
            self.assertFalse(list(redundant_mentions(self.record)))
        self.anchors[1]["spans"] = self.anchors[0]["spans"]
        self.second["part_id"] = "legend"
        self.assertFalse(list(redundant_mentions(self.record)))
        self.second.update(part_id="tablet", kind="collective")
        self.assertFalse(list(redundant_mentions(self.record)))


class RepeatedItemTests(unittest.TestCase):
    def setUp(self):
        land = dict(type_id="land", native_term_id="atf:GAN2-gu4", designation=["field"])
        self.one, self.two = (dict(land, id=key) for key in ("first", "second"))
        self.entry = dict(id="posting", items=[self.one, self.two])
        self.record = dict(entries=[self.entry])

    def test_caption_copied_after_reclassification(self):
        self.assertEqual(len(list(redundant_items(self.record))), 1)
        self.entry["measurements"] = [dict(subject_ref="first")]
        self.one["attributes"] = dict(status={"value": "local"})
        self.assertEqual(list(redundant_items(self.record)),
                         ["unattached duplicate item second on posting"])

    def test_independent_reference_including_alternative(self):
        self.entry["measurements"] = [dict(subject_ref="first")]
        self.record["qualifications"] = [dict(alternatives=dict(options=[
            dict(assignments=[dict(value="second")])]))]
        self.assertFalse(list(redundant_items(self.record)))

    def test_different_occurrences_and_scopes(self):
        self.two["designation"] = ["other_field"]
        self.assertFalse(list(redundant_items(self.record)))
        self.two["designation"] = ["field"]
        self.entry["items"].pop()
        self.record["entries"].append(dict(id="other", items=[self.two]))
        self.assertFalse(list(redundant_items(self.record)))


class SharedAssertionTests(unittest.TestCase):
    def setUp(self):
        day = dict(day=11, kind="calendar", evidence=["ev1"])
        provision = dict(category="subsistence", native_term="sze-ba",
                         entity_refs=["m1"], evidence=["ev2"])
        self.record = dict(
            document=dict(dates=[dict(day, id=k) for k in ("d1", "d2")],
                          purposes=[dict(provision, id=k) for k in ("p1", "p2")]),
            entries=[dict(id="e" + i,
                          dates=[dict(id="when" + i, role="entry_date", ref="d" + i,
                                      evidence=["ev1"])],
                          purposes=[dict(id="why" + i, role="purpose", ref="p" + i,
                                         evidence=["ev2"])]) for i in ("1", "2")],
            qualifications=[], relations=[])

    def test_links_keep_the_same_content_and_identity(self):
        def expanded():
            doc = self.record["document"]
            return [(entry["id"], link["id"], link["role"], link["evidence"],
                     {k: v for k, v in obj.items() if k != "id"})
                    for entry in self.record["entries"] for field in ("dates", "purposes")
                    for link in entry[field] for obj in doc[field] if link["ref"] == obj["id"]]

        before = expanded()
        changes = share(self.record)
        self.assertEqual([x["former"] for x in changes], ["d2", "p2"])
        self.assertEqual([x["links"] for x in changes], [["when2"], ["why2"]])
        self.assertEqual(expanded(), before)
        self.assertEqual(share(self.record), [])

    def test_independent_contexts_do_not_merge(self):
        for case in ("span", "content", "different_role", "same_entry", "unused",
                     "target", "option", "interval"):
            row = deepcopy(self.record)
            doc = row["document"]
            links = row["entries"][1]["dates"]
            if case == "span":
                doc["dates"][1]["evidence"] = ["ev3"]
            elif case == "content":
                doc["dates"][1]["day"] = 12
            elif case == "different_role":
                links[0]["role"] = "due_date"
            elif case == "same_entry":
                row["entries"][0]["dates"].extend(links)
            elif case == "unused":
                links.clear()
            elif case == "target":
                row["qualifications"] = [dict(targets=[dict(record_id="d1", field="/day")])]
            elif case == "option":
                row["qualifications"] = [dict(alternatives=dict(options=[
                    dict(assignments=[dict(value="d2")])]))]
            else:
                doc["dates"].append(dict(id="i", kind="interval", start_ref="d1", end_ref="d2"))
            self.assertEqual([x["former"] for x in share(row)], ["p2"], case)

    def test_publication_detects_only_explicitly_redundant_purposes(self):
        first, second = self.record["entries"]
        self.assertEqual(list(redundant_purposes(self.record)), [])
        second["purposes"].clear()
        self.assertEqual(list(redundant_purposes(self.record)), ["unattached duplicate purpose p2"])
        first["purposes"].clear()
        self.assertEqual(list(redundant_purposes(self.record)), [])
        self.record["document"]["purposes"].pop()
        self.assertEqual(list(redundant_purposes(self.record)), [])

    def test_publication_distinguishes_applicability_and_dependencies(self):
        first, second = self.record["entries"]
        first["purposes"].extend(second["purposes"])
        second["purposes"].clear()
        self.assertEqual(list(redundant_purposes(self.record)),
                         ["duplicate purpose links why1 and why2 on e1"])
        for case in ("span", "entity", "target", "option"):
            record = deepcopy(self.record)
            if case == "span":
                record["entries"][0]["purposes"][1]["evidence"] = ["ev3"]
            elif case == "entity":
                record["document"]["purposes"][1]["entity_refs"] = ["m2"]
            elif case == "target":
                record["qualifications"] = [dict(targets=[dict(record_id="p1", field="/category")])]
            else:
                record["qualifications"] = [dict(alternatives=dict(options=[
                    dict(assignments=[dict(value="p2")])]))]
            self.assertEqual(list(redundant_purposes(record)), [], case)


class QualifiedCopiesTests(unittest.TestCase):
    def setUp(self):
        for_side = ["a", "b"]
        self.pair = ["purpose_" + k for k in for_side]
        self.record = dict(
            document=dict(purposes=[dict(id=k, evidence=["e"], category=None) for k in self.pair]),
            entries=[dict(id=k, purposes=[dict(id="link_" + k, role="purpose",
                                                   ref="purpose_" + k, evidence=[k])]) for k in for_side],
            qualifications=[dict(id="q_" + k, support="unresolved", reasoning_ref="note_" + k,
                targets=[dict(record_id="purpose_" + k, field="/category")]) for k in for_side],
            reasoning=[dict(id="note_" + k, text="Heading damaged.", evidence_refs=["e"]) for k in for_side])

    def repair(self):
        from maintenance import attachments
        return attachments.repair(self.record, [["purposes", self.pair]])

    def test_exact_private_hold_is_kept_on_the_shared_assertion(self):
        links = [dict(e["purposes"][0], ref=self.pair[0]) for e in self.record["entries"]]
        before = deepcopy(self.record["qualifications"][0])
        self.assertEqual(len(self.repair()), 1)
        self.assertEqual(self.record["qualifications"], [before])
        self.assertEqual(len(self.record["reasoning"]), 1)
        self.assertEqual([e["purposes"][0] for e in self.record["entries"]], links)

    def test_keep_independent_joint_claims(self):
        for q, e in zip(self.record["qualifications"], self.record["entries"]):
            q["targets"].append(dict(record_id=e["id"], field="/kind"))
        self.repair()
        self.assertEqual(len(self.record["qualifications"]), 2)
        for q in self.record["qualifications"]:
            self.assertEqual(q["targets"][0]["record_id"], self.pair[0])

    def test_no_merge_of_disagreement_alternatives_or_external_use(self):
        from maintenance import attachments
        for change in ("reason", "different", "dependent", "option", "link"):
            with self.subTest(change=change):
                row = deepcopy(self.record)
                q = row["qualifications"][-1]
                if change == "different":
                    q["support"] = "well_supported"
                elif change == "reason":
                    row["reasoning"][-1]["text"] = "Separate offering."
                elif change == "dependent":
                    row["reasoning"][0]["premise_refs"] = [q["id"]]
                elif change == "link":
                    q["targets"].append(dict(record_id="link_a", field="/role"))
                else:
                    q["alternatives"] = dict(options=[])
                before = deepcopy(row)
                with self.assertRaises(ValueError):
                    attachments.repair(row, [["purposes", self.pair]])
                self.assertEqual(row, before)
