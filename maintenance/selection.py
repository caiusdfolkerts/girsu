"""Preserve prior selections and bind independent decisions to exact revisions."""

from collections import Counter, defaultdict

from . import (amendments, calendar_keys, coverage, encoding, occurrence_ids, provenance,
               registry, review, year_introductions)
from .storage import canonical, digest, encode, require, rows
from .validator import publication


def envelope(raw, *, number=None, origin="review_proposal"):
    doc = canonical(raw)["document"]
    return dict(record_no=number, source_id=doc["source_id"], version_hash=digest(raw),
                record_json=raw.decode(), origin=origin, gp_binding=None,
                original_hash=doc["source_version"]["sha256"], current=number is not None)


def update(source, steps, reviewers):
    """Update an inventory pointer. Legacy workflow dispositions never follow it."""
    if not steps and not reviewers:
        return source
    sid = source["source_id"]
    ledger = source["ledger"].copy()
    require("maintenance" not in ledger, f"{sid}: expected a baseline ledger")
    change = dict(steps=steps, reviewers=sorted(reviewers), prior_fields={})
    if steps:
        last = steps[-1]
        version = last["version_hash"]
        state = "release_selected"
        head = dict(ledger["canonical"], current_hash=version, owner=None, state=state)
        artifact = dict(source_id=sid, sha256=version, storage="records.record_json")
        replace = dict(canonical=head, coverage_status="canonical_non_graph_" + state,
                       current_record_artifact=artifact, current_decision=None,
                       current_delivery=None, audit=None, scientific_graph=None)
        change["prior_fields"] = {k: ledger[k] for k in replace if k in ledger}
        change["previous_version_hash"] = last["predecessor"]
        if last["kind"] == "encoding":
            change["captions"] = last["edits"].get("captions", [])
        ledger.update(replace)
    ledger["maintenance"] = change
    return dict(source, ledger=ledger, current_version_hash=ledger["canonical"]["current_hash"],
                canonical_state=ledger["canonical"]["state"], coverage_status=ledger["coverage_status"])


def revision(row, author, reason, *, kind="research", edits=None):
    """Describe an explicit selection. The underlying payload remains authoritative."""
    doc = canonical(row["record_json"].encode())["document"]
    require(doc["source_id"] == row["source_id"] and
            digest(row["record_json"].encode()) == row["version_hash"], "invalid revision")
    require(kind in {"research", "recovery", "encoding"} and author.strip() and reason.strip(),
            "missing revision attribution")
    result = dict(kind=kind, author=author, reason=reason, version_hash=row["version_hash"],
                  predecessor=(doc["supersedes"] or {}).get("sha256"))
    if kind == "encoding":
        require(edits and any(edits.values()), "empty encoding revision")
        result["edits"] = edits
    return result


def reviewed(decisions, author):
    """Accept an assessed partial only with a documented, still-blocking gap."""
    owner = review.actor(author)
    return bool(decisions) and all(review.assessed(d) and review.actor(d["reviewer"]) != owner
                                   for d in decisions)


def reviewers(decisions):
    return sorted(d["reviewer"] for d in decisions if d["verdict"] == "sound")


# These immutable, already reviewed e000b36 versions contain historical
# ID returns. Keep the original payloads without allowing reuse on any later
# version, even for the same source. The version hash binds the entire record.
_HISTORICAL_ID_RETURNS = {
    "43c60e60ad5681adeeb051e821c3b770753231b579a5d8e9d5aeea7ce7e2f67a": ('reason3', 'reason4', 'reason5'),  # P108440
    "1852d9892d134dbb13efcb74c7a520b3bc0a7f3df63a69f405b8172f9e41a7df": ('action66',),  # P117120
    "5e7a587602190f110704400d35056433796865da288638a9023b1a809739e9eb": ('m42',),  # P124611
    "b00b4b65ff753ca22f23ca1f146d5850879f9cb878fd11097c4022d0e8672655": ('link57',),  # P127702
    "b2bcc6f3b1490d78ae7898997ca868a4ab6ca368f5957730f0f5c06e351e864e": ('link17',),  # P128322
    "76717a47ba98ebcf0186f54b4c63917278d6e550999bb96f5fc440600e1d398e": ('link5',),  # P128462
    "800b75b351e006f0ab1f54043adfdca546fc999419814ab22f28cbb27b95b4da": ('link24',),  # P145493
    "2f102acf38847df9aeec9117ccd7833a317a7d23913724456e516626668c4b0d": ('q14',),  # P205718
    "a5f5776a3625ae6c84df824e7f1b977dc309416b771d399b7653511e720bea39": ('e11', 'link28'),  # P315517
}


def replaced_choice(sid, steps, index, votes, pin, fingerprints):
    """Replay the intake approval only if a later research step replaces it."""
    if not pin or index >= pin[0] or review.selection_pin(sid, steps[:pin[0]]) != pin:
        return False
    # Encoding alone never resolves a finding. The loop in check_steps will
    # independently check the replacement and every intervening predecessor.
    successor = next((s for s in steps[index + 1:] if s["kind"] != "encoding"), None)
    if not successor or successor["kind"] != "research":
        return False
    step = steps[index]
    seen = {review.actor(step["author"])}
    original = []
    for vote in votes:
        actor = review.actor(vote["reviewer"])
        if actor in seen or (vote["source_id"], vote["version_hash"]) != (sid, step["version_hash"]):
            return False
        seen.add(actor)
        if review.decision_hash(vote) in fingerprints:
            original.append(vote)
        elif vote["verdict"] != "correction" and not review.assessed(vote):
            return False
    return reviewed(original, step["author"])


def check_steps(source, steps, versions, original, decisions, recovery, *, pin=None, fingerprints=()):
    """Walk the declared chain and replay every purely mechanical transformation."""
    sid = source["source_id"]
    previous = source["current_version_hash"]
    for index, step in enumerate(steps):
        v = step["version_hash"]
        row = versions[v]
        require(sid == row["source_id"] and source["ledger"]["canonical"]["original_hash"]
                == row["original_hash"], f"{sid}: revision changes witness")
        kind, author = step["kind"], step["author"]
        expected = revision(row, author, step["reason"], kind=kind, edits=step.get("edits"))
        require(expected == step, f"{sid}: revision metadata")
        prior = step["predecessor"]
        if previous is not None and kind != "recovery":
            require(prior == previous, f"{sid}: skipped prior version")
        if prior:
            require(prior in versions and versions[prior]["source_id"] == sid,
                    f"{sid}: missing revision predecessor")
        if kind == "encoding":
            require(previous, f"{sid}: encoding must follow an existing version")
            engine = amendments if author == "maintenance.amendments" else encoding
            require(author == engine.__name__, f"{sid}: unknown encoding procedure")
            edit = engine.successor(versions[previous]["record_json"].encode(), original)
            require(edit and edit[0].decode() == row["record_json"]
                    and encode(edit[1]) == encode(step["edits"]),
                    f"{sid}: encoding transformation does not reproduce")
            if "occurrence_ids" in step["edits"]:
                occurrence_ids.check_history(previous, versions, step["edits"]["occurrence_ids"])
        elif kind == "recovery":
            chain = recovery[sid]
            require(chain[0] == v and chain[-1] == previous and prior == chain[1]
                    and all(x in versions for x in chain), f"{sid}: broken recovery chain")
        else:
            require(reviewed(decisions[v], author) or
                    replaced_choice(sid, steps, index, decisions[v], pin, fingerprints),
                    f"{sid}: missing independent check of {v}")
        if previous is not None and kind != "recovery":
            occurrence_ids.check_additions(
                versions[previous], row, versions,
                historical_returns=_HISTORICAL_ID_RETURNS.get(v, ()))
        previous = v
    return previous


def check_publication(row, original):
    record = canonical(row["record_json"].encode())
    issue = next(publication.errors(record, original), None)
    require(issue is None, f"{row['source_id']}: {issue}")


def validate(root):
    """Reconstruct release-specific ledgers from immutable inputs and reviewed changes."""
    archived, recovery = review._recovery(root)
    approved = {r["version_hash"]: r for r in archived if r["relation"] == "successor"
                and r["verdict"] == "accepted"}
    intake = review.load_intake(root)
    fingerprints = set(intake["decisions"])
    missing = fingerprints.copy()
    decisions = defaultdict(list)
    for r in rows(root, "reviews"):
        missing.discard(review.decision_hash(r))
        decisions[r["version_hash"]].append(r)
    require(not missing, f"lost decisions from the review intake: {sorted(missing)[:3]}")
    witnesses, _ = registry.originals(root)
    sources = registry.unique(rows(root, "sources"), "source_id")
    observations = coverage.baseline()
    versions = registry.unique(rows(root, "history"), "version_hash")
    controls = {module: module.precedent_checks(amendments.plans())
                for module in (calendar_keys, year_introductions)}
    pending = set(amendments.plans())
    counts = Counter()
    for row in rows(root, "records"):
        sid, v = row["source_id"], row["version_hash"]
        source = sources[sid]
        if not row["current"]:
            require("maintenance" not in source["ledger"], f"{sid}: archival selection changed")
            continue
        check_publication(row, witnesses[sid, row["original_hash"]])
        baseline = provenance.baseline_source(source)
        steps = source["ledger"].get("maintenance", {}).get("steps", [])
        versions[v] = row
        before = baseline["current_version_hash"]
        if before is None:
            require(steps and steps[0]["kind"] == "research", f"{sid}: missing first selection")
            first = versions[steps[0]["version_hash"]]
            coverage.first_selection(observations[sid], canonical(first["record_json"].encode())["document"],
                                     witnesses[sid, first["original_hash"]])
        if steps:
            if before is not None:
                require(versions[before]["record_no"] == row["record_no"], f"{sid}: record renumbered")
            require(row["origin"] == "canonical_non_graph" and row["gp_binding"] is None,
                    f"{sid}: new admission inferred from prior version")
            counts["revised" if before else "added"] += 1
            for step in steps:
                counts[step["kind"]] += 1
                if step["kind"] == "encoding" and step["author"] == "maintenance.amendments":
                    key = sid, step["predecessor"]
                    require(key in pending, f"{sid}: duplicate or unknown amendment")
                    pending.remove(key)
                if step["kind"] == "recovery":
                    require(approved[step["version_hash"]]["author"] == step["author"],
                            f"{sid}: recovery author")
        require(check_steps(baseline, steps, versions, witnesses[sid, row["original_hash"]],
                            decisions, recovery, pin=intake["selections"].get(sid),
                            fingerprints=fingerprints) == v, f"{sid}: undeclared change")
        expected = update(baseline, steps, reviewers(decisions[v]))
        require(encode(source) == encode(expected), f"{sid}: release ledger mismatch")
        if decisions[v]:
            counts["directly_reviewed"] += 1
        for module, checks in controls.items():
            module.check_precedents(sid, checks.pop(sid, ()), versions, witnesses)
        del versions[v]
    for checks in controls.values():
        require(not checks, f"unavailable calendar comparison sources: {sorted(checks)}")
    require(not pending, f"unapplied amendments: {sorted(pending)[:10]}")
    return dict(counts)


class Inventory:
    """Stage version-edited records without mutating the checkout or its evidence."""

    def __init__(self, base):
        self.base = base
        self.observations = coverage.baseline()
        self.sources = registry.unique(rows(base, "sources"), "source_id")
        self.records = registry.unique(rows(base, "records"), "source_id")
        self.witnesses, _ = registry.originals(base)
        self.archive = registry.unique(rows(base, "history"), "version_hash")
        self.next_record = max(r["record_no"] for r in self.records.values()) + 1
        self.decisions = defaultdict(list)
        for r in rows(base, "reviews"):
            self.decisions[r["version_hash"]].append(r)
        self.steps = defaultdict(list)
        for sid, source in self.sources.items():
            if "maintenance" in source["ledger"]:
                self.steps[sid] = list(source["ledger"]["maintenance"]["steps"])
                self.sources[sid] = provenance.baseline_source(source)

    def witness(self, row):
        return self.witnesses[row["source_id"], row["original_hash"]]

    def retain(self, row):
        sid, v = row["source_id"], row["version_hash"]
        require(sid in self.sources and row["current"] is False, f"{sid}: bad history")
        saved = self.archive.get(v)
        if saved is not None:
            require(saved["record_json"] == row["record_json"], f"{sid}: inconsistent history")
        elif self.records.get(sid, {}).get("version_hash") != v:
            self.archive[v] = row

    def decide(self, reviewer, decision):
        sid, v = decision["source_id"], decision["version_hash"]
        row = self.archive.get(v) or self.records[sid]
        require(not any(review.actor(d["reviewer"]) == review.actor(reviewer) for d in self.decisions[v]),
                f"{sid}: duplicate decision on {v}")
        bound = review.fresh(reviewer, decision, row["record_json"].encode(), self.witness(row))
        self.decisions[v].append(bound)

    def select(self, row, author, reason, *, kind="research", edits=None):
        sid, v = row["source_id"], row["version_hash"]
        old = self.records.get(sid)
        require(not old or old["current"] and old["version_hash"] != v, f"{sid}: not a new head")
        head = self.sources[sid]["ledger"]["canonical"]
        require(head and head["original_hash"] == row["original_hash"], f"{sid}: unexpected witness")
        step = revision(row, author, reason, kind=kind, edits=edits)
        if kind == "research":
            require(reviewed(self.decisions[v], author), f"{sid}: proposal needs independent review")
        if old:
            require(kind == "recovery" or step["predecessor"] == old["version_hash"],
                    f"{sid}: correction not based on selected version")
            if kind != "recovery":
                occurrence_ids.check_additions(old, row, self.archive)
            self.archive[old["version_hash"]] = dict(old, current=False)
            number = old["record_no"]
        else:
            require(kind == "research", f"{sid}: missing first selection")
            coverage.first_selection(self.observations[sid], canonical(row["record_json"].encode())["document"],
                                     self.witness(row))
            number = self.next_record
            self.next_record += 1
        self.archive.pop(v, None)
        self.records[sid] = dict(row, origin="canonical_non_graph", record_no=number,
                                 current=True, gp_binding=None)
        self.steps[sid].append(step)

    def normalize(self):
        for row in list(self.records.values()):
            if not row["current"]:
                continue
            result = encoding.successor(row["record_json"].encode(), self.witness(row))
            if result:
                raw, edits = result
                self.select(envelope(raw), "maintenance.encoding", "Apply the enumerated V1 encoding repairs.",
                            kind="encoding", edits=edits)

    def amend(self):
        """Apply each pending batch to its exact predecessor, in chain order."""
        pending = defaultdict(set)
        for sid, version in amendments.plans():
            pending[sid].add(version)
        for sid, versions in pending.items():
            versions.difference_update(step["predecessor"] for step in self.steps[sid]
                                       if step["kind"] == "encoding" and step["author"] == amendments.__name__)
            while versions:
                row = self.records[sid]
                require(row["version_hash"] in versions, f"{sid}: amendment predecessor has changed")
                versions.remove(row["version_hash"])
                raw, edits = amendments.successor(row["record_json"].encode(), self.witness(row))
                self.select(envelope(raw), amendments.__name__,
                            "Apply the scoped corrections to the reconciled interpretation.",
                            kind="encoding", edits=edits)

    def tables(self):
        sources = {}
        for sid, s in self.sources.items():
            v = self.records.get(sid, {}).get("version_hash")
            sources[sid] = update(s, self.steps[sid], reviewers(self.decisions[v]))
        yield "records", self.records.values()
        yield "history", sorted(self.archive.values(), key=lambda r: (r["source_id"], r["version_hash"]))
        yield "sources", sources.values()
        omitted = provenance.omissions(self.base)
        def admissions():
            for row in rows(self.base, "admission"):
                head = sources[row["source_id"]]["ledger"].get("scientific_graph") or {}
                row["active"] = row["binding"] == head.get("binding")
                if not (self.base / "data/history").exists():
                    provenance.project(row, omitted)
                yield row
        yield "admission", admissions()
        decisions = (d for batch in self.decisions.values() for d in batch)
        yield "reviews", sorted(decisions, key=lambda d: (d["source_id"], d["version_hash"], d["reviewer"]))
