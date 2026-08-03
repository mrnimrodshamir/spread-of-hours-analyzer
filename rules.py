"""
rules.py
--------
Configuration for the Spread of Hours work-location rules.

This module holds NO calculation. It names a threshold, a premium and a
currency; those values are handed to the single existing analysis path in
logic.analyze(). Every work location therefore produces results through
exactly the same code - there is no second eligibility implementation and
no per-country formula.

Scope: New York is the only preconfigured legal preset. Israel, Australia
and the United Kingdom appear with their own flags and explanations but use
a transparent MANUAL rule workflow, because this prototype contains no
verified uniform Spread of Hours legislation for them. Spread of Hours /
split- and broken-workday premiums only - no overtime, no weekly thresholds.
"""
from __future__ import annotations

from dataclasses import dataclass

from logic import DEFAULT_PREMIUM_AMOUNT, DEFAULT_THRESHOLD_HOURS

# Rule keys
NEW_YORK = "ny"
US_OTHER = "us_other"
ISRAEL = "il"
AUSTRALIA = "au"
UNITED_KINGDOM = "uk"
CUSTOM = "custom"

# Work locations (the top-level selector). The United States carries two
# jurisdictions; every other location maps to a single rule key.
US = "US"
LOCATIONS: dict[str, dict] = {
    US: {"label": "\U0001F1FA\U0001F1F8 United States", "flag": "\U0001F1FA\U0001F1F8",
         "name": "United States", "rules": [NEW_YORK, US_OTHER]},
    "IL": {"label": "\U0001F1EE\U0001F1F1 Israel", "flag": "\U0001F1EE\U0001F1F1",
           "name": "Israel", "rules": [ISRAEL]},
    "AU": {"label": "\U0001F1E6\U0001F1FA Australia", "flag": "\U0001F1E6\U0001F1FA",
           "name": "Australia", "rules": [AUSTRALIA]},
    "GB": {"label": "\U0001F1EC\U0001F1E7 United Kingdom", "flag": "\U0001F1EC\U0001F1E7",
           "name": "United Kingdom", "rules": [UNITED_KINGDOM]},
    "XX": {"label": "⚙️ Custom Rule", "flag": "⚙️",
           "name": "Custom", "rules": [CUSTOM]},
}
DEFAULT_LOCATION = US

JURISDICTION_LABELS = {NEW_YORK: "New York", US_OTHER: "Other / Custom State Rule"}

CURRENCIES: dict[str, str] = {
    "USD": "$", "EUR": "€", "GBP": "£", "ILS": "₪", "AUD": "A$",
}
DEFAULT_CURRENCY = "USD"

NY_DISCLAIMER = (
    "This prototype applies the simplified rule provided in the assignment. "
    "Actual applicability and premium amounts may depend on industry, employee "
    "classification, wage order and current minimum-wage requirements."
)
MANUAL_DISCLAIMER = (
    "This prototype applies only the manually configured rule. It does not "
    "assert that any statutory entitlement applies."
)

RULE_OPTIONS: dict[str, dict[str, str]] = {
    NEW_YORK: {
        "label": "\U0001F1FA\U0001F1F8 United States — New York",
        "badge": "\U0001F1FA\U0001F1F8 New York — Statutory Preset",
        "location": US, "jurisdiction": "New York",
        "name": "New York Spread of Hours",
        "status": "Statutory Preset — Simplified Assignment Rule",
        "manual": "",  # empty => preconfigured preset
        "currency": "USD",
        "about_title": "\U0001F1FA\U0001F1F8 New York — Spread of Hours",
        "about_text": (
            "Daily Span is measured from the employee's first valid clock-in to the "
            "final valid clock-out of the workday, including gaps between shifts. "
            "Under the simplified assignment rule, a workday is flagged when the span "
            "exceeds 10 hours, with a default premium of $17."
        ),
        "about_note": NY_DISCLAIMER,
    },
    US_OTHER: {
        "label": "\U0001F1FA\U0001F1F8 United States — Other / Custom State Rule",
        "badge": "\U0001F1FA\U0001F1F8 United States — Custom State Rule",
        "location": US, "jurisdiction": "Other / Custom State",
        "name": "Custom State Rule",
        "status": "Custom State or Company Rule",
        "manual": "Rule Name", "currency": "USD",
        "about_title": "\U0001F1FA\U0001F1F8 United States — Custom State Rule",
        "about_text": (
            "There is no uniform United States Spread of Hours rule. Outside New York, "
            "configure the state or company rule that applies. Eligibility is calculated "
            "from the first valid clock-in to the final valid clock-out for each employee "
            "and workday."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    ISRAEL: {
        "label": "\U0001F1EE\U0001F1F1 Israel",
        "badge": "\U0001F1EE\U0001F1F1 Israel — Company Rule",
        "location": "IL", "jurisdiction": "Israel",
        "name": "Israel Company Rule",
        "status": "Agreement or Company Rule",
        "manual": "Rule Name", "currency": "ILS",
        "about_title": "\U0001F1EE\U0001F1F1 Israel — Custom Workday Rule",
        "about_text": (
            "This prototype does not apply a general nationwide Spread of Hours premium "
            "for Israel. A relevant entitlement may arise from an employment agreement, "
            "collective agreement, extension order or company policy. The analysis uses "
            "only the manually configured rule."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    AUSTRALIA: {
        "label": "\U0001F1E6\U0001F1FA Australia",
        "badge": "\U0001F1E6\U0001F1FA Australia — Award-Based Rule",
        "location": "AU", "jurisdiction": "Australia",
        "name": "Award Broken-Shift Rule",
        "status": "Award-Based Manual Rule",
        "manual": "Award / Rule Name", "currency": "AUD",
        "about_title": "\U0001F1E6\U0001F1FA Australia — Broken Shift Rules",
        "about_text": (
            "Australia does not have one universal Spread of Hours premium. Broken-shift "
            "allowances and maximum spans may depend on the applicable Modern Award, "
            "enterprise agreement, industry and employee classification. This prototype "
            "applies only the manually configured rule."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    UNITED_KINGDOM: {
        "label": "\U0001F1EC\U0001F1E7 United Kingdom",
        "badge": "\U0001F1EC\U0001F1E7 United Kingdom — Contract Rule",
        "location": "GB", "jurisdiction": "United Kingdom",
        "name": "UK Contract Rule",
        "status": "Contract or Company Rule",
        "manual": "Rule Name", "currency": "GBP",
        "about_title": "\U0001F1EC\U0001F1E7 United Kingdom — Custom Workday Rule",
        "about_text": (
            "This prototype does not apply a general statutory Spread of Hours premium "
            "for the United Kingdom. Employers may configure a contractual or company "
            "rule. Working-time and rest requirements are separate and are not "
            "calculated here."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    CUSTOM: {
        "label": "⚙️ Custom Rule",
        "badge": "⚙️ Custom Rule",
        "location": "XX", "jurisdiction": "Custom",
        "name": "Custom Spread Rule",
        "status": "Custom Rule",
        "manual": "Rule Name", "currency": "USD",
        "about_title": "⚙️ Custom Spread of Hours Rule",
        "about_text": (
            "Define the maximum daily span and premium used for this analysis. "
            "Eligibility is calculated from the first valid clock-in to the final "
            "valid clock-out for each employee and workday."
        ),
        "about_note": "",
    },
}

NY_THRESHOLD_HOURS = DEFAULT_THRESHOLD_HOURS   # 10.0
NY_PREMIUM_AMOUNT = DEFAULT_PREMIUM_AMOUNT     # 17.00
NY_CURRENCY = DEFAULT_CURRENCY                 # USD

DEFAULT_RULE = NEW_YORK


def is_manual(key: str) -> bool:
    """True for every rule that must be configured by the user. Only the New
    York preset ships preconfigured."""
    return bool(RULE_OPTIONS[key]["manual"])


@dataclass(frozen=True)
class RuleConfig:
    """The rule applied to a run. `threshold_hours` and `premium_amount` are
    passed straight to logic.analyze(); nothing else here reaches the maths."""
    key: str
    name: str
    threshold_hours: float
    premium_amount: float
    currency: str = DEFAULT_CURRENCY
    jurisdiction_label: str = ""

    @property
    def symbol(self) -> str:
        return CURRENCIES.get(self.currency, "")

    @property
    def badge(self) -> str:
        return RULE_OPTIONS[self.key]["badge"]

    @property
    def work_location(self) -> str:
        return LOCATIONS[RULE_OPTIONS[self.key]["location"]]["name"]

    @property
    def jurisdiction(self) -> str:
        return self.jurisdiction_label or RULE_OPTIONS[self.key]["jurisdiction"]

    @property
    def status(self) -> str:
        return RULE_OPTIONS[self.key]["status"]

    @property
    def disclaimer(self) -> str:
        return RULE_OPTIONS[self.key]["about_note"]

    @property
    def is_preset(self) -> bool:
        return self.key == NEW_YORK

    @property
    def is_manual(self) -> bool:
        return is_manual(self.key)

    @property
    def is_configured(self) -> bool:
        """A manual rule must name itself and set a positive threshold before
        any result is shown. The preset is always configured."""
        if not self.is_manual:
            return True
        return bool(str(self.name).strip()) and float(self.threshold_hours) > 0

    @property
    def modified_from_preset(self) -> bool:
        if not self.is_preset:
            return False
        return (self.threshold_hours != NY_THRESHOLD_HOURS
                or self.premium_amount != NY_PREMIUM_AMOUNT)


def new_york() -> RuleConfig:
    return RuleConfig(NEW_YORK, RULE_OPTIONS[NEW_YORK]["name"],
                      NY_THRESHOLD_HOURS, NY_PREMIUM_AMOUNT, NY_CURRENCY)


def default_rule() -> RuleConfig:
    """The rule selected on first load - United States / New York."""
    return new_york()
