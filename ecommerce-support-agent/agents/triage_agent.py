"""Triage Agent — classifies incoming support tickets.

Takes a raw ticket and optional order context, classifies the issue type,
assigns a confidence score, and generates clarifying questions if needed.
"""

import json
import logging

from utils.llm_client import chat_completion, parse_json_response

logger = logging.getLogger(__name__)

CATEGORIES = [
    "returns",
    "cancellation",
    "shipping",
    "promotions",
    "dispute",
    "marketplace",
    "regional_compliance",
    "fraud",
    "perishables",
    "electronics",
    "apparel_hygiene",
    "escalation",
    "other",
]

SYSTEM_PROMPT = f"""\
You are a Triage Agent in an e-commerce customer support system.
Your job is to classify incoming support tickets into the correct category,
assign a confidence level, determine priority, and identify any missing
information that would help resolve the issue.

Valid categories: {json.dumps(CATEGORIES)}

Classification guidelines:
- Choose the MOST SPECIFIC category that applies. For example, a return
  request for electronics should be "electronics", not "returns".
- If the ticket mentions a marketplace/third-party seller, use "marketplace".
- If the customer cites regional consumer rights (EU, UK, etc.), use
  "regional_compliance".
- If the issue involves spoiled/melted food, use "perishables".
- If the issue involves hygiene items or apparel-specific concerns, use
  "apparel_hygiene".
- Use "other" ONLY if no category fits at all.

Confidence guidelines:
- "high" (0.85-1.0): Clear, unambiguous issue with sufficient detail.
- "medium" (0.6-0.84): Likely category but some ambiguity or missing context.
- "low" (0.0-0.59): Unclear, multiple possible categories, or insufficient info.

Priority guidelines:
- "urgent": Safety issue, legal/regulatory, high-value fraud, or explicit
  time pressure.
- "high": Financial dispute, chargeback, damaged/missing item over $100.
- "medium": Standard return, cancellation, or shipping inquiry.
- "low": General questions, promo inquiries, feedback.

If confidence is below 0.8, generate 1-3 clarifying questions that would
help resolve the ambiguity.

Return ONLY valid JSON matching this schema:
{{
    "category": "string (one of the valid categories)",
    "confidence": "string (high/medium/low)",
    "confidence_score": "number (0.0-1.0)",
    "priority": "string (urgent/high/medium/low)",
    "clarifying_questions": ["string (up to 3 questions, empty if confidence is high)"],
    "reasoning": "string (brief explanation of classification)"
}}
"""


def triage(ticket: dict) -> dict:
    """Classify a support ticket and return structured triage output.

    Args:
        ticket: Dict with keys: ticket_id, ticket_text, order_context (optional).
            ticket_text is the customer's free-form message.
            order_context is a JSON-serializable dict with order metadata.

    Returns:
        Dict with: category, confidence, confidence_score, priority,
        clarifying_questions, reasoning.
    """
    # Build user message with ticket text and order context
    parts = [f"Support Ticket (ID: {ticket.get('ticket_id', 'N/A')})"]
    parts.append(f"\nCustomer Message:\n{ticket['ticket_text']}")

    if ticket.get("order_context"):
        parts.append(f"\nOrder Context:\n{json.dumps(ticket['order_context'], indent=2)}")

    user_message = "\n".join(parts)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    logger.info("[%s] Running triage agent...", ticket.get("ticket_id", "N/A"))
    response = chat_completion(
        messages=messages,
        temperature=0.1,
        max_tokens=512,
        json_mode=True,
    )

    result = parse_json_response(response)

    # Validate and normalize
    if result.get("category") not in CATEGORIES:
        logger.warning(
            "Triage returned unknown category '%s', defaulting to 'other'",
            result.get("category"),
        )
        result["category"] = "other"

    # Ensure all expected fields
    result.setdefault("confidence", "medium")
    result.setdefault("confidence_score", 0.7)
    result.setdefault("priority", "medium")
    result.setdefault("clarifying_questions", [])
    result.setdefault("reasoning", "")

    logger.info(
        "[%s] Triage result: category=%s, confidence=%s (%.2f), priority=%s",
        ticket.get("ticket_id", "N/A"),
        result["category"],
        result["confidence"],
        result["confidence_score"],
        result["priority"],
    )
    return result
