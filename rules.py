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
    US: {"label": "United States", "flag": "us.svg",
         "name": "United States", "rules": [NEW_YORK, US_OTHER]},
    "IL": {"label": "Israel", "flag": "il.svg",
           "name": "Israel", "rules": [ISRAEL]},
    "AU": {"label": "Australia", "flag": "au.svg",
           "name": "Australia", "rules": [AUSTRALIA]},
    "GB": {"label": "United Kingdom", "flag": "gb.svg",
           "name": "United Kingdom", "rules": [UNITED_KINGDOM]},
    "XX": {"label": "Custom Rule", "flag": "",
           "name": "Custom", "rules": [CUSTOM]},
}
DEFAULT_LOCATION = US

JURISDICTION_LABELS = {NEW_YORK: "New York", US_OTHER: "Other US State"}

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
        "label": "United States — New York",
        "badge": "New York — Statutory Preset",
        "location": US, "jurisdiction": "New York",
        "name": "New York Spread of Hours",
        "status": "Statutory Preset — Simplified Assignment Rule",
        "manual": "",  # empty => preconfigured preset
        "currency": "USD",
        "about_title": "New York — Spread of Hours",
        "about_text": (
            "Daily Span is measured from the employee's first valid clock-in to the "
            "final valid clock-out of the workday, including gaps between shifts. "
            "Under the simplified assignment rule, a workday is flagged when the span "
            "exceeds 10 hours, with a default premium of $17."
        ),
        "about_note": NY_DISCLAIMER,
    },
    US_OTHER: {
        "label": "United States — Other US State",
        "badge": "United States — Company Policy",
        "location": US, "jurisdiction": "Other US State",
        "name": "Company Policy",
        "status": "Company Policy",
        "manual": "Rule Name", "currency": "USD",
        "about_title": "United States — Other US State",
        "about_text": (
            "Spread of Hours rules are set at state level, and New York's is the only "
            "one preconfigured here.\n\n"
            "If your organisation applies a rule in another state, configure it below "
            "to analyse workdays using your own policy."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    ISRAEL: {
        "label": "Israel",
        "badge": "Israel — Company Policy",
        "location": "IL", "jurisdiction": "Israel",
        "name": "Company Policy",
        "status": "Company Policy",
        "manual": "Rule Name", "currency": "ILS",
        "about_title": "Israel — Workday Rule",
        "about_text": (
            "Israel does not have one nationwide Spread of Hours premium.\n\n"
            "If your organisation applies such a rule through a collective agreement, "
            "employment agreement or company policy, configure it below."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    AUSTRALIA: {
        "label": "Australia",
        "badge": "Australia — Modern Award Rule",
        "location": "AU", "jurisdiction": "Australia",
        "name": "Australia Modern Award",
        "status": "Modern Award Rule",
        "manual": "Rule Name", "currency": "AUD",
        "about_title": "Australia — Modern Award Rule",
        "about_text": (
            "Australia does not have a single nationwide Spread of Hours rule.\n\n"
            "Eligibility may depend on the employee's applicable Modern Award, "
            "enterprise agreement or company policy.\n\n"
            "Configure the applicable rule below to analyse workdays using your "
            "organisation's policy."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    UNITED_KINGDOM: {
        "label": "United Kingdom",
        "badge": "United Kingdom — Company Rule",
        "location": "GB", "jurisdiction": "United Kingdom",
        "name": "Company Rule",
        "status": "Company Rule",
        "manual": "Rule Name", "currency": "GBP",
        "about_title": "United Kingdom — Workday Rule",
        "about_text": (
            "The United Kingdom does not generally apply a statutory Spread of Hours "
            "premium.\n\n"
            "If your organisation uses a contractual or internal policy, configure it "
            "below."
        ),
        "about_note": MANUAL_DISCLAIMER,
    },
    CUSTOM: {
        "label": "Custom Rule",
        "badge": "⚙️ Custom Rule",
        "location": "XX", "jurisdiction": "Custom",
        "name": "Custom Spread Rule",
        "status": "Custom Rule",
        "manual": "Rule Name", "currency": "USD",
        "about_title": "Custom Spread of Hours Rule",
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
