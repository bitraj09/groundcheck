"""Behavioral tests for the public evaluation function."""

import json
import subprocess
import sys

import pytest

from checker import evaluate


def verdicts(reference: str, answer: str) -> list[str]:
    return [claim["verdict"] for claim in evaluate(reference, answer)["claims"]]


@pytest.mark.parametrize(("reference", "answer", "expected"), [
    ("Customers can return products within 30 days.", "Customers can return products within 30 days.", ["SUPPORTED"]),
    ("Clients may return items within 30 days.", "Customers can return products within 30 days.", ["SUPPORTED"]),
    ("Premium members receive free shipping.", "Premium members receive overnight shipping.", ["UNSUPPORTED"]),
    ("The cancellation fee is 12 dollars.", "The cancellation fee is 20 dollars.", ["CONTRADICTED"]),
    ("Customers cannot cancel orders.", "Customers can cancel orders.", ["CONTRADICTED"]),
    ("Refunds are not processed daily.", "Refunds are processed daily.", ["CONTRADICTED"]),
    ("Delivery takes 48 hours.", "Delivery takes 2 days.", ["SUPPORTED"]),
    ("Refunds are processed within 7 business days.", "Refunds are processed within 24 hours.", ["UNSUPPORTED"]),
    ("Delivery arrives within 24 hours.", "Delivery arrives within 2 days.", ["SUPPORTED"]),
    ("Only premium members receive free shipping.", "Members receive free shipping.", ["UNSUPPORTED"]),
    ("Customers can return products if unopened.", "Customers can return products.", ["UNSUPPORTED"]),
    ("Customers can return products.", "Saturn has rings.", ["OFF_TOPIC"]),
    ("Shipping is free for members.", "Shipping is not free for members.", ["CONTRADICTED"]),
    ("The return fee is at least 10 dollars.", "The return fee is at least 20 dollars.", ["UNSUPPORTED"]),
    ("Customers can return products within 30 days.", "Customers can return products within 90 days.", ["UNSUPPORTED"]),
    ("Customers can return products within 30 days.", "Customers can return products within 20 days.", ["SUPPORTED"]),
    ("Customers can return products only if sealed.", "Customers can return products if opened.", ["UNSUPPORTED"]),
])
def test_verification(reference: str, answer: str, expected: list[str]) -> None:
    assert verdicts(reference, answer) == expected


def test_multiple_claims_and_report() -> None:
    reference = "Shipping is free. Refunds are processed weekly."
    report = evaluate(reference, "Shipping is free and refunds are processed weekly. Returns are free.")
    assert [claim["verdict"] for claim in report["claims"]] == ["SUPPORTED", "SUPPORTED", "UNSUPPORTED"]
    assert report["overall_verdict"] == "PARTIALLY_SUPPORTED"
    assert report["groundedness_score"] == 0.6667
    assert sum(report["summary"].values()) == report["total_claims"] == 3
    for claim in report["claims"]:
        assert claim["evidence"] is None or claim["evidence"] in reference


def test_adversarial_qualifiers() -> None:
    reference = "All orders qualify for free shipping except international orders."
    assert verdicts(reference, "All orders qualify for free shipping.") == ["UNSUPPORTED"]
    assert verdicts("Customers can return products if not opened.",
                    "Customers cannot return products if opened.") == ["UNSUPPORTED"]
    assert verdicts("Customers can return products if they are not opened.",
                    "Customers cannot return products if they are opened.") == ["UNSUPPORTED"]


def test_following_exception_is_preserved() -> None:
    reference = "Customers can return products. However, this excludes final sale items."
    report = evaluate(reference, "Customers can return products.")
    assert report["claims"][0]["verdict"] == "UNSUPPORTED"
    assert report["claims"][0]["evidence"] == reference


def test_conflicting_reference_and_no_claims() -> None:
    assert verdicts("Shipping is free. Shipping is not free.", "Shipping is free.") == ["UNSUPPORTED"]
    report = evaluate("Shipping is free.", "...")
    assert report["overall_verdict"] == "NO_CLAIMS"
    assert report["groundedness_score"] is None


@pytest.mark.parametrize(("reference", "answer"), [("", "Answer"), ("  ", "Answer"), ("Policy", "\n"), (None, "Answer")])
def test_invalid_inputs(reference, answer) -> None:
    with pytest.raises(ValueError, match="non-empty string"):
        evaluate(reference, answer)


def test_cli_demo_json() -> None:
    result = subprocess.run([sys.executable, "main.py", "--demo", "--json"], capture_output=True, text=True, check=True)
    reports = json.loads(result.stdout)
    assert len(reports) == 3
    assert reports[0]["overall_verdict"] == "SUPPORTED"
    assert reports[1]["overall_verdict"] == "NOT_SUPPORTED"
    assert reports[2]["summary"]["contradicted"] == 1

@pytest.mark.parametrize("reference,answer,expected", [
    ("Fee is $5.", "Fee is \u20ac5.", "UNSUPPORTED"),
    ("Fee is $5.", "Fee is 5 dollars.", "SUPPORTED"),
    ("Fee is $5.", "Fee is $7.", "CONTRADICTED"),
    ("Delivery takes 2 days.", "Delivery takes 3 days.", "CONTRADICTED"),
    ("Shipping is free.", "Refunds take 5 days.", "UNSUPPORTED"),
    ("Is shipping free?", "Shipping is free.", "UNSUPPORTED"),
    ("Fee is $5. Fee is $7.", "Fee is $7.", "UNSUPPORTED"),
    ("Fee is $7. Fee is $5.", "Fee is $7.", "UNSUPPORTED"),
    ("Staff can deliver within 5 days.", "Staff can deliver within 2 days.", "UNSUPPORTED"),
    ("Customers pay merchants.", "Merchants pay customers.", "UNSUPPORTED"),
    ("Refunds are processed within 7 days.", "Refunds are processed within 24 hours.", "UNSUPPORTED"),
])
def test_review_cases(reference, answer, expected):
    assert verdicts(reference, answer) == [expected]


def test_question_only():
    assert evaluate("Shipping is free.", "Is shipping free?")["total_claims"] == 0


def test_eligibility_window_is_not_a_delivery_guarantee():
    reference = "Shipping is free if delivery occurs within 2 days."
    answer = "Shipping is free if delivery occurs within 5 days."
    assert verdicts(reference, answer) == ["UNSUPPORTED"]


def test_compound_reference_keeps_original_evidence():
    policy = "Shipping is free and returns are permitted."
    result = evaluate(policy, policy)
    assert result["summary"]["supported"] == 2
    assert all(row["evidence"] == policy for row in result["claims"])


def test_grouped_currency():
    assert verdicts("Fee is $1,500.", "Fee is $1500. Fee is $15.") == ["SUPPORTED", "CONTRADICTED"]
