"""E-commerce Support Resolution Agent — Main Orchestration Pipeline.

Wires all 4 agents in sequence:
    Ticket Input → Triage Agent → Policy Retriever → Resolution Writer →
    Compliance Agent → Final Output

If Compliance fails → loops back to Resolution Writer (max 2 retries).
If retries exhausted → outputs escalation response.
"""

import json
import logging
import sys
import time

from dotenv import load_dotenv

load_dotenv()

from agents import triage, retrieve, write_resolution, check_compliance

logger = logging.getLogger(__name__)

MAX_COMPLIANCE_RETRIES = 2


def process_ticket(ticket: dict) -> dict:
    """Run the full agent pipeline for a single support ticket.

    Args:
        ticket: Dict with keys:
            - ticket_id: Unique identifier
            - ticket_text: Customer's free-form message
            - order_context: (optional) Dict with order metadata

    Returns:
        Final output dict matching the specification schema:
        {
            classification, clarifying_questions, decision, rationale,
            citations, customer_response_draft, internal_notes,
            compliance_passed, compliance_issues
        }
    """
    start = time.time()
    ticket_id = ticket.get("ticket_id", "UNKNOWN")
    logger.info("=" * 60)
    logger.info("Processing ticket: %s", ticket_id)
    logger.info("=" * 60)

    # Step 1: Triage
    triage_result = triage(ticket)
    logger.info(
        "[%s] Triage complete: %s (confidence=%.2f)",
        ticket_id,
        triage_result["category"],
        triage_result["confidence_score"],
    )

    # Step 2: Retrieve relevant policy chunks
    retrieval_result = retrieve(triage_result, ticket)
    logger.info(
        "[%s] Retrieved %d policy chunks",
        ticket_id,
        len(retrieval_result["chunks"]),
    )

    # Step 3 & 4: Resolution + Compliance loop
    resolution = None
    compliance = None
    compliance_feedback = None
    attempts = 0

    for attempt in range(1, MAX_COMPLIANCE_RETRIES + 2):  # 1, 2, 3
        attempts = attempt

        # Write resolution
        resolution = write_resolution(
            ticket,
            triage_result,
            retrieval_result,
            compliance_feedback=compliance_feedback,
        )

        # Check compliance
        compliance = check_compliance(resolution, retrieval_result, ticket)

        logger.info(
            "[%s] Attempt %d: compliance=%s (score=%.2f)",
            ticket_id,
            attempt,
            compliance["verdict"],
            compliance["score"],
        )

        if compliance["verdict"] == "PASS":
            break

        if attempt <= MAX_COMPLIANCE_RETRIES:
            compliance_feedback = compliance["issues"]
            logger.warning(
                "[%s] Compliance FAILED, retrying (%d/%d)...",
                ticket_id,
                attempt,
                MAX_COMPLIANCE_RETRIES,
            )

    elapsed = time.time() - start

    # Determine final status
    compliance_passed = compliance["verdict"] == "PASS"
    decision = resolution.get("decision", "needs_escalation")

    if not compliance_passed:
        decision = "needs_escalation"

    # Build final output matching specification schema
    output = {
        "ticket_id": ticket_id,
        "classification": {
            "type": triage_result["category"],
            "confidence": triage_result["confidence"],
            "confidence_score": triage_result["confidence_score"],
            "priority": triage_result["priority"],
        },
        "clarifying_questions": triage_result.get("clarifying_questions", []),
        "decision": decision,
        "rationale": resolution.get("rationale", ""),
        "citations": resolution.get("citations", []),
        "customer_response_draft": resolution.get("customer_response_draft", ""),
        "internal_notes": resolution.get("internal_notes", ""),
        "compliance_passed": compliance_passed,
        "compliance_issues": compliance.get("issues", []),
        "metadata": {
            "attempts": attempts,
            "compliance_score": compliance.get("score", 0),
            "processing_time_seconds": round(elapsed, 2),
            "retrieval_query": retrieval_result.get("query_used", ""),
            "chunks_retrieved": len(retrieval_result.get("chunks", [])),
        },
    }

    logger.info(
        "[%s] DONE — decision=%s, compliance=%s, attempts=%d, time=%.1fs",
        ticket_id,
        decision,
        "PASS" if compliance_passed else "FAIL",
        attempts,
        elapsed,
    )
    return output


def main():
    """Entry point — process a demo ticket and print the result."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    )

    # Demo ticket for testing
    sample_ticket = {
        "ticket_id": "DEMO-001",
        "ticket_text": (
            "Hi, I received my laptop 3 days ago and the screen is cracked. "
            "It was clearly damaged during shipping. I want a full refund. "
            "Order #ORD-88234."
        ),
        "order_context": {
            "order_id": "ORD-88234",
            "order_date": "2025-03-15",
            "delivery_date": "2025-03-20",
            "item_category": "electronics",
            "item_name": "ProBook Laptop 15-inch",
            "item_price": 899.99,
            "fulfillment_type": "first_party",
            "shipping_region": "US",
            "order_status": "delivered",
            "payment_method": "credit_card",
        },
    }

    result = process_ticket(sample_ticket)
    print("\n" + "=" * 60)
    print("FINAL OUTPUT")
    print("=" * 60)
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    main()
