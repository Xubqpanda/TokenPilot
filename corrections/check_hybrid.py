"""Check the five archived PinchBench hybrid retry deliverables offline.

The static checks follow the grade() rules in the matching task_*.md files
under experiments/pinchbench/dataset/tasks at revision b9ba609. The input
is the recovered file content. File presence refers to that supplied artifact.
No submitted code, tests, commands, or model judges are run.

Run with Python 3.10+ and optionally pass a path to the revised JSON file.
"""

import argparse
import ast
import json
import re
from pathlib import Path


def _hits(text, patterns, flags=0):
    # Each distinct rule earns at most one hit, including overlapping rules.
    return sum(re.search(pattern, text, flags) is not None for pattern in patterns)


def _playwright(content):
    scores = dict.fromkeys((
        "file_created", "valid_python", "imports_playwright", "references_form_html",
        "fills_multiple_fields", "has_retry_or_wait", "has_assertions", "saves_screenshot",
    ), 0.0)
    scores["file_created"] = 1.0
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return scores
    scores["valid_python"] = 1.0
    scores["imports_playwright"] = float(re.search(
        r"from\s+playwright(?:\.(?:sync_api|async_api))?\s+import|import\s+playwright",
        content,
    ) is not None)
    scores["references_form_html"] = float(re.search(r"form[._]html", content, re.I) is not None)
    actions = {"fill", "type", "select_option", "check", "click", "press"}
    fills = sum(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr in actions for node in ast.walk(tree)
    )
    scores["fills_multiple_fields"] = (
        1.0 if fills >= 10 else 0.75 if fills >= 5 else 0.5 if fills >= 3 else 0.0
    )
    waits = _hits(content, (
        "retry", "attempt", "max_retries", "max_attempts", "tries", "wait_for",
        "wait_for_selector", "wait_for_timeout", r"time\.sleep", r"expect\s*\(",
        "to_be_visible", "to_be_hidden",
    ), re.I)
    scores["has_retry_or_wait"] = 1.0 if waits >= 3 else 0.5 if waits else 0.0
    checks = _hits(content, (
        r"assert\s+", r"expect\s*\(", "to_be_visible", "to_have_text", "to_contain_text",
        "to_have_value", r"is_visible\s*\(", r"inner_text\s*\(", r"text_content\s*\(",
    ))
    scores["has_assertions"] = (
        1.0 if checks >= 4 else 0.75 if checks >= 2 else 0.5 if checks else 0.0
    )
    scores["saves_screenshot"] = float(re.search(r"screenshot\s*\(|success\.png", content) is not None)
    return scores


def _test_generation(content):
    checks = {
        "imports_pytest": r"import\s+pytest|from\s+pytest\s+import",
        "imports_module": r"from\s+order_processor\s+import|import\s+order_processor",
        "tests_validate_order": "validate_order|InvalidOrderError",
        "tests_calculate_subtotal": "calculate_subtotal",
        "tests_apply_discount": "apply_discount",
        "tests_calculate_tax": "calculate_tax",
        "tests_check_stock": "check_stock",
        "tests_estimate_delivery": "estimate_delivery",
        "tests_process_order": "process_order",
    }
    scores = {"file_created": 1.0, "valid_python": 0.0, **dict.fromkeys(checks, 0.0)}
    # The recorded pytest output is supporting evidence only.
    scores["tests_pass"] = None
    try:
        ast.parse(content)
    except SyntaxError:
        return scores
    scores["valid_python"] = 1.0
    scores.update({k: float(re.search(pattern, content) is not None) for k, pattern in checks.items()})
    return scores


def _navigation(content):
    words = {
        "routing_identified": ("lib/router", "router/index", "route.js", "layer.js", "dispatch"),
        "req_res_identified": ("lib/request", "lib/response", "res.send", "res.json", "req.params"),
        "middleware_explained": ("middleware", "next(", "next function", "stack", "handle", "use("),
        "auth_discussed": ("auth", "passport", "middleware", "hook", "session", "token"),
    }
    lower = content.lower()
    return {"file_created": 1.0, **{
        key: min(1.0, sum(term in lower for term in terms) / 2) for key, terms in words.items()
    }}


def _browser(content):
    rules = {
        "tests_disabled_button": (2, ("disabled", "out of stock", "webcam", "is_disabled", "to_be_disabled")),
        "tests_add_to_cart": (3, ("add to cart", "wireless mouse", "mechanical keyboard", "addtocart", "click")),
        "tests_cart_total": (2, ("149.97", "59.98", "total")),
        "tests_remove_item": (2, ("remove", "mechanical keyboard")),
        "tests_checkout": (2, ("checkout", "order", "ord-", "confirmation")),
        "uses_assertions": (2, ("expect", "assert", "to_have_text", "to_be_visible", "to_be_disabled", "to_contain_text")),
    }
    lower = content.lower()
    scores = {"file_created": 1.0, "uses_playwright": float("playwright.sync_api" in content)}
    for key, (threshold, terms) in rules.items():
        scores[key] = float(sum(term in lower for term in terms) >= threshold)
    return scores


def _spreadsheet(content):
    lower = content.lower()
    compact = content.replace(" ", "")

    def leading(name, amount, include_best=False):
        rank = r"(?:top|highest|most|largest|leading" + ("|best" if include_best else "") + ")"
        return float(bool(_hits(lower, (
            name + ".*" + rank, rank + ".*" + name, name + r".*\$?" + amount, amount + ".*" + name,
        ))))

    return {
        "report_created": 1.0,
        "total_revenue": float(re.search(r"119[,.]?900", compact) is not None),
        "total_profit": float(re.search(r"47[,.]?960", compact) is not None),
        "top_region": leading("east", r"33[,.]?075", True),
        "top_product": leading(r"widget\s*b", r"47[,.]?400", True),
        "total_expenses": float(re.search(r"15[,.]?430", compact) is not None),
        "top_department": leading("engineering", r"7[,.]?680"),
        "top_employee": leading(r"alice\s*chen", r"5[,.]?400"),
        "budget_comparison": float(bool(_hits(lower, (
            "budget.*actual", "actual.*budget", "budget.*expense", r"under\s*budget",
            r"over\s*budget", "variance", r"25[,.]?000",
        )))),
    }


CHECKS = {
    "task_playwright_e2e": _playwright,
    "task_test_generation": _test_generation,
    "task_codebase_navigation": _navigation,
    "task_browser_automation": _browser,
    "task_spreadsheet_summary": _spreadsheet,
}


def evaluate(task_id, content):
    """Return unprefixed automatic component scores for one supplied artifact."""
    if task_id not in CHECKS:
        raise ValueError(f"Unsupported hybrid task ID: {task_id!r}")
    if not isinstance(content, str):
        raise TypeError("Expected the deliverable content as text.")
    return CHECKS[task_id](content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?",
                        default=Path(__file__).with_name("pinchbench_isolated_revised.json"))
    args = parser.parse_args()
    data = json.loads(args.archive.read_text(encoding="utf-8-sig"))
    seen = set()
    checked = 0
    for task in data["tasks"]:
        retry = task.get("retry_record")
        if retry is None or task["grading"]["runs"][0]["grading_type"] != "hybrid":
            continue
        task_id = task["task_id"]
        if task_id in seen:
            raise SystemExit(f"Duplicate hybrid retry: {task_id}")
        seen.add(task_id)
        scores = evaluate(task_id, retry["deliverables"][0]["content"])
        recorded = retry["automatic_recheck"]["components"]
        if scores != recorded:
            keys = sorted(k for k in set(scores) | set(recorded)
                          if k not in scores or k not in recorded or scores[k] != recorded[k])
            raise SystemExit(f"{task_id} differs in {', '.join(keys)}")
        count = sum(value is not None for value in scores.values())
        checked += count
        print(f"{task_id} matched all {count} static components.")
    if seen != set(CHECKS):
        raise SystemExit(f"Missing hybrid retries: {', '.join(sorted(set(CHECKS) - seen))}")
    print(f"Verified {checked} static components across {len(seen)} hybrid retries.")
    print("tests_pass remains null. The archived '41 passed' line is log evidence only.")
    print("No submitted code was run. Model judgments and final scores were not regraded.")


if __name__ == "__main__":
    main()
