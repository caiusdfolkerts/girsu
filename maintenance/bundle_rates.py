"""Source-specific review of written sa and gin2-ta schedules."""
from fractions import Fraction
from .storage import decisions_for, digest, encode, require
from .validator import local_index, _witness


def decisions():
    return decisions_for('bundle_rates', key='rate')


def repair(record, plan, original):
    doc = record['document']
    require(digest(original) == doc['source_version']['sha256'], 'changed original')
    ix = local_index(record)
    literal, _ = _witness(doc, original)
    hosts = {m['id']: e for e in record['entries'] for m in e.get('measurements') or []}
    pending = []
    require(plan and len({row['rate'] for row in plan}) == len(plan), 'empty or duplicate schedule')
    for row in plan:
        count, rate, total, rel, claim = (ix[row[k]] for k in ('count', 'rate', 'total', 'link', 'claim'))
        mid = rate['id']
        keys = [count['id'], mid, total['id']]
        require(all(k in hosts for k in keys) and
                all(x.get('expression') and not x.get('derivation') for x in (count, rate, total)),
                f'{mid}: expected written measurements')
        require(not any(set(keys) & set((e.get('membership') or {}).get('member_measurement_ids') or ())
                        or (e.get('membership') or {}).get('target_measurement_ref') in keys
                        or any(set(keys) & set((m.get('derivation') or {}).get('input_measurement_ids') or ())
                               for m in e.get('measurements') or ())
                        for e in record['entries']), f'{mid}: arithmetic dependency')
        require(rel in record['relations'] and rel.get('subject_id') == hosts[total['id']]['id']
                and {hosts[k]['id'] for k in keys[:2]} == set(rel['scope_refs']),
                f'{mid}: changed result scope')
        ref, result = count['evidence'][0], total['evidence'][0]
        require(rate['evidence'] == [ref] and literal[ref] == row['source'] and literal[result] == row['result'],
                f'{mid}: changed schedule wording')
        n, h = row['bundles'], row['coefficient']
        base, = count['expression']['terms']
        term, = rate['expression']['terms']
        sa, = base['unit_evidence']
        gin, = term['unit_evidence']
        require(literal[sa] == 'sa' and literal[gin] == 'gin2-ta'
                and base['number'] == str(n) and term['number'] == str(h)
                and base['unit'] == 'atf:sa' and term['unit'] == 'atf:gin2-ta',
                f'{mid}: changed bundle or rate signs')
        require(count['function'] == total['function'] == 'amount'
                and count['adopted']['components'] == {'atf:sa': str(n)}
                and total['adopted']['dimension'] == 'capacity'
                and total['adopted']['components'] == row['capacity'] and
                not set(row['capacity']) - {'gur', 'barig'}, f'{mid}: changed schedule figures')
        c = row['capacity']
        require(Fraction(n * h, 60) == 300 * int(c.get('gur', 0)) + 60 * int(c.get('barig', 0)),
                f'{mid}: conditional comparison failed')
        require(claim in record['qualifications'] and claim['targets'] ==
                [dict(record_id=mid, field='/function')],
                f'{mid}: changed assessment')
        value = dict(population_ref=count['subject_ref'],
                     numerator=dict(components={'atf:gin2-ta': str(h)}, dimension='capacity',
                                    standard_ref=None, unit_evidence={'atf:gin2-ta': [gin]}),
                     denominator=dict(components={'atf:sa': '1'}, dimension='count',
                                     standard_ref=None, unit_evidence={'atf:sa': [sa]}))
        require(rate['function'] == 'amount' and rate['adopted']['dimension'] == 'mass'
                and rate['adopted']['components'] == value['numerator']['components']
                and count['adopted']['dimension'] is None and claim['support'] == 'well_supported'
                and rate['subject_ref'] == count['subject_ref'], f'{mid}: changed denomination')
        hold = ix[row['hold']]
        require(hold['targets'] == [dict(record_id=count['id'], field='/adopted/dimension')]
                and hold['support'] == 'unresolved' and 'alternatives' not in hold,
                f'{mid}: changed bundle hold')
        premises = [ix[key] for key in row['premises']]
        require(len(premises) == 2 and all(q in record['qualifications'] and q['support'] == 'well_supported'
                and 'alternatives' not in q for q in premises)
                and dict(record_id=count['id'], field='/adopted') in premises[0]['targets']
                and dict(record_id=rel['id'], field='/scope_refs') in premises[1]['targets'],
                f'{mid}: changed local premises')
        bound = [doc['source_id'], doc['source_version'], row.copy(), count, rate, total, rel, claim,
                 ix[claim['reasoning_ref']], hold, ix[hold['reasoning_ref']], premises, ix[ref], ix[result], ix[sa], ix[gin]]
        signature = bound[2].pop('binding')
        require(digest(encode(bound)) == signature, f'{mid}: changed source or interpretation')
        pending.append((row, count, rate, claim, value, [ref, result]))
    changes = []
    for row, count, rate, claim, value, refs in pending:
        mid = rate['id']
        hold = ix[row['hold']]
        hold.pop('null_reason')
        hold['support'] = 'well_supported'
        count['adopted']['dimension'] = 'count'
        ix[hold['reasoning_ref']].update(evidence_refs=refs,
            text='The written sa counts bundles in the local schedule. The accompanying gin2-ta is per bundle and the following sag figure records its own capacity. Retain the supplied or damaged numeral marks and keep the count separate from the capacity.')
        rate.update(function='rate', adopted=value)
        claim.update(support='well_supported', impact=['meaning', 'evidence_dependence', 'permitted_use'],
                     targets=[dict(record_id=mid, field='/function'), dict(record_id=mid, field='/adopted')])
        ix[claim['reasoning_ref']].update(evidence_refs=refs, premise_refs=row['premises'], text=row['grounds'])
        changes.append(dict(id=mid, population=count['subject_ref'], claim=claim['id'], count=count['id'],
                            result=row['total'], link=row['link']))
    return changes
