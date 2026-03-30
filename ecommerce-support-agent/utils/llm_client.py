"""Shared LLM client for Groq API (OpenAI-compatible).

Provides a cached OpenAI client, a chat_completion wrapper with retry logic,
and a JSON response parser with fallback extraction.
"""

import os
import json
import re
import time
import logging

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

_client: OpenAI | None = None

MODEL = "llama-3.3-70b-versatile"
BASE_URL = "https://api.groq.com/openai/v1"


def get_client() -> OpenAI:
    """Return a cached OpenAI client pointed at the Groq API."""
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key or api_key == "your_groq_api_key_here":
            raise ValueError(
                "GROQ_API_KEY not set. Add your key to the .env file."
            )
        _client = OpenAI(base_url=BASE_URL, api_key=api_key)
    return _client


def chat_completion(
    messages: list[dict],
    temperature: float = 0.2,
    max_tokens: int = 2048,
    json_mode: bool = False,
    retries: int = 2,
) -> str:
    """Call Groq chat completion with retry logic.

    Args:
        messages: List of message dicts with 'role' and 'content'.
        temperature: Sampling temperature.
        max_tokens: Max tokens in response.
        json_mode: If True, request JSON output format.
        retries: Number of retry attempts on failure.

    Returns:
        The assistant message content as a string.
    """
    kwargs = {}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    for attempt in range(retries + 1):
        try:
            response = get_client().chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
            content = response.choices[0].message.content
            if response.usage:
                logger.debug(
                    "LLM call: tokens_in=%d tokens_out=%d",
                    response.usage.prompt_tokens,
                    response.usage.completion_tokens,
                )
            return content
        except Exception as e:
            if attempt < retries:
                wait = 2 ** (attempt + 1)
                logger.warning(
                    "LLM call failed (attempt %d/%d), retrying in %ds: %s",
                    attempt + 1,
                    retries + 1,
                    wait,
                    e,
                )
                time.sleep(wait)
            else:
                logger.error("LLM call failed after %d attempts: %s", retries + 1, e)
                raise


class LLMResponseParseError(Exception):
    """Raised when the LLM response cannot be parsed as JSON."""


def parse_json_response(text: str) -> dict:
    """Parse JSON from an LLM response with fallback extraction.

    Tries direct parsing first, then extracts the first JSON object
    from the text if direct parsing fails.
    """
    text = text.strip()

    # Try direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strip markdown code fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", text)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Fallback: extract first JSON object
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    raise LLMResponseParseError(
        f"Could not parse JSON from LLM response: {text[:300]}..."
    )
