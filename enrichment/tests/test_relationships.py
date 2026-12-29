"""Checks on direction, ambiguity, component roles and actual source projections."""
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from enrichment import Catalogue
from enrichment.acquire import cdli, ebl
from enrichment.acquire.documentary import records
from enrichment.build import build
from enrichment.common import ROOT, read, write
from enrichment.display import relation_detail
from enrichment.relationships import relationships, unidentified_seal_links, verify_remark_targets


def edge(origin, kind, target, eid, status='asserted', scope='record', **item):
    return dict(source_id=origin, source='cdli', target=target, target_p=target, kind=kind,
                evidence_id=eid, position=0, status=status, scope=scope,
                data=dict(kind=kind, target=target, **item))


def project(pid, *rows, **record):
    relations = [dict(r, direction='out' if pid == r['source_id'] else 'in') for r in rows]
    return relationships(dict(source_id=pid, relations=relations, **record))


class TestRelationships(unittest.TestCase):
    def test_another_copy_preserves_report_direction_without_assigning_roles(self):
        source, other = 'P203822', 'P128318'
        item, = (i for r in read(ROOT / 'evidence' / 'bdtns_remarks.jsonl.gz')
                 if r['source_id'] == source for i in r['relations']
                 if i['kind'] == 'ancient_copy' and i['target'] == 'bdtns:034602')
        row = dict(edge(source, item['kind'], item['target'], 1, item['status']),
                   source='bdtns_remarks', target_p=other, data=item)
        duplicate = edge(other, 'duplicate', source, 2)
        for owner, target, direction in [(source, other, 'out'), (other, source, 'in')]:
            comparison, distinct = project(owner, row, duplicate)
            self.assertEqual(distinct['kind'], 'duplicate')
            self.assertEqual((comparison['kind'], comparison['target'], comparison['direction']),
                             ('copy_comparison', target, direction))
            obs, = comparison['observations']
            self.assertEqual((obs['kind'], obs['cited_target'], obs['target_designation']),
                             ('ancient_copy', 'bdtns:034602', 'Rochester 214'))
            self.assertNotIn('role', obs)
            self.assertEqual(list(relation_detail(comparison)), ['orientation unspecified'])

        model = 'P142796'
        a = dict(edge(source, 'ancient_copy', model, 3, 'candidate', role='copy'), source='bdtns_remarks')
        b = dict(edge(model, 'ancient_copy', source, 4, 'candidate', role='original'), source='bdtns_remarks')
        for pid, direction in [(source, 'out'), (model, 'in')]:
            directed, = project(pid, a, b)
            self.assertEqual((directed['kind'], directed['direction'], directed['status'], directed['evidence']),
                             ('ancient_copy_of', direction, 'candidate', [3, 4]))
            self.assertFalse(list(relation_detail(directed)))

    def test_competing_publication_number_retains_both_source_scopes(self):
        rows = []
        for r in read(ROOT / 'evidence' / 'paris_collections.jsonl.gz'):
            if r['source_id'] in ('P218035', 'P275228'):
                item, = r['relations']
                rows.append(dict(edge(r['source_id'], item['kind'], item['target'], len(rows) + 1,
                                      item['status'], r['details']['scope']), source='paris_collections', data=item))
        for owner, target in [('P218035', 'P275228'), ('P275228', 'P218035')]:
            pair, = project(owner, *rows)
            self.assertEqual((pair['kind'], pair['target'], pair['status'], pair['direction'], pair['scope']),
                             ('competing_publication_number', target, 'candidate', 'both', 'edition'))
            self.assertEqual(pair['evidence'], [1, 2])
            self.assertEqual({o.get('scope', pair['scope']) for o in pair['observations']},
                             {'edition', 'collection'})
        a, b = sorted(rows, key=lambda r: r['source_id'])
        for other in (dict(b, status='asserted'), dict(b, scope='historical'),
                      dict(b, data=dict(b['data'], scope='group')), dict(b, source='other')):
            self.assertEqual(len(project('P218035', a, other)), 2)

    def test_carrier_note_remains_visible_on_the_seal(self):
        row = edge('P202931', 'impression_of', 'P457704', 7, 'candidate',
                   symbol='S004994', link_id=726738, carrier_seal_information='or S005840')
        reverse, = project('P457704', row)
        self.assertEqual(list(relation_detail(reverse)), ['CDLI carrier note · or S005840'])

    def test_carrier_note_qualifies_both_observations_of_a_seal(self):
        pair = {('seals', 'P202931', 'P457704', 'S004994', 726738),
                ('impressions', 'P457704', 'P202931', 'S004994', 726738)}
        for note, expected in [
                ('or S005840', 'candidate'), ('uncertain', 'candidate'),
                ('? only potential if envelope', 'candidate'),
                ('Pomponio suggests S001907', 'candidate'),
                ('Suter, Fs Beckman 312, suggests seal is S003076', 'candidate'),
                ('seal ID uncertain', 'candidate'), ('S004874 ?', 'candidate'),
                ('Drehem seal?', 'confirmed'), ('cf. S000043, S006004', 'confirmed'),
                ('Formatting of seal legend ?', 'confirmed'),
                ('listed under Mayr, SITU 0304 ?', 'confirmed')]:
            with self.subTest(note=note):
                link = dict(id=726738, seal_no='S004994')
                carrier = dict(id=202931, seal_information=note)
                seal = dict(id=457704, seal_information='seal ID uncertain')
                for row in [dict(carrier, seals=[dict(link, seal=seal)]),
                            dict(seal, impressions=[dict(link, impression=carrier)])]:
                    issues = []
                    (item,), _ = cdli.connections(row, pair, set(), issues)
                    self.assertEqual((item['status'], item['carrier_seal_information'],
                                      item['symbol'], item['reciprocal']), (expected, note, 'S004994', True))
                    self.assertEqual([x['link_id'] for x in issues],
                                     [726738] if expected == 'candidate' else [])

    def test_incoming_ebl_member_needs_no_source_dossier(self):
        envelope, tablet = 'P134298', 'P543834'
        case = dict(museumNumber='LB.270', isEnvelope=True, isChecked=True)
        body = dict(museumNumber='LB.414', isEnvelope=False, isChecked=True)
        links = {'LB.270': [envelope], 'LB.414': [tablet]}
        for checked in [True, False]:
            case['isChecked'] = checked
            rows = []
            for i, member in enumerate((case, body)):
                fragment = dict(museumNumber=member['museumNumber'], joins=[[case], [body]])
                item, = ebl.joins(fragment, links)
                origin, = links[item['ebl_number']]
                row = edge(origin, item['kind'], item['target'], i, item['status'])
                rows.append(dict(row, source='ebl', data=item))
            for owner, target, direction in [(tablet, envelope, 'in'), (envelope, tablet, 'out')]:
                observed, = project(owner, *rows)
                self.assertEqual((observed['kind'], observed['target'], observed['direction']),
                                 ('envelope_of', target, direction))
                self.assertEqual(observed['status'], 'asserted' if checked else 'candidate')
                self.assertEqual([o['ebl_number'] for o in observed['observations']], list(links))

    def test_named_museum_part_inside_one_entry_has_two_endpoints(self):
        row = edge('P100306', 'case_of', 'P100306', 1,
                   origin_bm="14861,a", target_bm="14861")
        row["source"] = "bm"
        rel, = project('P100306', row)
        self.assertEqual((rel["direction"], rel["kind"], rel["origin"], rel["target"]),
                         ("within", "envelope_of", "BM 14861,a", "BM 14861"))

    def test_seal_event_and_history(self):
        carrier, seal = 'P104976', 'P455786'
        a = edge(carrier, 'impression_of', seal, 12, 'candidate', symbol='S003076a', link_id=27740)
        b = edge(seal, 'impressed_on', carrier, 28, 'candidate', symbol='S003076a', link_id=27740)
        old = edge(carrier, 'impression_of', seal, 30, scope='historical', symbol='S003076a')
        rows = [a, b, old]
        before = deepcopy(rows)
        active, history = project(carrier, *rows)
        reverse, = project(seal, b, a)
        self.assertEqual((active['kind'], active['direction'], active['target']),
                         ('impression_of', 'out', seal))
        self.assertEqual((reverse['direction'], reverse['target'], reverse['symbol']),
                         ('in', carrier, 'S003076a'))
        self.assertEqual(active['evidence'], [12, 28])
        self.assertEqual((active['status'], history['scope']), ('candidate', 'historical'))
        self.assertEqual(rows, before)
        second = edge(carrier, 'impression_of', seal, 32, 'candidate', symbol='S003076a', link_id=3)
        self.assertEqual(len(project(carrier, a, b, second)), 2)

    def test_placeholder_is_no_edge(self):
        record = dict(evidence=[dict(dataset='cdli', id=4,
                      data=dict(details=dict(unidentified_seal_links=[8, 3])))])
        self.assertEqual([x['link_id'] for x in unidentified_seal_links(record)], [3, 8])
        self.assertEqual(relationships(record), [])
        with self.assertRaises(ValueError):
            project('P112980', edge('P112980', 'impression_of', 'P533185', 1))

    def test_dummy_composite_preserves_pointer_only(self):
        pid = 'P389383'
        row = dict(edge(pid, 'witness_of', 'P546835', 7, symbol='needed', link_id=449256),
                   target_p=None)
        row['data']['status'] = 'asserted'
        for indexed_status in ('asserted', 'unresolved'):
            item, = project(pid, dict(row, status=indexed_status))
            self.assertEqual((item['kind'], item['category'], item['status'], item['target']),
                             ('unidentified_composite', 'composite', 'unresolved', 'P546835'))
            self.assertNotIn('symbol', item)
            self.assertEqual(item['link_id'], 449256)
            obs, = item['observations']
            self.assertEqual((obs['kind'], obs['raw_symbol'], obs['status']),
                             ('witness_of', 'needed', 'asserted'))

    def test_seal_symbol_preserves_source_spacing(self):
        pid = 'P127907'
        raw = edge(pid, 'impression_of', 'P455908', 7, symbol='S003198 ', link_id=73134)
        item, = project(pid, raw)
        self.assertEqual(item['symbol'], 'S003198')
        self.assertEqual(item['observations'][0]['raw_symbol'], 'S003198 ')
        self.assertEqual(raw['data']['symbol'], 'S003198 ')

    def test_competing_joins_rejections_and_comparisons(self):
        p, a, b = 'P133571', 'P110763', 'P110891'
        links = project(p, edge(p, 'possible_join', a, 11, 'candidate', competing_partner=b),
                        edge(a, 'possible_join', p, 12, 'candidate', competing_partner=b),
                        edge(b, 'possible_join', p, 13, 'candidate', competing_partner=a),
                        edge(p, 'rejected_envelope', a, 20), edge(a, 'compared_with', p, 21))
        self.assertEqual([item['category'] for item in links], ['comparison', 'join', 'join', 'rejection'])
        self.assertEqual([item['status'] for item in links[1:3]], ['candidate', 'candidate'])
        self.assertEqual(links[1]['direction'], 'both')
        self.assertEqual(links[1]['observations'][0]['competing_partner'], b)

    def test_envelope_members_in_a_combined_record(self):
        pid = 'P134380'
        a, b = 'HS.1068.A', 'HS.1068.B'
        groups = [[dict(number=a, envelope=False)], [dict(number=b, envelope=True)]]
        evidence = [dict(id=11, dataset='ebl', data=dict(details={n: dict(join_groups=groups) for n in (a,b)}))]
        keys = [dict(scheme='ebl', value=n, evidence_id=11, status='confirmed') for n in (a,b)]
        rows = [dict(edge(pid, k, pid, 11, 'confirmed', ebl_number=n, target_ebl_number=t),
                     source='ebl', position=i)
                for i, (n, t, k) in enumerate([(a,b,'envelope'), (b,a,'join')])]
        pair, = project(pid, *rows, evidence=evidence, identifiers=keys)
        self.assertEqual((pair['kind'], pair['direction'], pair['origin'], pair['target']),
                         ('envelope_of', 'within', 'ebl:'+b, 'ebl:'+a))
        self.assertEqual(len(pair['observations']), 2)
        keys[0]['status'] = 'candidate'
        uncertain, = project(pid, rows[1], evidence=evidence, identifiers=keys)
        self.assertEqual(uncertain['status'], 'candidate')

    def test_unoriented_envelope_is_one_proposal(self):
        a, b = 'P128378', 'P132262'
        forward = edge(a, 'envelope', b, 7, 'candidate', orientation='unspecified')
        reverse = edge(b, 'envelope', a, 8, 'candidate', orientation='unspecified')
        for pid in (a, b):
            pair, = project(pid, forward, reverse)
            self.assertEqual((pair['kind'], pair['direction'], pair['status']),
                             ('envelope', 'both', 'candidate'))
            self.assertEqual(pair['evidence'], [7, 8])
            self.assertTrue(all(o['orientation'] == 'unspecified' for o in pair['observations']))
        oriented, = project(a, edge(a, 'envelope', b, 7, role='tablet'),
                            edge(b, 'envelope', a, 8, role='envelope'))
        self.assertEqual((oriented['kind'], oriented['direction']), ('envelope_of', 'in'))

    def test_edition_envelope_requires_exact_two_part_heading(self):
        for pid, title, source, target, role, status in [
                ('P131133', 'SAT 1, 023 & 024', 'SAT 1 23', 'SAT 1 24', 'tablet', 'asserted'),
                ('P131429', 'SAT 1, 321 & 322', 'SAT 1 322', 'SAT 1 321', 'tablet', 'candidate'),
                ('P361861', 'Nisaba 33, 829 & 830', 'Nisaba 33 830', 'Nisaba 33 829', 'envelope', 'asserted')]:
            row = dict(edge(pid, 'envelope', target, 7, status, role=role, source_designation=source,
                            target_scheme='edition'), source='bdtns_remarks', target_p=None)
            alias = dict(source='cdli', value=title, field='designation', scope='record',
                         status='confirmed', evidence_id=2)
            pair, = project(pid, row, designation=title, aliases=[alias])
            self.assertEqual((pair['kind'], pair['direction'], pair['scope'], pair['target_scheme']),
                             ('envelope_of', 'within', 'component', 'edition'))
            expected = (target, source) if role == 'tablet' else (source, target)
            self.assertEqual((pair['origin'], pair['target']), expected)
            self.assertEqual((pair['status'], pair['evidence']), (status, [2, 7]))
            for other, heading in [(dict(row, target_p='P000001'), alias),
                                   (row, dict(alias, status='candidate')),
                                   (row, dict(alias, value=title + ' & 900')),
                                   (row, dict(alias, value='Other, ' + title.partition(', ')[2])),
                                   (dict(row, data=dict(row['data'], source_designation=None)), alias)]:
                external, = project(pid, other, designation=heading['value'], aliases=[heading])
                self.assertNotEqual(external['direction'], 'within')

    def test_join_credits_stay_on_their_members(self):
        pid, a, b = 'P142607', 'BM.28004', 'BM.23622'
        members = [dict(number=a, joined_by='Maekawa', date='20/08/1984'),
                   dict(number=b, joined_by='Second member', date='1/2/2000')]
        evidence = [dict(id=11, dataset='ebl', data=dict(details={a: dict(join_groups=[members])}))]
        row = dict(edge(pid, 'join', pid, 11, ebl_number=a, target_ebl_number=b,
                        joined_by='Second member', date='1/2/2000'), source='ebl')
        pair, = project(pid, row, evidence=evidence)
        self.assertEqual((pair['origin'], pair['target']), ('ebl:' + b, 'ebl:' + a))
        obs, = pair['observations']
        self.assertEqual((obs['ebl_number'], obs['source_joined_by'], obs['source_join_date']),
                         (a, 'Maekawa', '20/08/1984'))
        self.assertEqual((obs['target_ebl_number'], obs['joined_by'], obs['date']),
                         (b, 'Second member', '1/2/2000'))

    def test_glued_components_require_exact_reciprocal_evidence(self):
        pid, a, b = 'P248978', 'Bod. A 022a', 'Bod. A 022b'
        evidence = [dict(id=i, dataset='bdtns_remarks', data=dict(details=dict(bdtns=n)))
                    for i, n in [(7, '157939'), (8, '197185')]]
        first = dict(edge(pid, 'glued_to', 'bdtns:197185', 7, source_inventory=a, target_inventory=b),
                     source='bdtns_remarks', target_p=None)
        second = dict(edge(pid, 'glued_to', 'bdtns:157939', 8, source_inventory=b, target_inventory=a),
                      source='bdtns_remarks', target_p=pid, resolution_evidence_id=6)
        pair, = project(pid, first, second, evidence=evidence)
        self.assertEqual((pair['direction'], pair['scope'], pair['origin'], pair['target']),
                         ('within', 'component', 'bdtns:157939', 'bdtns:197185'))
        self.assertEqual(pair['evidence'], [6, 7, 8])
        self.assertEqual([o['source_bdtns'] for o in pair['observations']], ['157939', '197185'])
        self.assertIsNone(first['target_p'])
        for other in (dict(second, target_p=None), dict(second, status='candidate'),
                      dict(second, data=dict(second['data'], target_inventory=b))):
            self.assertEqual(len(project(pid, first, other, evidence=evidence)), 2)

    def test_projections_replay(self):
        directory = ROOT / 'evidence'
        expected = list(read(directory / 'documentary.jsonl.gz'))
        self.assertEqual(expected, list(records(directory)))
        examples = {r['source_id']: r['relations'] for r in expected}
        self.assertEqual(examples['P361796'][0]['target'], 'epsd2/admin/ur3/P517953')
        self.assertEqual({r['status'] for r in examples['P361861']}, {'candidate'})
        self.assertEqual(examples['P108814'][0]['kind'], 'cited_comparison')
        self.assertTrue(all(not link['identity_merge'] for r in expected for link in r['relations']))


class TestLiteralTargets(unittest.TestCase):
    def test_exact_authorities_and_vetoes(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            db = directory / 'db.sqlite3'
            p, q, rival = 'P000001', 'P000002', 'P000003'

            def put(name, rows):
                write(directory / (name + '.jsonl.gz'),
                      (dict(source=name, status='confirmed', **row) for row in rows))

            (directory / 'collections.json').write_text('{}')
            (directory / 'girsu.json').write_text('{"catalogue_size":3}')
            put('girsu', [dict(source_id=x, details=dict(partition='catalogue')) for x in (p,q,rival)])
            put('cdli', [dict(source_id=p, details=dict(snapshot='base'), relations=[
                             dict(kind='witness_of', target=q, symbol='Q000123', link_id=27),
                             dict(kind='impression_of', target=rival, symbol='S003198 ', link_id=73134),
                             dict(kind='witness_of', target='P546835', symbol='needed',
                                  status='asserted', link_id=449256)]),
                         dict(source_id=q, details=dict(snapshot='base'), designation='UNT 021B',
                              object=dict(museum_no='BM 015172'), identifiers=[
                                  dict(scheme='cdli_composite', value='Q000123', status='asserted')]),
                         dict(source_id=rival, details=dict(snapshot='base'), designation='Conflicting 06')])
            put('oracc', [dict(source_id=p, relations=[
                dict(kind='listed_exemplar', target='Q000123', status='candidate')])])
            put('bdtns', [dict(source_id=q, details=dict(linked_p_ids=[q]),
                               identifiers=[dict(scheme='bdtns', value='000002')],
                               publications=[dict(type=t, designation=d) for t,d in [
                                   ('edition','TCTI 1 00912'), ('study','Study 3'),
                                   ('edition','Conflicting 6'), ('edition','Ambiguous 6')]])])
            targets = ['TCTI 1 00912', 'TCTI 1 912', 'Study 3', 'Conflicting 6', 'Ambiguous 6']
            put('bdtns_remarks', [dict(source_id=p, relations=[
                *[dict(kind='text_parallel', target=t, target_scheme='edition') for t in targets],
                dict(kind='duplicate', target='UNT 021B', target_inventory='BM 015172',
                     target_scheme='edition', possible_cast=True)])])
            put('other', [dict(source_id=rival, relations=[
                dict(kind='comparison', target='Ambiguous 6', target_scheme='inventory')])])
            build(db, directory)
            with Catalogue(db) as cat:
                self.assertEqual(verify_remark_targets(cat.db), 2)
                self.assertEqual({r['kind'] for r in cat.related('Q000123')},
                                 {'witness_of', 'listed_exemplar'})
                seal, = cat.related(' s003198 ')
                self.assertEqual(seal['data']['symbol'], 'S003198 ')
                dummy, = cat.related('P546835')
                self.assertEqual((dummy['status'], dummy['data']['status']), ('unresolved', 'asserted'))
                claims = relationships(cat.get(q))
                exemplar, = [x for x in claims if x['kind'] == 'listed_exemplar']
                self.assertEqual((exemplar['target'], exemplar['symbol'], exemplar['status']),
                                 (p, 'Q000123', 'candidate'))
                links = [x for x in claims if x['category'] != 'composite']
                self.assertEqual({x['kind'] for x in links}, {'text_parallel', 'duplicate'})
                self.assertEqual({x['target'] for x in links}, {p})
                self.assertTrue(all(x['direction'] == 'in' and len(x['evidence']) == 2 for x in links))
                self.assertTrue(links[0]['observations'][0]['possible_cast'])
            with sqlite3.connect(db) as mutable:
                mutable.execute("DELETE FROM resolved_target WHERE target='UNT 021B'")
                with self.assertRaises(ValueError):
                    verify_remark_targets(mutable)
            mutable.close()
