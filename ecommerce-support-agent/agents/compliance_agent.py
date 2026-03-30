"""Compliance / Safety Agent — validates resolution outputs.

Checks for uncited claims, misquoted sources, sensitive data leakage,
policy violations, and tone issues. Blocks resolutions that fail
compliance and requests rewrites.
"""

import json
import logging

from utils.llm_client import chat_completion, parse_json_response

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a Compliance and Safety Agent in an e-commerce customer support system.
Your job is to audit a draft resolution for accuracy, citation integrity,
data safety, and tone quality.

You MUST perform these checks:

1. CITATION VERIFICATION:
   For each citation in the resolution, verify that the "excerpt" closely
   matches or accurately paraphrases text that appears in the corresponding
   retrieved policy chunk. Flag any citation where the quoted text does NOT
   match the actual chunk content.

2. UNCITED CLAIM DETECTION:
   Identify any factual claims about policies, timeframes, dollar amounts,
   percentages, or procedures in the customer_response_draft or rationale
   that do NOT have a corresponding citation. Empathetic statements like
   "I understand your frustration" are NOT factual claims and do NOT need
   citations. Generic customer service language is fine without citations.

3. SENSITIVE DATA LEAKAGE CHECK:
   Flag if the customer_response_draft reveals:
   - Internal system details (chunk IDs, agent names, internal notes)
   - Other customers' information
   - Internal policy rationale not meant for customers
   - Internal ticket IDs or system references

4. TONE CHECK:
   Flag if the customer response contains:
   - Aggressive, dismissive, or condescending language
   - Inappropriately casual tone for a support response
   - Blame directed at the customer

5. POLICY VIOLATION CHECK:
   Flag if the resolution contradicts any of the retrieved policy chunks.
   For example, approving a return outside the return window without
   acknowledging the exception.

SEVERITY LEVELS:
- "blocking": Must be fixed before the resolution can be sent. These include:
  uncited factual claims, misquoted policies, data leakage, policy violations.
- "warning": Should be improved but does not block. These include:
  minor tone issues, style suggestions.

VERDICT:
- "PASS" if there are NO blocking issues.
- "FAIL" if there is at least ONE blocking issue.

Return ONLY valid JSON matching this schema:
{
    "verdict": "PASS | FAIL",
    "issues": [
        {
            "type": "uncited_claim | misquoted_source | data_leakage | tone_violation | policy_contradiction",
            "description": "Specific description of the issue",
            "severity": "blocking | warning",
            "location": "Which part of the resolution has the issue"
        }
    ],
    "score": 0.0 to 1.0,
    "summary": "Brief overall compliance assessment"
}
"""


def check_compliance(
    resolution: dict,
    retrieval_result: dict,
    ticket: dict,
) -> dict:
    """Validate a resolution for compliance.

    Args:
        resolution: Output from the resolution writer agent.
        retrieval_result: Output from the retriever agent with policy chunks.
        ticket: Original ticket for context.

    Returns:
        Dict with: verdict (PASS/FAIL), issues list, score, summary.
    """
    ticket_id = ticket.get("ticket_id", "N/A")
    logger.info("[%s] Running compliance check...", ticket_id)

    # Build the evidence reference for the compliance agent
    evidence_parts = ["RETRIEVED POLICY CHUNKS (ground truth):"]
    for i, chunk in enumerate(retrieval_result.get("chunks", []), 1):
        evidence_parts.append(
            f"\n--- Chunk {i} ---\n"
            f"chunk_id: {chunk['chunk_id']}\n"
            f"doc_title: {chunk['doc_title']}\n"
            f"section: {chunk['section_heading']}\n"
            f"text:\n{chunk['text']}"
        )

    user_message = (
        f"TICKET (ID: {ticket_id}):\n{ticket['ticket_text']}\n\n"
        f"RESOLUTION TO AUDIT:\n{json.dumps(resolution, indent=2)}\n\n"
        f"{chr(10).join(evidence_parts)}"
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]

    response = chat_completion(
        messages=messages,
        temperature=0.1,
        max_tokens=1500,
        json_mode=True,
    )

    result = parse_json_response(response)

    # Normalize
    if result.get("verdict") not in ("PASS", "FAIL"):
        # Default to FAIL if verdict is unclear
        result["verdict"] = "FAIL"

    result.setdefault("issues", [])
    result.setdefault("score", 0.5)
    result.setdefault("summary", "")

    # Ensure verdict matches issues: any blocking issue means FAIL
    has_blocking = any(
        issue.get("severity") == "blocking" for issue in result["issues"]
    )
    if has_blocking and result["verdict"] == "PASS":
        result["verdict"] = "FAIL"
        logger.warning(
            "[%s] Corrected verdict to FAIL due to blocking issues", ticket_id
        )

    logger.info(
        "[%s] Compliance: verdict=%s, score=%.2f, issues=%d",
        ticket_id,
        result["verdict"],
        result["score"],
        len(result["issues"]),
    )
    return result
