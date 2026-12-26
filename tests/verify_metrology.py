"""Exhaustive live checks of all three modes and an ordinary conventional index."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from girsu import Graph, digest, resolve_pointer
from metrology import Account, RULES, replay
from metrology.index import Index, _equation, _projection, _terms


def verify_release(graph):
    """Audit the original manifest, also checking the README-only commit f22104f."""
    data = (graph.root / "MANIFEST.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != "34914e88590a3aafded7abc5e00b75868f7a2c91d5dc3cbc56223edf8b4c3345":
        return graph.verify()
    files = json.loads(data)["files"]
    mismatches = {}
    for item in files:
        path = graph._path(item["path"])
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if (path.stat().st_size, digest) != (item["bytes"], item["sha256"]):
            mismatches[item["path"]] = digest
    if mismatches == {"README.md": "a40375320c6ff66ebd4c46ee8d49d0f19cb2c7133e1e149ba0daf89ca8db9006"}:
        return {"manifest matches": len(files) - 1, "manifest mismatch": "README.md, verified against f22104f"}
    if mismatches:
        raise ValueError(f"Unexpected manifest differences: {mismatches}")
    return {"manifest matches": len(files)}


def amount(arm, scale):
    dim = arm["dimension"]
    assert scale.dimension == dim
    if scale.standard.startswith("work-sar:"):
        assert dim == "relative_work" and scale.unit == "sar"
        assert arm["components"].keys() <= {"atf:sar", "sar", "atf:gin2"}
        return sum(Fraction(n) / (60 if u == "atf:gin2" else 1)
                   for u, n in arm["components"].items())
    if scale.standard.startswith("local:"):
        (unit,) = arm["components"]
        if unit != scale.unit:
            assert dim == "count" and scale.unit == "atf:gurdub"
            assert unit in ("atf:%5Bgurdub", "atf:gurdub%5D")
        return Fraction(arm["components"][unit])
    result = Fraction()
    for unit, number in arm["components"].items():
        rule = RULES[dim, unit]
        assert scale.unit == rule.base
        result += Fraction(number) * rule.factor
    return result


def verify_reading(r):
    assert (r.value is None) == bool(r.reason)
    if r.value is None:
        return
    a = r.native
    num = a.get("numerator", a)
    if r.measurement["expression"] and not r.measurement.get("derivation"):
        terms = replay(r.measurement["expression"])
        assert {k: v for k, v in terms.items() if v} == {
            k: Fraction(n) for k, n in num["components"].items() if Fraction(n)}
    value = amount(num, r.value.scale)
    if r.value.per:
        denominator = amount(a["denominator"], r.value.per)
        assert denominator > 0
        value /= denominator
    assert value == r.value.number
    if r.mode == "strict" and r.value.scale.standard.startswith("royal:"):
        assert r.evidence[0].royal and not r.evidence[0].problem


def verify(graph, index):
    checked = Counter()
    assert index.mode == "conventional" and not index.messenger_oil
    assert [row[0] for row in index.db.execute("PRAGMA integrity_check")] == ["ok"]
    # Compare deterministic insertion order in a single pass. No random
    # lookups, second index or population-sized dictionary is needed.
    rows = {name: index.db.execute(f"SELECT * FROM {name} ORDER BY rowid")
            for name in ("reading", "term", "equation")}

    def expect(name, expected):
        actual = next(rows[name], None)
        assert actual is not None and tuple(actual) == expected, (name, expected)
        checked[name] += 1

    for row in graph.iter_records(current_only=False):
        original = graph._source_original(row["record"])
        sid = row["source_id"]
        for mode in ("native", "strict", "conventional"):
            b = Account(row, original, mode)
            indexed = mode == index.mode and row["current"]
            for r in b:
                try:
                    assert resolve_pointer(row["record"], r.pointer) is r.measurement
                    verify_reading(r)
                    if indexed:
                        expect("reading", _projection(r))
                        for term in _terms(r):
                            expect("term", term)
                    checked[mode] += 1
                except AssertionError as error:
                    raise AssertionError((sid, r.pointer, mode)) from error
            for check in b.checks():
                if indexed:
                    expect("equation", _equation(check))
                if check.residual is not None:
                    assert check.expected is not None and not check.reason
                if check.pointer.endswith("/derivation") and check.status not in {"equal", "same vector"}:
                    assert not b[check.target].value and not b[check.target].verified_vector
        assert digest(row["record"]) == row["default_record_sha256"], sid
    for name in rows:
        assert next(rows[name], None) is None, f"extra rows in {name}"
    return dict(checked)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    args = parser.parse_args()
    graph = Graph()
    print(verify_release(graph))
    with Index(graph, args.index) as index:
        print(verify(graph, index))
