from copy import deepcopy
import unittest

from maintenance.attachments import redundant_purposes, share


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
