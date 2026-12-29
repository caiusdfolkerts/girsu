"""Recompute the bounded comparison draw from verified checkout ledgers.

Import with the target checkout on sys.path and families.py beside this file.
'cut' maps each changed ID at sampling time to [base, inspected head, ATF].
Omit cut only when the checked candidate is itself the frozen sampling frame.
"""
import csv
import json

from maintenance import consistency, interventions
from maintenance.storage import digest, encode, require, rows
from families import FAMILIES

MANIFEST = '9251881abfcda4ee6765f989a4ed9294cd779333d1af532bb54213b5d9555dd2'
CONTROLS = '30ffd5a38961dfb2ecde44b53d4aeec13fc1c79dfd5a7d26f408c8b890506d60'
ORDER = '41ce93111a1d8cf7a68ba555625a3407ebf03db3a89cf54c69d60a11c32992b2'
SEED = 'girsu-outcomes-e000b367fd3edccefa36da26b50bd276ebc6491f-v1'


def snapshot(base, controls, blocks):
    require(digest((base/'MANIFEST.json').read_bytes()) == MANIFEST, 'expected e000b36')
    require(digest(controls.read_bytes()) == CONTROLS, 'wrong e000b36 controls')
    evidence = base/'maintenance/evidence'
    def read(name):
        with (evidence/'inspections'/(name+'.csv')).open(encoding='utf-8') as stream:
            return {r['source_id'] for r in csv.DictReader(stream)}
    fixed = read('sample') | read('holdout')
    fixed.update(r['source_id'] for r in map(json.loads, (evidence/'interventions.jsonl').read_bytes().splitlines()))
    ctrl = {r['source_id'] for r in map(json.loads, controls.read_bytes().splitlines())}
    omit = fixed | ctrl | read('prior_readings') | read('excluded')
    omit.update(r['source_id'] for r in rows(base, 'reviews'))
    refs = {}
    for src in rows(base, 'sources'):
        sid = src['source_id']
        if not src['current_version_hash']:
            continue
        ledger = src['ledger']
        steps = ledger.get('maintenance', {}).get('steps', [])
        require(sid not in refs, f'{sid} duplicate base')
        refs[sid] = (src['current_version_hash'], ledger['canonical']['original_hash'],
                     consistency.cohort(ledger), len(steps), digest(encode(steps)))
    order = sorted(refs, key=lambda s: consistency.rank(SEED, s))
    require(digest(('\n'.join(order)+'\n').encode()) == ORDER and 0 <= blocks <= len(order)//40,
            'unexpected outcome frame')
    seed = 'girsu-1.2-e000b36-outcome-01'
    discovery = sorted(refs.keys()-omit, key=lambda s: consistency.rank(seed, s))[:40]
    extra = ctrl | set(discovery) | set(order[:40*blocks])
    return refs, fixed | extra, extra, order, discovery


def checked_sources(sources, refs, cut=None):
    """Derive the frame from actual extension steps through the specified inspection."""
    seen = set()
    for src in sources:
        sid = src['source_id']
        if not src['current_version_hash']:
            continue
        require(sid in refs and sid not in seen, f'{sid} unknown or repeated source')
        seen.add(sid)
        parent, atf, cohort, n, prefix = refs[sid]
        ledger = src['ledger']
        steps = ledger.get('maintenance', {}).get('steps', [])
        require(ledger['canonical']['original_hash'] == atf and consistency.cohort(ledger) == cohort
                and digest(encode(steps[:n])) == prefix, f'{sid} changed witness, cohort or history')
        versions = [parent]
        for step in steps[n:]:
            require(step['predecessor'] == versions[-1] and step['version_hash'] not in versions,
                    f'{sid} unlinked extension')
            versions.append(step['version_hash'])
        require(src['current_version_hash'] == versions[-1], f'{sid} wrong release head')
        stop = len(versions)-1
        if cut is not None:
            start, end, witness = cut.get(sid, [parent, parent, atf])
            require(start == parent and witness == atf and end in versions
                    and (sid not in cut or end != parent), f'{sid} missing comparison cut')
            stop = versions.index(end)
        if stop:
            ext = steps[n:n+stop]
            meta = dict(ledger['maintenance'], steps=ext)
            yield dict(src, current_version_hash=versions[stop], ledger=dict(ledger, maintenance=meta))
    require(seen == refs.keys() and (cut is None or cut.keys() <= seen), 'incomplete extension')


def sample(sources, excluded):
    kinds = [k for names in FAMILIES.values() for k in names]
    require(len(kinds) == len(set(kinds)), 'overlapping amendment families')
    groups = interventions.candidates(sources, excluded, FAMILIES)
    require(groups.keys() == FAMILIES.keys(), 'missing family')
    population = [groups[name][sid] for name in sorted(groups) for sid in sorted(groups[name])]
    picked = list(interventions.draw(groups))
    return picked, digest(b''.join(map(encode, population)))


def check(base, release, controls, blocks, cut, excluded_file, draw_file):
    refs, skip, extra, _, _ = snapshot(base, controls, blocks)
    require(excluded_file.read_bytes() == ''.join(s+'\n' for s in sorted(extra)).encode(),
            'changed exclusion set')
    picks, population = sample(checked_sources(rows(release,'sources'), refs, cut), skip)
    require(draw_file.read_bytes() == b''.join(map(encode, picks)), 'changed sample or count')
    return population
