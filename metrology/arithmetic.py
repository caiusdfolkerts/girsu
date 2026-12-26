"""Exact arithmetic in compatible historical units."""
from dataclasses import dataclass, replace
from fractions import Fraction

from .units import RULES


class Incompatible(ValueError):
    """The proposed operation is not justified by these data."""


def exact(number):
    if isinstance(number, Fraction) or type(number) is int:
        return Fraction(number)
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


@dataclass(frozen=True)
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
        if (self.scale.standard != "ur-iii" or not src or not dst
                or src.base != dst.base or src.condition != "ordinary"
                or dst.condition != "ordinary"):
            raise Incompatible(f"cannot convert {self.scale} to {unit}")
        return replace(self, number=self.number * src.factor / dst.factor,
                       scale=replace(self.scale, unit=unit))

    def _aligned(self, other):
        if (self.scale.dimension, self.scale.standard, self.per, self.basis) != (
                other.scale.dimension, other.scale.standard, other.per, other.basis):
            raise Incompatible("different dimensions, standards or rate bases")
        return other.to(self.scale.unit).number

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


def replay(expression):
    """Return the signed written vector, independently of any conversions."""
    rule = expression["rule"]
    if rule not in ("native_vector", "entity_count"):
        raise ValueError("unresolved expression")
    result = {}
    for term in expression["terms"]:
        if term.get("deleted"):
            continue
        if term.get("op") not in ("add", "subtract"):
            raise ValueError("unknown operation")
        unit = "count" if rule == "entity_count" else term.get("unit")
        if not unit:
            raise ValueError("missing native unit")
        n = exact(term["number"])
        result[unit] = result.get(unit, 0) + (n if term["op"] == "add" else -n)
    if not result:
        raise ValueError("no operative terms")
    return result
