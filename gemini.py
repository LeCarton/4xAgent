"""
gemini.py – Shared Gemini REST API client.

Centralizes all LLM API calls: HTTP request, response parsing, and
markdown fence stripping. Used by strategist, specialists, and executor.
"""

import json
import urllib.request
import urllib.error

API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
)


def call(api_key, model, system_prompt, user_parts,
         temperature=0.5, max_tokens=4096, timeout=120):
    """Send a request to the Gemini generateContent endpoint.

    Args:
        api_key:       Gemini API key.
        model:         Model name (e.g. "gemini-3-pro-preview").
        system_prompt: System instruction text.
        user_parts:    List of content parts (text and/or inline_data).
        temperature:   Sampling temperature (0.0–1.0).
        max_tokens:    Maximum output tokens.
        timeout:       HTTP timeout in seconds.

    Returns:
        Parsed JSON dict, or None on failure.
    """
    payload = {
        "contents": [{"role": "user", "parts": user_parts}],
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    url = API_URL.format(model) + "?key=" + api_key
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        print("  ⚠ Gemini API error {}: {}".format(exc.code, error_body[:500]))
        return None
    except Exception as exc:
        print("  ⚠ Gemini request failed: {}".format(exc))
        return None

    # Extract text from response
    try:
        text = body["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        print("  ⚠ Unexpected Gemini response: {}".format(str(body)[:300]))
        return None

    return parse_json(text)


def parse_json(text):
    """Parse a JSON response, stripping markdown code fences if present.

    Returns:
        Parsed dict, or None on parse failure.
    """
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        print("  ⚠ JSON parse error: {}".format(exc))
        print("  Raw: {}".format(text[:500]))
        return None
