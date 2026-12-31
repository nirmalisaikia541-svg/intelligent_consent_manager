"""Hybrid LLM + ML Privacy Policy & Consent Analyzer (Gemini / OpenAI / Offline Fallback)."""

import json
import os
import re
from typing import Dict, List, Optional
from urllib import error, request

from .ml_analyzer import analyze_policy_ml


def _extract_json_object(raw_text: str) -> Optional[Dict]:
    """Safely parse JSON from an LLM response, stripping markdown fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        brace_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace_match:
            try:
                parsed = json.loads(brace_match.group(0))
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _build_llm_prompt(policy_title: str, policy_text: str, ml_report: Dict) -> str:
    """Construct a structured prompt combining policy text with ML risk pre-analysis."""
    return (
        "You are a privacy compliance and consent analyst for Intelligent Consent Manager.\n"
        "Analyze the privacy policy / consent banner below and return ONLY valid JSON with keys:\n"
        '{\n'
        '  "summary": "2-3 sentence plain-English summary for a non-technical user",\n'
        '  "data_collected": ["short bullet 1", "short bullet 2"],\n'
        '  "third_party_sharing": ["short bullet 1"],\n'
        '  "user_rights": ["short bullet 1"],\n'
        '  "recommended_action": "One of: Safe to Accept | Accept Essential Only | Review Carefully | Reject / High Risk"\n'
        '}\n\n'
        f"Policy Title: {policy_title}\n"
        f"ML Pre-Assessment Risk Score: {ml_report['overall_risk_score']}/100 ({ml_report['risk_level']})\n"
        f"ML Dark Patterns Detected: {len(ml_report['dark_patterns'])}\n\n"
        f"Policy Text:\n{policy_text[:6000]}"
    )


def _call_gemini_rest(prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> Optional[Dict]:
    """Call Google Gemini REST API using standard library urllib."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    candidates = body.get("candidates") or []
    if not candidates:
        return None
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts)
    return _extract_json_object(text)


def _call_openai_rest(prompt: str, api_key: str, model: str = "gpt-4o-mini") -> Optional[Dict]:
    """Call OpenAI Chat Completions REST API using standard library urllib."""
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "You analyze privacy policies and reply strictly in JSON."},
            {"role": "user", "content": prompt},
        ],
    }
    req = request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    choices = body.get("choices") or []
    if not choices:
        return None
    text = choices[0].get("message", {}).get("content", "")
    return _extract_json_object(text)


def _offline_heuristic_synthesis(policy_title: str, policy_text: str, ml_report: Dict) -> Dict:
    """Generate plain-English summary and structured highlights locally without an external LLM."""
    lower = policy_text.lower()
    clauses = ml_report["clauses"]
    dark_patterns = ml_report["dark_patterns"]
    score = ml_report["overall_risk_score"]

    data_collected: List[str] = []
    keyword_map = [
        ("email|name|account|username", "Account identity & contact details"),
        ("cookie|session|token", "Cookies and session identifiers"),
        ("location|ip address|gps|geolocation", "Location or IP-derived region data"),
        ("device|browser|operating system|fingerprint", "Device and browser metadata"),
        ("telemetry|analytics|crash|usage|browsing", "Usage analytics and browsing behavior"),
        ("biometric|voice|photo|health", "Sensitive biometric, media, or health records"),
    ]
    for pattern, label in keyword_map:
        if re.search(pattern, lower):
            data_collected.append(label)
    if not data_collected:
        data_collected.append("General service interaction data described in policy text")

    third_party: List[str] = []
    if re.search(r"data broker|ad network|advertis|monetize|sell", lower):
        third_party.append("Shares or monetizes user profiles with external advertising/data-broker networks.")
    elif re.search(r"third[- ]party|partner|affiliate|processor", lower):
        third_party.append("Shares limited data with third-party partners or cloud service processors.")
    else:
        third_party.append("No explicit third-party data broker sharing detected in the provided text.")

    user_rights: List[str] = []
    if re.search(r"withdraw|opt[- ]out|revoke", lower):
        user_rights.append("Mentions an opt-out or consent withdrawal mechanism.")
    else:
        user_rights.append("No clear one-click consent withdrawal mechanism was detected.")
    if re.search(r"delete|erase|export", lower):
        user_rights.append("References data deletion or export rights.")
    else:
        user_rights.append("Account deletion/export instructions are unclear or absent.")

    high_risk_count = sum(1 for c in clauses if c["category"] in {"HIGH_RISK_SHARING", "DARK_PATTERN"})
    if score >= 75 or dark_patterns:
        recommended_action = "Reject / High Risk"
    elif score >= 55:
        recommended_action = "Accept Essential Only"
    elif score >= 32:
        recommended_action = "Review Carefully"
    else:
        recommended_action = "Safe to Accept"

    summary = (
        f"'{policy_title}' received an ML risk score of {score}/100 ({ml_report['risk_level']}). "
        f"Out of {len(clauses)} analyzed clause(s), {high_risk_count} were flagged as high-risk or manipulative, "
        f"with {len(dark_patterns)} dark-pattern indicator(s) detected. Recommended action: {recommended_action}."
    )

    return {
        "summary": summary,
        "data_collected": data_collected,
        "third_party_sharing": third_party,
        "user_rights": user_rights,
        "recommended_action": recommended_action,
    }


def analyze_policy_hybrid(
    *,
    policy_title: str,
    policy_text: str,
    provider: str = "auto",
    api_key: str = "",
) -> Dict:
    """
    Analyze a privacy policy or consent banner using ML + optional LLM (Gemini/OpenAI).
    Always falls back gracefully to offline ML + heuristic synthesis when no API key is set.
    """
    ml_report = analyze_policy_ml(policy_title, policy_text)
    prompt = _build_llm_prompt(ml_report["policy_title"], policy_text, ml_report)

    gemini_key = api_key.strip() if provider == "gemini" and api_key.strip() else os.environ.get("GEMINI_API_KEY", "").strip()
    openai_key = api_key.strip() if provider == "openai" and api_key.strip() else os.environ.get("OPENAI_API_KEY", "").strip()
    if provider == "auto" and api_key.strip():
        # Infer provider from common key prefixes if user pasted a key under auto mode
        if api_key.strip().startswith("AIza"):
            gemini_key = api_key.strip()
        elif api_key.strip().startswith("sk-"):
            openai_key = api_key.strip()

    llm_data: Optional[Dict] = None
    analysis_mode = "ML + Heuristic Fallback"
    llm_error = ""

    if provider in ("auto", "gemini") and gemini_key:
        try:
            llm_data = _call_gemini_rest(prompt, gemini_key)
            if llm_data:
                analysis_mode = "Hybrid ML + Gemini LLM"
        except (error.URLError, error.HTTPError, TimeoutError, ValueError) as exc:
            llm_error = f"Gemini fallback triggered ({exc.__class__.__name__})"

    if llm_data is None and provider in ("auto", "openai") and openai_key:
        try:
            llm_data = _call_openai_rest(prompt, openai_key)
            if llm_data:
                analysis_mode = "Hybrid ML + OpenAI LLM"
        except (error.URLError, error.HTTPError, TimeoutError, ValueError) as exc:
            llm_error = f"OpenAI fallback triggered ({exc.__class__.__name__})"

    if llm_data is None:
        llm_data = _offline_heuristic_synthesis(ml_report["policy_title"], policy_text, ml_report)

    return {
        **ml_report,
        "summary": llm_data.get("summary", ""),
        "data_collected": llm_data.get("data_collected", []),
        "third_party_sharing": llm_data.get("third_party_sharing", []),
        "user_rights": llm_data.get("user_rights", []),
        "recommended_action": llm_data.get("recommended_action", "Review Carefully"),
        "analysis_mode": analysis_mode,
        "llm_note": llm_error,
    }
