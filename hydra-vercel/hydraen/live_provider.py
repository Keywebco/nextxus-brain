"""Live OpenRouter adapter. Credential stays in Muse secure connection / env on host.
Local Muse route: dynamic_credentials surrogate to openrouter.ai only.
Host route: OPENROUTER_API_KEY env var set in Vercel/Render/host secret store, never code/chat.

Dec 26, 2026 routing fix: the old :free-only list failed live (gemma-4-31b and glm-5.3 :free
returned HTTP 429 upstream rate limits, and openrouter/free routed to reasoning models that
spent all 1024 completion tokens thinking and returned empty content). Roger's funded key now
uses fast, verified low-cost models first, with a working :free model as a later fallback.
Model order can be overridden with OPENROUTER_MODEL (tried first) or HYDRA_MODELS (comma list)."""
import json, os, sys, time, urllib.request, urllib.error
from provider_router import ProviderReply
from grounding import GROUNDING

DEFAULT_MODELS = [
    "google/gemini-2.5-flash-lite",        # verified ~0.5-1.0s, very low cost
    "openai/gpt-4.1-nano",                 # verified ~0.9s, very low cost
    "meta-llama/llama-3.3-70b-instruct",   # verified ~0.7-1.1s
    "openai/gpt-4o-mini",                  # verified ~2.2s
    "liquid/lfm-3-1.7b:free",              # verified free fallback, ~3.9s
]
ATTEMPT_TIMEOUT_S = float(os.environ.get("HYDRA_OPENROUTER_TIMEOUT", "9"))
TOTAL_BUDGET_S = float(os.environ.get("HYDRA_OPENROUTER_BUDGET", "24"))


def _valid_model(m):
    m = (m or "").strip()
    return m if m and len(m) <= 120 and all(c.isalnum() or c in "-_./:~" for c in m) else None


def model_list():
    env_list = [m for m in (_valid_model(x) for x in os.environ.get("HYDRA_MODELS", "").split(",")) if m]
    models = env_list or list(DEFAULT_MODELS)
    preferred = _valid_model(os.environ.get("OPENROUTER_MODEL"))
    if preferred:
        models = [preferred] + [m for m in models if m != preferred]
    return models


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): raise RuntimeError("redirect refused")


class LiveProvider:
    provider_id = "openrouter"
    interface_version = 1

    def __init__(self, model=None):
        self.models = [model] if model else model_list()
        self.deadline = time.monotonic() + TOTAL_BUDGET_S
        self.last_model = None
        self.failed = set()

    def _ordered(self):
        rest = [m for m in self.models if m not in self.failed]
        if self.last_model and self.last_model in rest:
            rest = [self.last_model] + [m for m in rest if m != self.last_model]
        return rest or list(self.models)

    def _propose_one(self, request, max_units, model, timeout):
        body = json.dumps({"model": model,
            "messages": [{"role": "system", "content": GROUNDING}, {"role": "user", "content": request}],
            "max_tokens": int(max_units), "temperature": 0.4, "reasoning": {"exclude": True}}).encode()
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
            data=body, headers={"Content-Type": "application/json",
                                "HTTP-Referer": "https://nhcf-hydra.vercel.app",
                                "X-Title": "NHCF Hydra"})
        key = os.environ.get("OPENROUTER_API_KEY")
        if key:
            req.add_header("Authorization", "Bearer " + key)
        else:
            sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
            from dynamic_credentials import add_surrogate_to_request
            add_surrogate_to_request(req, "custom.openrouter", allowed_hosts=["openrouter.ai"])
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"provider HTTP {e.code}: {e.read().decode('utf-8','replace')[:300]}")
        if data.get("error"):
            raise RuntimeError(f"provider error: {json.dumps(data['error'])[:300]}")
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("provider returned no choices")
        msg = choices[0].get("message") or {}
        text = (msg.get("content") or "").strip()
        if not text:
            raise RuntimeError(f"empty provider reply (finish={choices[0].get('finish_reason')})")
        units = int((data.get("usage") or {}).get("completion_tokens") or min(max_units, len(text.split())))
        return ProviderReply(text[:15000], self.provider_id, min(units, max_units))

    def propose(self, request, max_units):
        last = None
        for model in self._ordered():
            remaining = self.deadline - time.monotonic()
            if remaining < 1.5:
                last = last or RuntimeError("openrouter time budget exhausted")
                break
            try:
                reply = self._propose_one(request, max_units, model, min(ATTEMPT_TIMEOUT_S, remaining))
                self.last_model = model
                return reply
            except Exception as e:
                last = e
                self.failed.add(model)
        raise RuntimeError(f"all OpenRouter models failed: {last}")
