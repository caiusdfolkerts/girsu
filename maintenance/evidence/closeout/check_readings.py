"""Rebind the separate source and amendment checks to two verified checkouts."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
INSPECTIONS = HERE / 'inspections'
CONTROLS = HERE / 'controls.jsonl'
POPULATION = '11aff948714fa58f4df530732cd346df25a0d2a2a80caf543293ed8bd32da3a5'
EVIDENCE = '1ab2238c829ba4b54b780f6285c1b8d0a47cfa94d5c3d0604733c8f72dd75876'
FRESH = '5b6708d8ea8e30025d19b51a6f4fe79aca8061eaa34a8db0433b74d56943e8ed'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoint', type=Path, help='checkout of e000b36')
    parser.add_argument('release', type=Path)
    args = parser.parse_args()
    base, release = args.checkpoint.resolve(), args.release.resolve()
    sys.path[:0] = [str(release), str(INSPECTIONS)]
    from girsu import Graph
    from discovery import check as discovery
    from outcomes import outcome_checks
    from fresh import fresh_checks
    import challenge_checks

    Graph(base).verify()
    Graph(release).verify()
    discovery.check(base, CONTROLS, release)
    blocks = outcome_checks.check(base, release, HERE / 'outcomes')
    print('Successive readings', json.dumps(blocks, sort_keys=True))
    draw = INSPECTIONS / 'draw.jsonl'
    checks = challenge_checks.check(
        base, release, CONTROLS, 19, json.loads((INSPECTIONS / 'cut.json').read_bytes()),
        INSPECTIONS / 'excluded.txt', draw, INSPECTIONS / 'readings.jsonl',
        INSPECTIONS / 'decisions.jsonl', POPULATION, EVIDENCE,
    )
    print('Amendment inspections', json.dumps(checks, sort_keys=True))
    last = fresh_checks.check(base, release, HERE / 'fresh', CONTROLS, draw, FRESH)
    print('Final draw', json.dumps(last, sort_keys=True))


if __name__ == '__main__':
    main()
