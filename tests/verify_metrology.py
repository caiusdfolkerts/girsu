"""Exhaustive live checks of all three modes and an ordinary conventional index."""
import argparse
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from girsu import Graph, digest, resolve_pointer
from metrology import Account, RULES, replay
from metrology.index import Index


def amount(arm, scale):
    dim = arm["dimension"]
    assert scale.dimension == dim
    if scale.standard.startswith("work-sar:"):
        assert dim == "relative_work" and scale.unit == "sar"
        assert arm["components"].keys() <= {"atf:sar", "sar", "atf:gin2"}
        return sum(Fraction(n) / (60 if u == "atf:gin2" else 1)
                   for u, n in arm["components"].items())
    if scale.standard.startswith("local:"):
        assert list(arm["components"]) == [scale.unit]
        return Fraction(arm["components"][scale.unit])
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
    for row in graph.iter_records(current_only=False):
        original = graph._source_original(row["record"])
        sid = row["source_id"]
        hits = {hit["id"]: hit for hit in index.search(source=sid)}
        for mode in ("native", "strict", "conventional"):
            b = Account(row, original, mode)
            for r in b:
                try:
                    assert resolve_pointer(row["record"], r.pointer) is r.measurement
                    verify_reading(r)
                    if mode == "conventional" and row["current"]:
                        hit = hits.pop(r.id)
                        assert hit["pointer"] == r.pointer and hit["reason"] == r.reason
                        assert hit["number"] == (str(r.value.number) if r.value else None)
                        checked["indexed"] += 1
                    checked[mode] += 1
                except AssertionError as error:
                    raise AssertionError((sid, r.pointer, mode)) from error
            for check in b.checks():
                if check.residual is not None:
                    assert check.expected is not None and not check.reason
                if check.pointer.endswith("/derivation") and check.status not in {"equal", "same vector"}:
                    assert not b[check.target].value and not b[check.target].verified_vector
        assert not hits and digest(row["record"]) == row["default_record_sha256"], sid
    assert checked["indexed"] == index.db.execute("SELECT COUNT(*) FROM reading").fetchone()[0]
    return dict(checked)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    args = parser.parse_args()
    graph = Graph()
    with Index(graph, args.index) as index:
        print(verify(graph, index))
