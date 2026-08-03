"""
rules.py
--------
Configuration for the Spread of Hours rule presets.

This module holds NO calculation. It only names a threshold, a premium and a
currency; those values are handed to the single existing analysis path in
logic.analyze(). A preset and a custom rule therefore produce results through
exactly the same code - there is no second eligibility implementation.

Scope: New York is the only legal preset in this version. "Custom Rule" exists
so a company policy or another configuration can be modelled without implying
that this prototype contains verified legislation for other jurisdictions.
No overtime, no weekly thresholds - Spread of Hours only.
"""
from __future__ import annotations

from dataclasses import dataclass

from logic import DEFAULT_PREMIUM_AMOUNT, DEFAULT_THRESHOLD_HOURS

NEW_YORK = "ny"
CUSTOM = "custom"

# Symbol shown in the UI and in Excel labels. Display only - the stored
# premium is always a plain number so the export column stays summable.
CURRENCIES: dict[str, str] = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "ILS": "₪",
    "AUD": "A$",
}
DEFAULT_CURRENCY = "USD"

RULE_OPTIONS: dict[str, dict[str, str]] = {
    NEW_YORK: {
        "label": "\U0001F1FA\U0001F1F8 United States — New York",
        "badge": "\U0001F1FA\U0001F1F8 New York Rule",
        "icon": "\U0001F1FA\U0001F1F8",
        "name": "New York Spread of Hours",
        "about_title": "\U0001F1FA\U0001F1F8 New York — Spread of Hours",
        "about_text": (
            "Daily Span is measured from the employee's first valid clock-in to the "
            "final valid clock-out of the workday, including gaps between shifts. "
            "Under the simplified assignment rule, a workday is flagged when the span "
            "exceeds 10 hours, with a default premium of $17."
        ),
        "about_note": (
            "This prototype applies the simplified rule provided in the assignment. "
            "Actual applicability and premium amounts may depend on industry, employee "
            "classification, wage order, and current minimum-wage requirements."
        ),
    },
    CUSTOM: {
        "label": "⚙️ Custom Rule",
        "badge": "⚙️ Custom Rule",
        "icon": "⚙️",
        "name": "Custom Spread Rule",
        "about_title": "⚙️ Custom Spread of Hours Rule",
        "about_text": (
            "Define the maximum daily span and premium used for this analysis. "
            "Eligibility is calculated from the first valid clock-in to the final "
            "valid clock-out for each employee and workday."
        ),
        "about_note": "",
    },
}

# The New York preset's fixed starting values. Sourced from logic.py so the
# preset can never drift from the module the calculation actually uses.
NY_THRESHOLD_HOURS = DEFAULT_THRESHOLD_HOURS   # 10.0
NY_PREMIUM_AMOUNT = DEFAULT_PREMIUM_AMOUNT     # 17.00
NY_CURRENCY = DEFAULT_CURRENCY                 # USD

DEFAULT_RULE = NEW_YORK


@dataclass(frozen=True)
class RuleConfig:
    """The rule actually applied to a run. `threshold_hours` and
    `premium_amount` are passed straight to logic.analyze()."""
    key: str
    name: str
    threshold_hours: float
    premium_amount: float
    currency: str = DEFAULT_CURRENCY

    @property
    def symbol(self) -> str:
        return CURRENCIES.get(self.currency, "")

    @property
    def badge(self) -> str:
        return RULE_OPTIONS[self.key]["badge"]

    @property
    def is_preset(self) -> bool:
        return self.key == NEW_YORK

    @property
    def modified_from_preset(self) -> bool:
        """True when a preset's threshold or premium has been edited."""
        if not self.is_preset:
            return False
        return (self.threshold_hours != NY_THRESHOLD_HOURS
                or self.premium_amount != NY_PREMIUM_AMOUNT)


def new_york() -> RuleConfig:
    return RuleConfig(NEW_YORK, RULE_OPTIONS[NEW_YORK]["name"],
                      NY_THRESHOLD_HOURS, NY_PREMIUM_AMOUNT, NY_CURRENCY)


def default_rule() -> RuleConfig:
    """The rule selected on first load - New York."""
    return new_york()
