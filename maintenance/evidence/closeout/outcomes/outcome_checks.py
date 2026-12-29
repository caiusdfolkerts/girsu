"""Rebind source-first outcomes after both release trees pass their own full checks."""
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from girsu import Graph
from maintenance import amendments, defaults, review, selection, validator
from maintenance.storage import canonical, digest, encode, require, rows

BASE = "9251881abfcda4ee6765f989a4ed9294cd779333d1af532bb54213b5d9555dd2"
SEED = "girsu-outcomes-e000b367fd3edccefa36da26b50bd276ebc6491f-v1"
PREFIX = "e529b1d5887e50713d9499f325ee1ae7a9931fe1472459f2acf8b075ae8077fb"
ORDER = "41ce93111a1d8cf7a68ba555625a3407ebf03db3a89cf54c69d60a11c32992b2"
FINDINGS = "086d2a93cf6d2f22d00439af96f051fa54680832d800674cc01a2d6f055ab62f"
SIGNS = "74ccf2cd164ea578745d673dc255f52c862d9c7cbc8efe6f7aff01ffe19271b9"
COUNT = 19
EXPECTED = "3878cbe93aebd546203bdcd3ce6cb6d74841e2849bcc8d7c77aee1c2de2946e3"
REPORT = "5bd9e68f7da1df8620e89b81014e89d1753201e9b4a142facec6af7ad287a2fe"
FILES = ("resolved", "blocks", "selected_steps", "earlier_findings", "prior_drafts")
DRAW = "draw position source_id version_hash original_hash".split()
INITIAL = DRAW + "lines pointers assessment check note reader expectation".split()
FINAL = INITIAL + "decision category adjudication successor effective_hash".split()
VOTE = "source_id version_hash verdict checks assessment findings".split()


def fields(row, keys):
    return {k: row[k] for k in keys}


def checksum(folder):
    return digest(encode({k: digest((folder / (k + ".jsonl")).read_bytes()) for k in FILES}))


def frame(base, count):
    require(digest((base / "MANIFEST.json").read_bytes()) == BASE, "wrong e000b36 reference")
    refs = {}
    for src in rows(base, "sources"):
        sid = src["source_id"]
        if src["current_version_hash"]:
            ledger = src["ledger"]
            old = ledger.get("maintenance", {}).get("steps", [])
            require(sid not in refs, "repeated source")
            refs[sid] = (src["current_version_hash"], ledger["canonical"]["original_hash"],
                         len(old), digest(encode(old)))
    order = sorted(refs, key=lambda s: digest(f"{SEED}|{s}".encode()))
    require(len(order) == 18747 and type(count) is int and 0 < 40 * count <= len(order),
            "unexpected outcome population or block count")
    for ids, expected in ((order[:80], PREFIX), (order, ORDER)):
        require(digest(("\n".join(ids) + "\n").encode()) == expected, "changed outcome order")
    return {s: refs[s] for s in order[:40 * count]}


def seal(number, notes, packets):
    dispositions = [[n[k] for k in ("source_id", "decision", "category", "adjudication")]
                    for n in notes if n["category"]]
    return dict(block=number, draw=digest(encode([fields(n, DRAW) for n in notes])),
                packets=digest(encode(packets)), readings=digest(encode([fields(n, INITIAL) for n in notes])),
                dispositions=digest(encode(sorted(dispositions))), resolved=digest(encode(notes)))


class Check:
    def __init__(self, base, graph, folder, count):
        self.graph = graph
        self.refs = frame(base, count)
        self.votes = defaultdict(list)
        self.old = defaultdict(set)
        for r in rows(base, "reviews"):
            if r["source_id"] in self.refs:
                self.old[r["source_id"]].add(review.actor(r["reviewer"]))
        for r in graph.rows("reviews"):
            if r["source_id"] in self.refs:
                self.votes[r["version_hash"]].append(r)

        def read(name):
            return [canonical(line) for line in (folder / (name + ".jsonl")).read_bytes().splitlines(True)]

        self.notes, self.blocks = read("resolved"), read("blocks")
        require(len(self.blocks) == count and len(self.notes) == count * 40, "incomplete blocks")
        self.archive, self.earlier, self.drafts = {}, {}, defaultdict(dict)
        for step in read("selected_steps"):
            v = step["version"]
            require(set(step) == {"version", "source_id", "predecessor", "decisions"}
                    and v not in self.archive, "invalid or repeated historical step")
            self.archive[v] = step
        require(digest((folder / "earlier_findings.jsonl").read_bytes()) == FINDINGS,
                "changed earlier findings")
        for version, sid, findings in read("earlier_findings"):
            require(findings and version in self.archive and version not in self.earlier,
                    "unbound historical finding")
            self.earlier[version] = (sid, findings)
        require(digest((folder / "earlier_signs.jsonl").read_bytes()) == SIGNS,
                "changed historical unit diagnostics")
        self.signs = {v: (sid, issues) for v, sid, issues in read("earlier_signs")}
        require(self.signs.keys() <= self.archive.keys(), "unbound historical unit diagnostics")
        for sid, v, author, votes_hash in read("prior_drafts"):
            require(sid in self.refs and v not in self.drafts[sid], "unbound draft")
            self.drafts[sid][v] = (author, votes_hash)
        self.used, self.functions, self.overlap = set(), {}, []
        self.transitions, self.heads = [], []
        for plan in amendments.plans().values():
            for kind, (fn, _) in plan.items():
                require(self.functions.setdefault(kind, fn) == fn, "conflicting replay functions")

    def reviewed(self, sid, v, raw, original, author, votes_hash=None):
        votes = sorted(self.votes[v], key=lambda x: x["reviewer"])
        require(votes and len({review.actor(d["reviewer"]) for d in votes}) == len(votes),
                f"{sid} missing or repeated draft decision")
        submitted = []
        for vote in votes:
            who, payload = vote["reviewer"], fields(vote, VOTE)
            require(review.assessed(vote) and (votes_hash is None or vote["verdict"] == "sound")
                    and vote["source_id"] == sid
                    and (author is None or review.actor(who) != review.actor(author))
                    and encode(review.fresh(who, payload, raw, original)) == encode(vote),
                    f"{sid} incorrect draft decision")
            submitted.append([who, payload])
        if votes_hash is not None:
            require(votes_hash == digest(encode(submitted)), f"{sid} changed earlier votes")

    def fetch(self, sid, v, chain, atf, trail=()):
        require(v not in trail, f"{sid} recursive history")
        lookup = self.graph.resolve_record_pointer(v, source_id=sid, include_history=True)
        if v in self.archive:
            step = self.archive[v]
            require(lookup["target"] is None and step["source_id"] == sid, f"{sid} wrong archive")
            prior = self.fetch(sid, step["predecessor"], chain, atf, (*trail, v))
            actions = {k: (self.functions[k], plan) for k, plan in step["decisions"]}
            require(actions and len(actions) == len(step["decisions"]), f"{sid} duplicate action")
            with patch.object(amendments, "plans", return_value={(sid, step["predecessor"]): actions}):
                new = amendments.successor(encode(prior), atf)
            require(new and digest(new[0]) == v, f"{sid} superseded step mismatch")
            obj = canonical(new[0])
            witnesses = {(d["source_id"], d["source_version"]["sha256"]):
                         self.graph._source_original(dict(document=d))
                         for d in obj.get("supporting_sources", [])}
            require(not validator.validate(obj, atf, predecessor=encode(prior), witnesses=witnesses),
                    f"{sid} invalid working step")
            issues = list(selection.publication.errors(obj, atf))
            # Keep the original adjudication separate from later citation checks.
            signs = [x for x in issues if ": cite the written unit at line " in x]
            require(self.signs.get(v, (sid, [])) == (sid, signs), f"{sid} historical unit diagnostics")
            old = [x for x in issues if x not in signs]
            require(self.earlier.get(v, (sid, [])) == (sid, old), f"{sid} changed prior diagnostics")
            self.used.add(v)
        else:
            require(lookup["target"] and (v in chain or v in self.drafts[sid]),
                    f"{sid} outside the release history and reviewed drafts")
            obj = lookup["value"]
            if v in chain and chain[v] and chain[v]["kind"] == "research":
                self.reviewed(sid, v, encode(obj), atf, chain[v]["author"])
        review.bindings(sid, v, encode(obj), atf)
        return obj

    def context(self, sid):
        start, witness, n, prefix = self.refs[sid]
        src = self.graph.source(sid)
        steps = src["ledger"].get("maintenance", {}).get("steps", [])
        require(src["source_id"] == sid and digest(encode(steps[:n])) == prefix, f"{sid} old ledger")
        chain = {start: None}
        last = start
        for step in steps[n:]:
            require(step["predecessor"] == last and step["version_hash"] not in chain,
                    f"{sid} broken extension")
            last = step["version_hash"]
            chain[last] = step
        head = self.graph.record_envelope(sid)
        require(head["current"] is True and head["source_id"] == sid
                and head["version_hash"] == src["current_version_hash"] == src["ledger"]["canonical"]["current_hash"] == last
                and head["original_hash"] == src["ledger"]["canonical"]["original_hash"] == witness,
                f"{sid} final selection")
        raw = head["record_json"].encode()
        atf = self.graph._source_original(canonical(raw))
        require(digest(atf) == witness, f"{sid} current witness")
        review.bindings(sid, last, raw, atf)
        selection.check_publication(head, atf)
        for v, (author, votes_hash) in self.drafts[sid].items():
            require(v not in chain and v not in self.archive, f"{sid} draft in selected chain")
            obj = self.fetch(sid, v, chain, atf)
            require(obj["document"]["supersedes"]["sha256"] == start, f"{sid} wrong draft parent")
            self.reviewed(sid, v, encode(obj), atf, author, votes_hash)
        return chain, atf, steps

    def reading(self, pos, sid, note, chain, atf):
        require(type(note["position"]) is int and note["position"] == pos and note["source_id"] == sid
                and note["draw"] == "holdout", f"{sid} wrong position")
        require(note["original_hash"] == digest(atf), f"{sid} wrong witness")
        obj = self.fetch(sid, note["version_hash"], chain, atf)
        review.actor(note["reader"])
        review.span_lines(note["lines"], len(atf.decode().splitlines()))
        require(note["assessment"] in {"supported", "qualified", "divergent", "defect", "unresolved"}
                and all(note[k].strip() for k in ("expectation", "check", "note"))
                and isinstance(note["pointers"], list) and note["pointers"], f"{sid} incomplete reading")
        for path in note["pointers"]:
            review._check_path(obj, path)
        row = selection.envelope(encode(obj), number=1)
        projected = defaults.materialize(row, atf)["record"]
        if note["version_hash"] == next(reversed(chain)):
            require(encode(projected) == encode(self.graph.record(sid)), f"{sid} current default")
        packet = [note["version_hash"], atf.decode(), obj, projected if projected != obj else None]
        return digest(encode(packet)), digest(encode(projected))

    def outcome(self, pos, sid, note, totals):
        require(set(note) == set(FINAL), f"{sid} incorrect fields")
        chain, atf, steps = self.context(sid)
        self.heads.append([sid, next(reversed(chain))])
        packet, effective = self.reading(pos, sid, note, chain, atf)
        require(effective == note["effective_hash"], f"{sid} wrong inspected default")
        v, result, target = note["version_hash"], note["decision"], note["successor"]
        require(result in {"retain", "minor", "substantive"} and note["adjudication"].strip()
                and (result != "substantive" or target) and (note["category"].strip() or
                result == "retain" and note["assessment"] in {"qualified", "supported"}
                and note["adjudication"] == note["note"]), f"{sid} missing disposition")
        if target is not None:
            changed = self.fetch(sid, target, chain, atf)
            require(target != v and target != next(iter(chain)), f"{sid} invalid successor")
            parent = changed["document"]["supersedes"]["sha256"]
            totals["changed_" + result] += 1
            if parent != v:
                # A disposition may point to a later descendant or another branch.
                while parent != v and parent != next(iter(chain)):
                    if parent in self.archive:
                        parent = self.archive[parent]["predecessor"]
                    elif parent in self.drafts[sid]:
                        parent = next(iter(chain))
                    else:
                        parent = chain[parent]["predecessor"]
                relation = "indirect" if parent == v else "replacement"
                totals["indirect_or_replacement"] += 1
                totals[relation] += 1
                self.transitions.append(dict(position=pos, source_id=sid, relation=relation))
        totals["later_changed"] += next(reversed(chain)) != (target or v)
        for label, h in (("read", v), ("adjudicated_change", target)):
            if h is not None:
                kind = ("superseded" if h in self.archive else "earlier_draft" if h in self.drafts[sid]
                        else "baseline" if chain[h] is None else chain[h]["kind"])
                totals[label + "_" + kind] += 1
        totals[result] += 1
        totals[note["assessment"]] += 1
        reader = review.actor(note["reader"])
        inspected = v
        while inspected in self.archive:
            inspected = self.archive[inspected]["predecessor"]
        earlier = set(self.old[sid])
        if inspected in self.drafts[sid]:
            author = self.drafts[sid][inspected][0]
            if author:
                earlier.add(review.actor(author))
            earlier.update(review.actor(r["reviewer"]) for r in self.votes[inspected])
            inspected = next(iter(chain))
        later = set()
        actors = earlier
        for step in steps:
            if step["predecessor"] == inspected:
                actors = later
            actors.add(review.actor(step["author"]))
            actors.update(review.actor(r["reviewer"]) for r in self.votes[step["version_hash"]])
        if reader in earlier or reader in later:
            self.overlap.append(dict(position=pos, source_id=sid, reader=reader,
                                     earlier=reader in earlier, later=reader in later))
        return packet

    def run(self):
        self.used.clear()
        self.overlap.clear()
        self.transitions.clear()
        self.heads.clear()
        results, packets, tally = [], [], Counter()
        for pos, (sid, note) in enumerate(zip(self.refs, self.notes, strict=True), 1):
            packets.append(self.outcome(pos, sid, note, tally))
            if pos % 40 == 0:
                block = pos // 40
                expected = seal(block, self.notes[pos-40:pos], packets)
                require(encode(self.blocks[block-1]) == encode(expected), f"block {block} changed evidence")
                results.append(dict(block=block, **tally))
                packets, tally = [], Counter()
        require(self.used == self.archive.keys(), "unused working step")
        totals = Counter()
        for row in results:
            totals.update({k: v for k, v in row.items() if k != "block"})
        return dict(blocks=results, totals=dict(totals), reader_labels=self.overlap,
                    transitions=self.transitions, sampled_heads=digest(encode(self.heads)),
                    prior_drafts=sum(map(len, self.drafts.values())), superseded_steps=len(self.used),
                    citation_reports=len(self.signs), citation_findings=sum(len(x) for _, x in self.signs.values()),
                    prior_reports=len(self.earlier), prior_findings=sum(len(x) for _, x in self.earlier.values()))


def adjudications(result):
    """Exclude comparisons with the later release, which the enclosing verifier pins."""
    def fixed(row):
        return {k: v for k, v in row.items() if k != "later_changed"}

    return dict(blocks=[fixed(row) for row in result.get("blocks", [])],
                totals=fixed(result.get("totals", {})), transitions=result.get("transitions"),
                **{k: result.get(k) for k in ("prior_drafts", "superseded_steps", "prior_reports", "prior_findings")})


def check(base, release, folder, count=COUNT, expected=EXPECTED):
    """Check all 19 completed blocks against the verified reference and release."""
    require(type(count) is int and count == COUNT and expected == EXPECTED, "unexpected outcome cut")
    folder = Path(folder)
    require(checksum(folder) == expected, "changed outcome companion")
    result = Check(Path(base), Graph(Path(release)), folder, count).run()
    require(digest(encode(adjudications(result))) == REPORT, "changed adjudication summary")
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=check.__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("release", type=Path)
    args = parser.parse_args()
    print(encode(check(args.base, args.release, Path(__file__).resolve().parent)).decode(), end="")
