"""Bind a native commodity quotation to its separately attested silver item."""
from .storage import decisions_for, digest, encode, require
from .validator import local_index, _witness


def decisions():
    return decisions_for('silver_rates', key='rate')


def signature(doc, row, rate, amount, item, relation, claim, index):
    step = {key: value for key, value in row.items() if key != 'binding'}
    anchors = [index[k] for k in rate['evidence'] + amount['evidence'] + item['designation']]
    note = index[claim['reasoning_ref']] if claim else None
    return digest(encode([doc['source_id'], doc['source_version'], step, rate, amount, item,
                          relation, claim, note, anchors]))


def paired(relation, rate, amount, host):
    written = set(relation['evidence'])
    return (set(rate['evidence']).intersection(amount['evidence']) or
            ((host in relation.get('scope_refs', []) or written.intersection(rate['evidence']))
             and written.intersection(amount['evidence'])))


def repair(record, plan, original):
    doc = record['document']
    require(digest(original) == doc['source_version']['sha256'], 'changed original')
    ix = local_index(record)
    _, lines = _witness(doc, original)
    hosts = {m['id']: e['id'] for e in record['entries']for m in e.get('measurements') or []}
    pending = []
    require(plan and len({row['rate'] for row in plan}) == len(plan), 'empty or duplicate rate')
    for row in plan:
        mid = row['rate']
        m, k, p = [ix[row[key]] for key in ('rate', 'amount', 'population')]
        rel = ix.get(row['link'])
        claim = ix.get(row['claim'])
        require(mid in hosts and k['id'] in hosts and m['function'] == 'rate' and k['function'] == 'amount'
                and m['adopted']['denominator'] == dict(dimension='mass', components={'gin2': '1'}, standard_ref=None)
                and k['subject_ref'] == p['id'] and p['type_id'] == 'silver'
                and (k['adopted'] is None or k['adopted']['dimension'] == 'mass')
                and m['adopted']['population_ref'] == row['prior'] and m['subject_ref'] != p['id'],
                f'{mid}: changed rate or silver amount')
        require(m.get('expression') and k.get('expression') and not m.get('derivation') and not k.get('derivation')
                and not any(mid in (z.get('derivation') or {}).get('input_measurement_ids', [])
                            for e in record['entries'] for z in e.get('measurements') or []),
                f'{mid}: unexpected calculation')
        require(lines[row['source_line'] - 1] == row['source'] and lines[row['silver_line'] - 1] == row['silver'],
                f'{mid}: changed source wording')
        if rel:
            require(rel in record['relations'] and hosts[k['id']] in {rel.get('subject_id'), *rel.get('scope_refs', [])}
                    and paired(rel, m, k, hosts[mid]),
                    f'{mid}: changed valuation relation')
        else:
            require(hosts[mid] == hosts[k['id']], f'{mid}: changed local posting')
        require(row['grounds'].strip() and all(q['support'] == 'well_supported'
                and 'alternatives' not in q for q in record['qualifications']
                if any(t['record_id'] == mid and t['field'] == '/adopted/population_ref'
                       for t in q['targets']) and q is not claim), f'{mid}: disputed endpoint')
        if claim:
            require(row['prior'] is None and claim in record['qualifications']
                    and dict(record_id=mid, field='/adopted/population_ref') in claim['targets']
                    and claim['null_reason'] == 'not_written' and 'alternatives' not in claim,
                    f'{mid}: changed population hold')
        else:
            require(row['prior'] == m['subject_ref'] and all(z not in ix for z in ('q_silver_' + mid, 'reason_silver_' + mid)),
                    f'{mid}: expected commodity endpoint')
        require(signature(doc, row, m, k, p, rel, claim, ix) == row['binding'],
                f'{mid}: changed source or interpretation')
        pending.append((row, m, k, p, claim))
    changes = []
    for row, m, k, p, claim in pending:
        mid = m['id']
        refs = list(dict.fromkeys(m['evidence'] + k['evidence'] + p['designation']))
        if claim:
            claim.pop('null_reason')
            reason = ix[claim['reasoning_ref']]
            reason['evidence_refs'] = list(dict.fromkeys(reason['evidence_refs'] + refs))
            if len(claim['targets']) > 1:
                reason['text'] += ' ' + row['grounds']
            else:
                reason['text'] = row['grounds']
            claim['support'] = 'well_supported'
        else:
            reason = dict(id='reason_silver_' + mid, evidence_refs=refs, premise_refs=[], text=row['grounds'])
            claim = dict(id='q_silver_' + mid, reasoning_ref=reason['id'], support='well_supported',
                       targets=[dict(record_id=mid, field='/adopted/population_ref')])
            record['reasoning'].append(reason)
            record['qualifications'].append(claim)
        claim['impact'] = ['meaning', 'evidence_dependence', 'permitted_use']
        m['adopted']['population_ref'] = p['id']
        changes.append(dict(id=mid, prior=row['prior'], population=p['id'], claim=claim['id'], amount=k['id']))
    return changes
