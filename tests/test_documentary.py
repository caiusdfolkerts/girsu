from copy import deepcopy
from unittest import TestCase

from maintenance import documentary
from maintenance.storage import digest
from maintenance.validator import native


def example(word='kiszib3'):
    raw = f'&P100000 = Test\n1. {word} na-ba-sa6\n2. na-ba-sa6\n'.encode()
    def anchor(key, line, left, right):
        return dict(id=key, spans=[dict(line=line, token_start=left, token_end=right)])
    doc = dict(source_id='P100000', source_version=dict(bytes=len(raw), sha256=digest(raw)),
               evidence=[anchor('phrase', 2, 0, 2), anchor('name', 2, 1, 2), anchor('other', 3, 0, 1)])
    mention = dict(id='m', kind='person', literal='na-ba-sa6', evidence=['name'])
    link = dict(id='p', ref='m', role='document_party', evidence=['phrase'])
    entry = dict(id='e', participants=[link])
    record = dict(document=doc, entries=[entry], mentions=[mention], relations=[], qualifications=[])
    return raw, record


class AttributionTests(TestCase):
    def test_scoped_marker_keeps_existing_stage(self):
        raw, rec = example()
        rec['entries'][0]['participants'][0]['role'] = 'referenced_document_party'
        rec['entries'].append(dict(id='e2', participants=[
            dict(id='p2', ref='m', role='referenced_document_party', evidence=['phrase'])]))
        before = deepcopy(rec)
        self.assertIn('L2', next(documentary.errors(rec, raw)))
        self.assertEqual(len(documentary.attribute(rec, raw)), 1)
        self.assertEqual(before['entries'], rec['entries'])
        rel, = rec['relations']
        self.assertEqual(rel['subject_id'], 'm')
        self.assertEqual(rel['scope_refs'], ['e', 'e2'])
        self.assertEqual(rel['native_label'], 'kiszib3')
        self.assertFalse(list(documentary.errors(rec, raw)))
        self.assertFalse(documentary.attribute(rec, raw))

    def test_qualified_reference_and_marker_evidence(self):
        raw, rec = example('kiszib3#')
        rec['entries'][0]['participants'][0]['evidence'] = ['name']
        targets = [dict(record_id='p', field='/ref'), dict(record_id='e', field='/participants')]
        rec['qualifications'].append(dict(id='q', targets=targets))
        documentary.attribute(rec, raw)
        rel, = rec['relations']
        self.assertEqual(rel['native_label'], 'kiszib3#')
        self.assertEqual(rel['evidence'], ['cue_p', 'name'])
        self.assertEqual(targets[-2:], [dict(record_id=rel['id'], field=path)
                                       for path in ('/scope_refs', '/subject_id')])
        self.assertFalse(list(native.errors(rec, raw)))

    def test_a_participant_array_only_is_not_implicit_permission_to_transfer(self):
        raw, rec = example()
        rec['entries'][0]['participants'].append(dict(id='other_link', ref='other_party',
                                                     role='source', evidence=['other']))
        targets = [dict(record_id='e', field='/participants')]
        rec['qualifications'].append(dict(id='q', targets=targets))
        changes = documentary.attribute(rec, raw)
        with self.assertRaisesRegex(ValueError, 'indirect documentary attribution'):
            documentary.check_dependencies(rec, 'previous', changes)
        targets.append(dict(record_id='other_link', field='/role'))
        with self.assertRaisesRegex(ValueError, 'indirect documentary attribution'):
            documentary.check_dependencies(rec, 'previous', changes)
        targets.append(dict(record_id='p', field='/role'))
        documentary.check_dependencies(rec, 'previous', changes)

    def test_indirect_approval_must_match_prior_and_marker(self):
        from unittest.mock import patch
        raw, rec = example()
        targets = [dict(record_id='e', field='/participants')]
        rec['qualifications'].append(dict(id='q', targets=targets))
        changes = documentary.attribute(rec, raw)
        pairs = [['q', changes[0]['id']]]
        with patch.object(documentary, '_dependencies', return_value={'P100000': ('old', pairs)}):
            documentary.check_dependencies(rec, 'old', changes)
            with self.assertRaisesRegex(ValueError, 'indirect documentary attribution'):
                documentary.check_dependencies(rec, 'new', changes)
            pairs[0][1] = 'other_marker'
            with self.assertRaisesRegex(ValueError, 'indirect documentary attribution'):
                documentary.check_dependencies(rec, 'old', changes)

    def test_entry_phrase_alone_does_not_name_party(self):
        raw, rec = example()
        rel = dict(id='r', subject_id='e', type='unclassified', native_label='kiszib3',
                   evidence=['phrase'], value=dict(code='unclassified', native_term='kiszib3 na-ba-sa6'))
        rec['relations'].append(rel)
        self.assertTrue(list(documentary.errors(rec, raw)))
        change, = documentary.attribute(rec, raw)
        self.assertEqual(change['prior']['subject_id'], 'e')
        self.assertEqual(rel['scope_refs'], ['e'])
        self.assertEqual(rel['subject_id'], 'm')
        self.assertEqual(len(rec['relations']), 1)
        self.assertFalse(documentary.attribute(rec, raw))

    def test_excludes_other_occurrences_compounds_and_roles(self):
        for word in ('e2-kiszib3-ba', 'kiszib3-bi', 'nu-kiszib3'):
            raw, rec = example(word)
            self.assertFalse(documentary.attribute(rec, raw))
        raw, rec = example()
        rec['mentions'][0]['evidence'] = ['other']
        self.assertFalse(documentary.attribute(rec, raw))
        rec['mentions'][0]['evidence'] = ['name']
        rec['entries'][0]['participants'][0].update(role='unclassified', native_label='kiszib3')
        self.assertFalse(documentary.attribute(rec, raw))


class SealPartsTests(TestCase):
    def test_explicit_composite_retains_legend_identity(self):
        _, rec = example()
        doc = rec["document"]
        doc["edition"] = "CDLI Seals 003207 (composite)"
        doc["parts"] = [dict(id="p1", kind="seal", parent_id=None)]
        raw = b"&P100000 = CDLI Seals 003207 (composite) \n@object seal \n"
        self.assertIn("composite_seal_legend", next(documentary.errors(rec, raw)))
        self.assertEqual(documentary.composite(rec, raw)["prior"], "seal")
        self.assertEqual(doc["parts"][0], dict(id="p1", kind="composite_seal_legend", parent_id=None))
        self.assertIsNone(documentary.composite(rec, raw))
        self.assertFalse(list(documentary.errors(rec, raw)))

    def test_unrelated_or_ordinary_seal(self):
        _, rec = example()
        rec["document"]["parts"] = [dict(id="p1", kind="seal", parent_id=None)]
        for label in ("CDLI Seals 003207", "Other edition (composite)"):
            rec["document"]["edition"] = label
            raw = f"&P100000 = {label}\n@object seal\n".encode()
            self.assertIsNone(documentary.composite(rec, raw))
