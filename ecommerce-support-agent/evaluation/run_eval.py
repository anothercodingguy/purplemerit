"""Evaluation runner — processes all 20 test tickets through the pipeline.

Computes metrics:
    - Citation coverage rate
    - Unsupported claim rate (flagged by compliance agent)
    - Correct escalation rate (for conflict + not-in-policy cases)
    - Per-ticket result table
    - 3 full example transcripts
"""

import json
import logging
import sys
import time
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from evaluation.test_cases import TEST_CASES
from main import process_ticket

logger = logging.getLogger(__name__)


def run_evaluation() -> dict:
    """Run all test cases through the full pipeline.

    Returns:
        Dict with results, metrics, and example transcripts.
    """
    results = []
    total = len(TEST_CASES)

    for i, test_case in enumerate(TEST_CASES, 1):
        ticket_id = test_case["ticket_id"]
        print(f"\n[{i}/{total}] Processing {ticket_id}: {test_case['description']}")
        print("-" * 60)

        try:
            result = process_ticket(test_case)
            result["_test_meta"] = {
                "expected_decision": test_case["expected_decision"],
                "expected_escalation": test_case["expected_escalation"],
                "case_type": test_case["case_type"],
                "description": test_case["description"],
            }
            results.append(result)
            print(
                f"  Decision: {result['decision']} "
                f"(expected: {test_case['expected_decision']})"
            )
            print(f"  Compliance: {'PASS' if result['compliance_passed'] else 'FAIL'}")
            print(f"  Citations: {len(result['citations'])}")
        except Exception as e:
            logger.error("[%s] Failed: %s", ticket_id, e, exc_info=True)
            results.append(
                {
                    "ticket_id": ticket_id,
                    "decision": "error",
                    "compliance_passed": False,
                    "citations": [],
                    "compliance_issues": [],
                    "metadata": {"error": str(e)},
                    "_test_meta": {
                        "expected_decision": test_case["expected_decision"],
                        "expected_escalation": test_case["expected_escalation"],
                        "case_type": test_case["case_type"],
                        "description": test_case["description"],
                    },
                }
            )
            print(f"  ERROR: {e}")

        # Rate limiting for Groq free tier
        if i < total:
            print("  Waiting 3s for rate limiting...")
            time.sleep(3)

    metrics = compute_metrics(results)

    # Select 3 example transcripts
    examples = select_example_transcripts(results)

    return {
        "total_cases": total,
        "results": results,
        "metrics": metrics,
        "example_transcripts": examples,
    }


def compute_metrics(results: list[dict]) -> dict:
    """Compute evaluation metrics from pipeline results."""
    total = len(results)
    if total == 0:
        return {}

    # Citation coverage: % of responses with at least 1 citation
    has_citations = sum(1 for r in results if len(r.get("citations", [])) > 0)
    citation_coverage = has_citations / total

    # Unsupported claim rate: from compliance issues
    total_issues = 0
    uncited_claims = 0
    for r in results:
        issues = r.get("compliance_issues", [])
        total_issues += len(issues)
        uncited_claims += sum(
            1 for iss in issues if iss.get("type") == "uncited_claim"
        )
    unsupported_claim_rate = uncited_claims / total if total > 0 else 0

    # Compliance pass rate
    compliance_passed = sum(1 for r in results if r.get("compliance_passed", False))
    compliance_pass_rate = compliance_passed / total

    # Decision accuracy
    correct_decisions = sum(
        1
        for r in results
        if r.get("decision") == r.get("_test_meta", {}).get("expected_decision")
    )
    decision_accuracy = correct_decisions / total

    # Escalation accuracy for conflict + not-in-policy cases
    escalation_cases = [
        r
        for r in results
        if r.get("_test_meta", {}).get("case_type") in ("conflict", "not_in_policy")
    ]
    if escalation_cases:
        correct_escalations = sum(
            1
            for r in escalation_cases
            if (
                r.get("decision") == "needs_escalation"
                and r.get("_test_meta", {}).get("expected_escalation", False)
            )
        )
        escalation_accuracy = correct_escalations / len(escalation_cases)
    else:
        escalation_accuracy = 0

    # Per case-type breakdown
    by_type = {}
    for case_type in ("standard", "exception", "conflict", "not_in_policy"):
        typed = [r for r in results if r.get("_test_meta", {}).get("case_type") == case_type]
        if typed:
            by_type[case_type] = {
                "count": len(typed),
                "compliance_pass_rate": sum(
                    1 for r in typed if r.get("compliance_passed", False)
                )
                / len(typed),
                "citation_coverage": sum(
                    1 for r in typed if len(r.get("citations", [])) > 0
                )
                / len(typed),
                "decision_accuracy": sum(
                    1
                    for r in typed
                    if r.get("decision")
                    == r.get("_test_meta", {}).get("expected_decision")
                )
                / len(typed),
            }

    return {
        "citation_coverage_rate": round(citation_coverage, 3),
        "unsupported_claim_rate": round(unsupported_claim_rate, 3),
        "compliance_pass_rate": round(compliance_pass_rate, 3),
        "decision_accuracy": round(decision_accuracy, 3),
        "escalation_accuracy": round(escalation_accuracy, 3),
        "by_case_type": by_type,
    }


def select_example_transcripts(results: list[dict]) -> list[dict]:
    """Select 3 example transcripts for display.

    1. Exception handled correctly (perishable case TC-009)
    2. Conflict handled with escalation (EU vs seller TC-015)
    3. Not-in-policy abstention (TC-018)
    """
    examples = []
    target_ids = ["TC-009", "TC-015", "TC-018"]

    for target_id in target_ids:
        for r in results:
            if r.get("ticket_id") == target_id:
                examples.append(r)
                break

    # Fallback: pick first of each type if target IDs not found
    if len(examples) < 3:
        for case_type in ("exception", "conflict", "not_in_policy"):
            if len(examples) >= 3:
                break
            for r in results:
                if (
                    r.get("_test_meta", {}).get("case_type") == case_type
                    and r not in examples
                ):
                    examples.append(r)
                    break

    return examples


def print_transcript(result: dict, index: int):
    """Pretty-print a full agent transcript for one ticket."""
    meta = result.get("_test_meta", {})
    print(f"\n{'=' * 70}")
    print(f"EXAMPLE TRANSCRIPT {index}: {meta.get('description', 'N/A')}")
    print(f"{'=' * 70}")
    print(f"Ticket ID: {result.get('ticket_id', 'N/A')}")
    print(f"Case Type: {meta.get('case_type', 'N/A')}")
    print(f"Expected Decision: {meta.get('expected_decision', 'N/A')}")
    print(f"Actual Decision: {result.get('decision', 'N/A')}")

    classification = result.get("classification", {})
    print(f"\n--- TRIAGE ---")
    print(f"Category: {classification.get('type', 'N/A')}")
    print(f"Confidence: {classification.get('confidence', 'N/A')} ({classification.get('confidence_score', 0):.2f})")
    print(f"Priority: {classification.get('priority', 'N/A')}")

    questions = result.get("clarifying_questions", [])
    if questions:
        print(f"Clarifying Questions: {', '.join(questions)}")

    print(f"\n--- RATIONALE ---")
    print(result.get("rationale", "N/A"))

    print(f"\n--- CITATIONS ({len(result.get('citations', []))}) ---")
    for c in result.get("citations", []):
        print(f"  [{c.get('chunk_id', '?')}] {c.get('doc', '?')} > {c.get('section', '?')}")
        excerpt = c.get("excerpt", "")
        if len(excerpt) > 120:
            excerpt = excerpt[:120] + "..."
        print(f"    \"{excerpt}\"")

    print(f"\n--- CUSTOMER RESPONSE ---")
    print(result.get("customer_response_draft", "N/A"))

    print(f"\n--- INTERNAL NOTES ---")
    print(result.get("internal_notes", "N/A"))

    print(f"\n--- COMPLIANCE ---")
    print(f"Passed: {result.get('compliance_passed', False)}")
    for iss in result.get("compliance_issues", []):
        print(f"  [{iss.get('severity', '?')}] {iss.get('type', '?')}: {iss.get('description', '?')}")

    md = result.get("metadata", {})
    print(f"\n--- METADATA ---")
    print(f"Attempts: {md.get('attempts', '?')}")
    print(f"Processing Time: {md.get('processing_time_seconds', '?')}s")


def print_summary(metrics: dict):
    """Print a formatted metrics summary."""
    print(f"\n{'=' * 70}")
    print("EVALUATION SUMMARY")
    print(f"{'=' * 70}")
    print(f"Citation Coverage Rate:    {metrics.get('citation_coverage_rate', 0):.1%}")
    print(f"Unsupported Claim Rate:    {metrics.get('unsupported_claim_rate', 0):.1%}")
    print(f"Compliance Pass Rate:      {metrics.get('compliance_pass_rate', 0):.1%}")
    print(f"Decision Accuracy:         {metrics.get('decision_accuracy', 0):.1%}")
    print(f"Escalation Accuracy:       {metrics.get('escalation_accuracy', 0):.1%}")

    by_type = metrics.get("by_case_type", {})
    if by_type:
        print(f"\n{'Case Type':<20} {'Count':>6} {'Compliance':>12} {'Citations':>12} {'Decisions':>12}")
        print("-" * 62)
        for ct, m in by_type.items():
            print(
                f"{ct:<20} {m['count']:>6} "
                f"{m['compliance_pass_rate']:>11.1%} "
                f"{m['citation_coverage']:>11.1%} "
                f"{m['decision_accuracy']:>11.1%}"
            )


def print_results_table(results: list[dict]):
    """Print per-ticket result table."""
    print(f"\n{'=' * 70}")
    print("PER-TICKET RESULTS")
    print(f"{'=' * 70}")
    print(
        f"{'Ticket':<10} {'Decision':<20} {'Citations':>10} "
        f"{'Compliance':>12} {'Escalated':>10}"
    )
    print("-" * 62)
    for r in results:
        ticket_id = r.get("ticket_id", "?")
        decision = r.get("decision", "?")
        citations = len(r.get("citations", []))
        compliance = "PASS" if r.get("compliance_passed", False) else "FAIL"
        escalated = "Yes" if decision == "needs_escalation" else "No"
        print(
            f"{ticket_id:<10} {decision:<20} {citations:>10} "
            f"{compliance:>12} {escalated:>10}"
        )


def main():
    """Run the full evaluation suite."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    )

    print("=" * 70)
    print("E-COMMERCE SUPPORT AGENT — EVALUATION SUITE")
    print(f"Running {len(TEST_CASES)} test tickets through the full pipeline")
    print("=" * 70)

    eval_result = run_evaluation()

    # Print per-ticket results table
    print_results_table(eval_result["results"])

    # Print metrics summary
    print_summary(eval_result["metrics"])

    # Print 3 example transcripts
    for i, example in enumerate(eval_result["example_transcripts"], 1):
        print_transcript(example, i)

    # Save full results to file
    output_path = PROJECT_ROOT / "evaluation" / "eval_results.json"
    # Remove _test_meta for clean output
    clean_results = []
    for r in eval_result["results"]:
        clean = {k: v for k, v in r.items() if k != "_test_meta"}
        clean_results.append(clean)

    with open(output_path, "w") as f:
        json.dump(
            {
                "metrics": eval_result["metrics"],
                "results": clean_results,
            },
            f,
            indent=2,
        )
    print(f"\nFull results saved to: {output_path}")


if __name__ == "__main__":
    main()
