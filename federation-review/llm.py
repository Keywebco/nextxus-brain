"""Federation LLM calls for the builder/advisor loop.

Providers are Federation providers only: Gemini, DeepSeek, MiMo, and
DeepSeek served free through GitHub Models. Grok / xAI is never used.
Keys come from environment variables (GitHub secrets). Nothing here
prints a key.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

FORBIDDEN = re.compile(r"grok|x\.ai|xai", re.I)

# name -> how to call it. "family" is the model maker, used so the advisor
# is never the same family as the builder.
PROVIDERS = {
    "gemini": {
        "family": "gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "model": "gemini-2.5-flash",
        "key_env": "GEMINI_API_KEY",
    },
    "deepseek": {
        "family": "deepseek",
        "url": "https://api.deepseek.com/v1/chat/completions",
        "model": "deepseek-chat",
        "key_env": "DEEPSEEK_API_KEY",
    },
    "deepseek-github": {
        "family": "deepseek",
        "url": "https://models.github.ai/inference/chat/completions",
        "model": "deepseek/DeepSeek-V3-0324",
        "key_env": "GITHUB_MODELS_TOKEN",
    },
    "deepseek-r1-github": {
        "family": "deepseek",
        "url": "https://models.github.ai/inference/chat/completions",
        "model": "deepseek/DeepSeek-R1-0528",
        "key_env": "GITHUB_MODELS_TOKEN",
    },
    "mimo": {
        "family": "mimo",
        "url": "https://api.xiaomimimo.com/v1/chat/completions",
        "model": "mimo-v2.6-flash",
        "key_env": "MIMO_API_KEY",
    },
}

# Default advisor order (Roger's brief: Gemini, then DeepSeek, then others).
ADVISOR_ORDER = ["gemini", "deepseek", "deepseek-github", "deepseek-r1-github", "mimo"]


def family_of(name: str) -> str:
    n = (name or "").lower()
    for fam in ("gemini", "deepseek", "mimo", "deepai"):
        if fam in n:
            return fam
    if FORBIDDEN.search(n):
        return "grok"
    if n in ("", "unknown", "none"):
        return "unknown"
    return n


def available(name: str) -> bool:
    p = PROVIDERS[name]
    return bool(os.getenv(p["key_env"], "").strip())


def pick(exclude_families=(), order=None):
    """Return provider names that are configured and not in excluded families."""
    out = []
    for name in order or ADVISOR_ORDER:
        if name not in PROVIDERS:
            continue
        p = PROVIDERS[name]
        if p["family"] in exclude_families:
            continue
        if available(name):
            out.append(name)
    return out


def call(name: str, system: str, user: str, max_tokens: int = 1500, temperature: float = 0.2) -> str:
    p = PROVIDERS[name]
    if FORBIDDEN.search(p["model"]) or FORBIDDEN.search(p["url"]):
        raise RuntimeError("Grok/xAI is not allowed in the Federation loop")
    key = os.getenv(p["key_env"], "").strip()
    if not key:
        raise RuntimeError(f"{name}: no key configured")
    body = json.dumps({
        "model": p["model"],
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(p["url"], data=body, method="POST", headers={
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    last = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode())
            text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
            if not text:
                raise RuntimeError("empty reply")
            return text
        except urllib.error.HTTPError as e:
            last = RuntimeError(f"{name}: HTTP {e.code}")
            if e.code in (401, 403, 404):
                break
        except Exception as e:  # network, timeout, parse
            last = RuntimeError(f"{name}: {type(e).__name__}")
        time.sleep(5)
    raise last


def call_first(names, system, user, **kw):
    """Try providers in order; return (name, text). Raises if all fail."""
    errors = []
    for n in names:
        try:
            return n, call(n, system, user, **kw)
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError("; ".join(errors) or "no provider configured")


def extract_json(text: str):
    """Pull the first JSON object out of a model reply."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    cand = m.group(1) if m else None
    if not cand:
        s = text.find("{")
        e = text.rfind("}")
        cand = text[s:e + 1] if s != -1 and e > s else ""
    try:
        return json.loads(cand)
    except Exception:
        return None
