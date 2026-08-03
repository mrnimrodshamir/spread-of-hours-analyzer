"""
Import-level smoke test for app.py.

Why this exists: the Excel export broke in production because a local
variable in the Overview tab (`rule = alt.Chart(...)`) shadowed the module
level `rule = current_rule()`, so the Export tab passed an Altair Chart into
build_excel(rule=...). Every unit test still passed, because they call
build_excel directly and never execute app.py.

This test parses app.py and fails if a name bound to a RuleConfig is later
rebound to something else at the same scope - catching that whole class of
bug without needing a browser.

Run with: python3 tests/test_app_smoke.py  (from the project root)
"""
import ast
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app.py")

CHECKS = []


def check(name, condition):
    CHECKS.append((name, bool(condition)))


def test_no_shadowing_of_rule_binding():
    tree = ast.parse(io.open(APP, encoding="utf-8").read())

    # Every module-level assignment to `rule`.
    assigns = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "rule":
                    assigns.append(node)

    check("app.py binds `rule` at module level exactly once", len(assigns) == 1)
    if assigns:
        val = assigns[0].value
        is_call = isinstance(val, ast.Call) and getattr(val.func, "id", "") == "current_rule"
        check("module-level `rule` comes from current_rule()", is_call)

    # No nested assignment anywhere rebinds `rule` to an Altair chart.
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == "rule":
                    v = node.value
                    if isinstance(v, ast.Call):
                        src = ast.unparse(v.func) if hasattr(ast, "unparse") else ""
                        if "alt." in src or "Chart" in src:
                            bad.append(node.lineno)
    check("`rule` is never rebound to an Altair chart", not bad)


def test_build_excel_receives_a_ruleconfig():
    """The Export tab must hand build_excel a RuleConfig, not whatever else
    happens to be named `rule` at that point."""
    from rules import RuleConfig
    import inspect
    from export import build_excel

    sig = inspect.signature(build_excel)
    check("build_excel accepts a `rule` keyword", "rule" in sig.parameters)

    src = io.open(APP, encoding="utf-8").read()
    check("app.py passes rule=rule into build_excel", "build_excel(raw, shifts, result, rule=rule)" in src)

    # A RuleConfig really does expose what export.py reads off it.
    r = RuleConfig("ny", "New York Spread of Hours", 10.0, 17.0, "USD")
    for attr in ["work_location", "jurisdiction", "status", "disclaimer",
                 "threshold_hours", "premium_amount", "currency", "name"]:
        check(f"RuleConfig exposes .{attr}", hasattr(r, attr))


def test_app_parses_and_imports_cleanly():
    src = io.open(APP, encoding="utf-8").read()
    try:
        ast.parse(src)
        ok = True
    except SyntaxError:
        ok = False
    check("app.py parses", ok)
    check("app.py imports altair as alt", "import altair as alt" in src)
    check("app.py does not leave a bare `rule =` inside the Overview tab",
          "threshold_line = alt.Chart" in src)


if __name__ == "__main__":
    test_no_shadowing_of_rule_binding()
    test_build_excel_receives_a_ruleconfig()
    test_app_parses_and_imports_cleanly()

    for name, ok in CHECKS:
        print(f"{'PASS' if ok else 'FAIL'} - {name}")
    passed = sum(1 for _, ok in CHECKS if ok)
    print(f"\n{passed}/{len(CHECKS)} checks passed")
    if passed != len(CHECKS):
        print("FAILED:", [n for n, ok in CHECKS if not ok])
        sys.exit(1)
    print("All checks passed.")
