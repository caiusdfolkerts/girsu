"""Rebind local grain captions to reviewed field panels without changing amounts."""
from .storage import decisions_for, digest, encode, require
from .validator import local_index, _witness


def decisions():
    return decisions_for('field_counterparts', key='grain')


def signature(record, step, values):
    doc = record['document']
    return digest(encode([doc['source_id'], doc['source_version'], step, values]))


def repair(record, plan, original):
    doc = record['document']
    require(digest(original) == doc['source_version']['sha256'], 'changed original')
    index = local_index(record)
    literal, _ = _witness(doc, original)
    pending = []
    require(plan and len({step['grain'] for step in plan}) == len(plan),
            'empty or duplicate grain panel')
    for step in plan:
        key, fields, rid, qid = (step[k] for k in ('grain', 'fields', 'relation', 'q'))
        grain = index[key]
        require(grain in record['entries'] and fields and len(set(fields)) == len(fields)
                and key not in fields and all(index[k] in record['entries'] for k in fields),
                f'{key}: changed counterpart')
        anchor = step['anchor']
        require(literal[anchor] == step['label'] and
                any(anchor in item.get('designation', ()) for item in grain['items']),
                f'{key}: changed crop designation')
        basis = [grain, *[index[k] for k in fields]]
        source = [index[k] for k in step['refs']]
        require(all(k in literal for k in step['refs']), f'{key}: changed evidence')
        peers = [r for r in record['relations'] if r.get('subject_id') == key
                 and r.get('scope_refs') and set(fields).intersection(r['scope_refs'])]
        if step['prior']:
            require(len(peers) == 1 and peers[0]['id'] == rid and
                    peers[0]['scope_refs'] == step['prior'] and index[qid] in record['qualifications'],
                    f'{key}: changed relation')
            basis.extend([peers[0], index[qid], index[index[qid]['reasoning_ref']]])
        else:
            require(not peers and rid not in index and qid not in index
                    and 'reason_' + qid not in index, f'{key}: duplicate relation')
        require(signature(record, {k: v for k, v in step.items() if k != 'binding'},
                          [basis, source]) == step['binding'], f'{key}: changed panel')
        pending.append(step)
    changes = []
    for step in pending:
        rid, qid, label = step['relation'], step['q'], step['label']
        if step['prior']:
            index[rid]['scope_refs'] = step['fields']
            reason = index[index[qid]['reasoning_ref']]
            reason['evidence_refs'] = step['refs']
            reason['text'] = step['text']
        else:
            record['relations'].append(dict(id=rid, type='unclassified',
                native_label=label, value=dict(code='unclassified', native_term=label),
                subject_id=step['grain'], scope_refs=step['fields'], evidence=[step['anchor']]))
            record['qualifications'].append(dict(id=qid, support='well_supported',
                impact=['meaning', 'evidence_dependence', 'permitted_use'],
                reasoning_ref='reason_' + qid,
                targets=[dict(record_id=rid, field='/scope_refs')]))
            record['reasoning'].append(dict(id='reason_' + qid, text=step['text'],
                evidence_refs=step['refs'], premise_refs=[]))
        changes.append(dict(id=rid, grain=step['grain'], fields=step['fields']))
    return changes
