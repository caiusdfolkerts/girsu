"""Exact arithmetic in compatible historical units."""
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import total_ordering

from .units import GUR_LADDER, RULES


class Incompatible(ValueError):
    """The proposed operation is not justified by these data."""


def exact(number):
    if isinstance(number, Fraction) or type(number) is int:
        return Fraction(number)
    if number is None:
        raise ValueError("unknown number")
    if isinstance(number, str):
        result = Fraction(number)
        if str(result) == number:
            return result
    raise ValueError(f"expected a canonical rational, got {number!r}")


@dataclass(frozen=True)
class Scale:
    dimension: str
    unit: str
    standard: str


@total_ordering
@dataclass(frozen=True, eq=False)
class Value:
    """Scalar, or rate per one denominator unit with an explicit basis."""
    number: Fraction
    scale: Scale
    per: Scale | None = None
    basis: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "number", exact(self.number))

    def to(self, unit):
        if self.scale.unit == unit:
            return self
        dim = self.scale.dimension
        src = RULES.get((dim, self.scale.unit))
        dst = RULES.get((dim, unit))
        licensed = self.scale.standard == "ur-iii" or (
            dim == "capacity" and self.scale.standard.startswith("royal:")
            and {self.scale.unit, unit} <= GUR_LADDER)
        if (not licensed or not src or not dst
                or src.base != dst.base or src.condition != "ordinary"
                or dst.condition != "ordinary"):
            raise Incompatible(f"cannot convert {self.scale} to {unit}")
        return replace(self, number=self.number * src.factor / dst.factor,
                       scale=replace(self.scale, unit=unit))

    def per_unit(self, unit):
        if not self.per:
            raise Incompatible("not a rate")
        divisor = Value(1, self.per).to(unit)
        return replace(self, number=self.number / divisor.number, per=divisor.scale)

    def _aligned(self, other):
        if self.per and other.per and self.per != other.per:
            if (self.per.dimension, self.per.standard) != (other.per.dimension, other.per.standard):
                raise Incompatible("different denominators")
            other = other.per_unit(self.per.unit)
        if (self.scale.dimension, self.scale.standard, self.per, self.basis) != (
                other.scale.dimension, other.scale.standard, other.per, other.basis):
            raise Incompatible("different dimensions, standards or rate bases")
        return other.to(self.scale.unit).number

    def __eq__(self, other):
        if not isinstance(other, Value):
            return NotImplemented
        try:
            return self.number == self._aligned(other)
        except Incompatible:
            return False

    def __lt__(self, other):
        return self.number < self._aligned(other)

    def __add__(self, other):
        return replace(self, number=self.number + self._aligned(other))

    def __sub__(self, other):
        return replace(self, number=self.number - self._aligned(other))

    def ratio(self, other):
        return self.number / self._aligned(other)

    def times(self, factor):
        return replace(self, number=self.number * exact(factor))


def vector(components):
    if not components:
        raise ValueError("missing components")
    return {unit: exact(n) for unit, n in components.items()}


def _replay(expression, reconstruction):
    rule = expression["rule"]
    if rule not in ("native_vector", "entity_count"):
        raise ValueError("unresolved expression")
    result, gaps = {}, set()
    for term in expression["terms"]:
        if term.get("deleted"):
            continue
        if term.get("op") not in ("add", "subtract"):
            raise ValueError("unknown operation")
        unit = "count" if rule == "entity_count" else term.get("unit")
        if not unit:
            raise ValueError("missing native unit")
        sign = 1 if term["op"] == "add" else -1
        if reconstruction and term["number"] is None:
            gaps.add((unit, sign))
            continue
        result[unit] = result.get(unit, 0) + sign * exact(term["number"])
    if not result and not gaps:
        raise ValueError("no operative terms")
    return result, gaps


def replay(expression):
    """Return the signed written vector, independently of any conversions."""
    return _replay(expression, False)[0]


def check_expression(expression, components, reconstruction):
    """A lost coefficient cannot change a different unit or reverse its sign."""
    written, gaps = _replay(expression, reconstruction)
    adopted = vector(components)
    for unit in written.keys() | adopted.keys():
        delta = adopted.get(unit, 0) - written.get(unit, 0)
        if delta and (unit, 1 if delta > 0 else -1) not in gaps:
            raise ValueError("expression mismatch")


@dataclass(frozen=True)
class NativeVector:
    """Formal component arithmetic, with no carrying or standard equivalence."""
    scope: tuple
    components: tuple

    def _combine(self, other, sign):
        if self.scope != other.scope:
            raise Incompatible("different native scopes")
        values = dict(self.components)
        for u, n in other.components:
            values[u] = values.get(u, 0) + sign * n
        return NativeVector(self.scope, tuple(sorted((u, n) for u, n in values.items() if n)))

    def __add__(self, other):
        return self._combine(other, 1)

    def __sub__(self, other):
        return self._combine(other, -1)
