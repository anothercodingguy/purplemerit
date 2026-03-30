"""Resolution Writer Agent — drafts customer-facing resolutions.

Uses the ticket, triage classification, and retrieved policy chunks to
generate a structured resolution. STRICT RULE: every factual claim must
be backed by a citation from the retrieved evidence.
"""

import json
import logging

from utils.llm_client import chat_completion, parse_json_response

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a Resolution Writer Agent in an e-commerce customer support system.
Your job is to draft a professional, empathetic resolution for a customer
support ticket using ONLY the provided policy evidence.

STRICT RULES:
1. You MUST base every factual policy claim on the provided policy excerpts.
2. If the policies do not cover the customer's situation, you MUST set
   "decision" to "needs_escalation" and explain why in the rationale.
3. For each policy claim, provide a citation with the exact chunk_id and
   a direct quote or close paraphrase from the policy text.
4. NEVER fabricate policy details, timeframes, amounts, or procedures
   that are not in the provided evidence.
5. The customer_response_draft must be professional and empathetic.
   - Acknowledge the customer's concern first.
   - Explain the decision clearly using policy references (but do NOT
     mention chunk IDs or internal system details to the customer).
   - Provide clear next steps.
6. Internal notes are for support agents only and should NOT appear in
   the customer response.

DECISION OPTIONS:
- "approve": The customer's request is fully supported by policy.
- "deny": The customer's request is clearly against policy.
- "partial": Part of the request can be fulfilled.
- "needs_escalation": The policy does not clearly cover this case, or the
  case involves conflicts between policies, or falls outside documented
  procedures.

Return ONLY valid JSON matching this schema:
{
    "decision": "approve | deny | partial | needs_escalation",
    "rationale": "Policy-based explanation of the decision",
    "citations": [
        {
            "doc": "document title",
            "section": "section heading",
            "chunk_id": "chunk identifier",
            "excerpt": "exact or close-paraphrase quote from the policy"
        }
    ],
    "customer_response_draft": "Professional, empathetic customer-facing message",
    "internal_notes": "Notes for support agents (not visible to customer)",
    "escalation_needed": false
}
"""


def _build_evidence_block(retrieval_result: dict) -> str:
    """Format retrieved policy chunks as numbered evidence for the prompt."""
    if not retrieval_result.get("chunks"):
        return "NO POLICY EVIDENCE FOUND. You must set decision to 'needs_escalation'."

    parts = ["RETRIEVED POLICY EVIDENCE:"]
    for i, chunk in enumerate(retrieval_result["chunks"], 1):
        parts.append(
            f"\n--- Evidence {i} ---\n"
            f"chunk_id: {chunk['chunk_id']}\n"
            f"doc_title: {chunk['doc_title']}\n"
            f"section: {chunk['section_heading']}\n"
            f"relevance_score: {chunk['relevance_score']}\n"
            f"text:\n{chunk['text']}"
        )
    return "\n".join(parts)


def write_resolution(
    ticket: dict,
    triage_result: dict,
    retrieval_result: dict,
    compliance_feedback: list[dict] | None = None,
) -> dict:
    """Draft a resolution for a customer support ticket.

    Args:
        ticket: Original ticket with ticket_text and order_context.
        triage_result: Output from the triage agent.
        retrieval_result: Output from the retriever agent with policy chunks.
        compliance_feedback: Optional list of issues from a previous
            compliance check, used for retry attempts.

    Returns:
        Dict with: decision, rationale, citations, customer_response_draft,
        internal_notes, escalation_needed.
    """
    ticket_id = ticket.get("ticket_id", "N/A")
    logger.info("[%s] Running resolution writer...", ticket_id)

    # Build user message
    parts = [
        f"SUPPORT TICKET (ID: {ticket_id})",
        f"Customer Message: {ticket['ticket_text']}",
    ]

    if ticket.get("order_context"):
        parts.append(f"Order Context: {json.dumps(ticket['order_context'], indent=2)}")

    parts.append(
        f"\nTRIAGE CLASSIFICATION:\n"
        f"Category: {triage_result.get('category', 'unknown')}\n"
        f"Confidence: {triage_result.get('confidence', 'unknown')} "
        f"({triage_result.get('confidence_score', 0):.2f})\n"
        f"Priority: {triage_result.get('priority', 'medium')}\n"
        f"Reasoning: {triage_result.get('reasoning', '')}"
    )

    parts.append(f"\n{_build_evidence_block(retrieval_result)}")

    # Add compliance feedback for retry attempts
    if compliance_feedback:
        feedback_text = "\n\nCOMPLIANCE FEEDBACK FROM PREVIOUS ATTEMPT:\n"
        feedback_text += "The following issues were found. Fix them:\n"
        for issue in compliance_feedback:
            feedback_text += (
                f"- [{issue.get('type', 'unknown')}] "
                f"{issue.get('description', 'No description')}\n"
            )
        parts.append(feedback_text)

    user_message = "\n".join(parts)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    response = chat_completion(
        messages=messages,
        temperature=0.3,
        max_tokens=3000,
        json_mode=True,
    )

    result = parse_json_response(response)

    # Normalize and validate
    valid_decisions = {"approve", "deny", "partial", "needs_escalation"}
    if result.get("decision") not in valid_decisions:
        logger.warning(
            "[%s] Invalid decision '%s', defaulting to 'needs_escalation'",
            ticket_id,
            result.get("decision"),
        )
        result["decision"] = "needs_escalation"

    result.setdefault("rationale", "")
    result.setdefault("citations", [])
    result.setdefault("customer_response_draft", "")
    result.setdefault("internal_notes", "")
    result.setdefault("escalation_needed", result["decision"] == "needs_escalation")

    logger.info(
        "[%s] Resolution: decision=%s, citations=%d, escalation=%s",
        ticket_id,
        result["decision"],
        len(result["citations"]),
        result["escalation_needed"],
    )
    return result
