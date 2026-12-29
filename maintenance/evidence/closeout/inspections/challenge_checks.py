"""Rebind amendment inspections after both checkout trees pass full verification."""
from collections import Counter, defaultdict
from pathlib import Path

import frame_checks
from families import FAMILIES
from girsu import Graph, digest as default_digest, resolve_pointer, walk
from maintenance import amendments, defaults, interventions, review, selection
from maintenance.storage import canonical, digest, encode, require

FIELDS = set("position reader expectation lines edit index before after default result "
             "evidence effect original_hash effective default_hash".split())
DECISION = set("position source_id version_hash decision adjudication successor".split())
RESULTS = {"supported", "qualified", "divergent", "defect", "unresolved"}
ROOTS = ("/entries/", "/mentions/", "/relations/", "/qualifications/", "/reasoning/",
         "/document/", "/supporting_sources/")
ABSENT = object()


def read(path):
    return [canonical(line) for line in Path(path).read_bytes().splitlines(keepends=True)]


def checksum(readings_file, decisions_file):
    return digest(encode([digest(Path(p).read_bytes()) for p in (readings_file, decisions_file)]))


def subject(record, path):
    """Return the nearest local identity and the path relative to it."""
    parent = path
    while parent:
        value = resolve_pointer(record, parent)
        if isinstance(value, dict) and "id" in value:
            return value["id"], path[len(parent):]
        parent = parent.rpartition("/")[0]
    return None, path


def equivalent(record, index, locator):
    key, suffix = locator
    if key is not None and key not in index:
        return None
    path = index.get(key, "") + suffix
    try:
        resolve_pointer(record, path)
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    return path


def references(value, ids):
    return {v for _, v in walk(value) if isinstance(v, str) and v in ids}


def locators(note, operation, before, after, projected):
    """Distinguish a missing object from a present null and follow moved IDs."""
    records = before, after, projected
    paths = [note[k] for k in ("before", "after", "default")]
    indices = [{v["id"]: p for p, v in walk(rec)
                if isinstance(v, dict) and "id" in v and "/alternatives/" not in p}
               for rec in records]
    ids = indices[0].keys() | indices[1].keys()
    focus = references(operation, ids)
    related = set()
    values, owners = [], []
    for i, (record, path) in enumerate(zip(records, paths, strict=True)):
        if path is None:
            values.append(ABSENT)
            owners.append(None)
            continue
        require(isinstance(path, str) and path.startswith(ROOTS), f"invalid locator {path!r}")
        review._check_path(record, path)
        value = resolve_pointer(record, path)
        owner = subject(record, path)
        owners.append(owner)
        values.append(value)
        if i < 2:
            related.update(references(value, ids))
            related.add(owner[0])
            if path.startswith(("/reasoning/", "/qualifications/")):
                for q in record["qualifications"]:
                    if owner[0] in (q["id"], q["reasoning_ref"]):
                        related.update(t["record_id"] for t in q["targets"])
    require(values[0] != values[1], "unchanged cited values")
    require(not focus or focus & related, "unrelated operation")
    for i, j in ((0, 1), (1, 0), (1 if paths[1] else 0, 2)):
        if paths[i] is None:
            continue
        counterpart = equivalent(records[j], indices[j], owners[i])
        if paths[j] is None:
            require(counterpart is None, "present field marked absent")
        elif j == 2:
            key = owners[2][0]
            require(counterpart == paths[2] or key is not None and key in focus | related,
                    "unrelated effective field")
        elif counterpart is not None:
            require(resolve_pointer(records[j], counterpart) != values[i],
                    "unchanged field paired with another object")


def fetch(graph, sid, version, original):
    binding = graph.resolve_record_pointer(version, source_id=sid, include_history=True)
    require(binding["target"] is not None, f"{sid}: missing {version}")
    obj = binding["value"]
    review.bindings(sid, version, encode(obj), original)
    return obj


def inspect(graph, pick, note, position, cut, reviewers):
    sid, version = pick["source_id"], pick["version_hash"]
    require(type(note["position"]) is int and note["position"] == position
            and set(note) == pick.keys() | FIELDS
            and encode({k: note[k] for k in pick}) == encode(pick)
            and note["effective"] == version, f"{sid}: wrong sampled step")
    require(note["result"] in RESULTS and all(isinstance(note[k], str) and note[k].strip()
            for k in ("expectation", "evidence", "effect")), f"{sid}: incomplete reading")
    reader = review.actor(note["reader"])
    src = graph.source(sid)
    ledger = src["ledger"]
    steps = ledger["maintenance"]["steps"]
    chain = [steps[0]["predecessor"], *(s["version_hash"] for s in steps)]
    head = src["current_version_hash"]
    require(chain[-1] == head == ledger["canonical"]["current_hash"]
            and len(set(chain)) == len(chain), f"{sid}: invalid release chain")
    end = chain.index(cut[sid][1] if cut is not None else head)
    n = chain.index(version)
    require(0 < n <= end and chain[n-1] == pick["predecessor"], f"{sid}: wrong boundary")
    step = steps[n-1]
    require(step["predecessor"] == chain[n-1] and step["kind"] == "encoding"
            and step["author"] == amendments.__name__, f"{sid}: wrong intervention")
    involved = {review.actor(s["author"]) for s in steps[:end]}
    for v in chain[:end+1]:
        involved.update(reviewers.get(v, ()))
    require(reader not in involved, f"{sid}: earlier author or reviewer")
    later = any(reader in reviewers.get(s["version_hash"], ()) or reader == review.actor(s["author"])
                for s in steps[end:])

    original = graph._source_original(graph.evidence_record(sid))
    require(digest(original) == note["original_hash"] == ledger["canonical"]["original_hash"],
            f"{sid}: wrong original")
    review.span_lines(note["lines"], len(original.decode().splitlines()))
    before = fetch(graph, sid, chain[n-1], original)
    after = fetch(graph, sid, version, original)
    require(after["document"]["supersedes"]["sha256"] == chain[n-1],
            f"{sid}: broken sampled pair")
    replay = amendments.successor(encode(before), original)
    require(replay and replay[0] == encode(after) and encode(replay[1]) == encode(step["edits"]),
            f"{sid}: intervention did not reproduce")
    counts = interventions.edits(step)
    kinds = FAMILIES[pick["family"]]
    require(sum(counts[k] for k in kinds) == pick["changes"] and counts.total() == pick["total"],
            f"{sid}: incorrect intervention counts")
    name, i = note["edit"], note["index"]
    require(name in step["edits"] and type(i) is int and 0 <= i < len(step["edits"][name]),
            f"{sid}: missing operation")
    operation = step["edits"][name][i]
    require((operation["field"] if name == "classifications" else name) in kinds,
            f"{sid}: operation outside family")
    projected = defaults.materialize(selection.envelope(encode(after), number=1), original)["record"]
    require(default_digest(projected) == note["default_hash"], f"{sid}: wrong historical default")
    if version == head:
        require(encode(projected) == encode(graph.record(sid)), f"{sid}: wrong current default")
    locators(note, operation, before, after, projected)
    return chain, original, later


def disposition(graph, note, decision, chain, original):
    sid, version = note["source_id"], note["version_hash"]
    if decision is None:
        require(note["result"] in {"supported", "qualified"}, f"{sid}: missing adjudication")
        return "retain", None
    require(set(decision) == DECISION and decision["source_id"] == sid
            and decision["version_hash"] == version and decision["adjudication"].strip(),
            f"{sid}: invalid adjudication")
    result, target = decision["decision"], decision["successor"]
    require(result in {"retain", "minor", "substantive"} and (result != "substantive" or target)
            and (result != "retain" or target is None), f"{sid}: invalid decision or repair")
    if target is not None:
        require(target in chain[chain.index(version)+1:], f"{sid}: repair outside successor chain")
        fetch(graph, sid, target, original)
    return result, target


def check(base, release, controls, blocks, cut, excluded_file, draw_file,
          readings_file, decisions_file, expected_population, expected_evidence):
    """The cut and expected digests come from the frozen companion inventory."""
    base, release, controls, excluded_file, draw_file = map(
        Path, (base, release, controls, excluded_file, draw_file))
    population = frame_checks.check(base, release, controls, blocks, cut, excluded_file, draw_file)
    require(population == expected_population, "wrong eligible population")
    require(checksum(readings_file, decisions_file) == expected_evidence, "changed inspection evidence")
    picks, notes = read(draw_file), read(readings_file)
    require(len(picks) == len(notes) and picks, "incomplete readings")
    decisions = {}
    for row in read(decisions_file):
        pos = row["position"]
        require(type(pos) is int and 1 <= pos <= len(picks) and pos not in decisions,
                "unbound or repeated adjudication")
        decisions[pos] = row
    graph = Graph(release)
    ids = {p["source_id"] for p in picks}
    reviewers = defaultdict(set)
    for row in graph.rows("reviews"):
        if row["source_id"] in ids:
            reviewers[row["version_hash"]].add(review.actor(row["reviewer"]))
    initial, resolved, overlaps = Counter(), Counter(), []
    repairs = later_heads = 0
    for pos, (pick, note) in enumerate(zip(picks, notes, strict=True), 1):
        chain, original, later = inspect(graph, pick, note, pos, cut, reviewers)
        result, target = disposition(graph, note, decisions.get(pos), chain, original)
        initial[note["result"]] += 1
        resolved[result] += 1
        repairs += target is not None
        later_heads += chain[-1] != (target or pick["version_hash"])
        if later:
            overlaps.append(pos)
    return dict(inspected=len(notes), initial=dict(initial), resolved=dict(resolved),
                repairs=repairs, later_heads=later_heads, later_reader_overlap=overlaps)
