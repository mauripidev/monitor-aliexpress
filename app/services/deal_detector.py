import os
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Rules:
    spike: Decimal = Decimal("20")
    extreme: Decimal = Decimal("50")
    promotion: Decimal = Decimal("10")

    @classmethod
    def from_env(cls):
        return cls(*(Decimal(os.getenv(name, default)) for name, default in [
            ("SPIKE_PERCENT", "20"), ("EXTREME_PERCENT", "50"), ("PROMOTION_PERCENT", "10")
        ]))

    def __post_init__(self):
        if not all(x.is_finite() and 0 < x <= 100
                   for x in (self.spike, self.extreme, self.promotion)):
            raise ValueError("Percentuais devem estar entre 0 (exclusivo) e 100.")


def discount(reference, price):
    return 100 * (reference - price) / reference


def classify(percent):
    for limit, label in [(0, "Acima do habitual"), (5, "Normal"), (10, "Pequena queda"),
                         (20, "Boa oferta"), (30, "Ótima oferta")]:
        if percent < limit:
            return label
    return "Excelente oferta"
