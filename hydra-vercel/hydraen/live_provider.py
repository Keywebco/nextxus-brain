"""Live OpenRouter adapter, free-only by Roger Keyserling's Dec 27, 2026 order.

Credential stays in Muse secure connection / env on host. Host route:
OPENROUTER_API_KEY env var set in Vercel/Render/host secret store, never code/chat.

Only OpenRouter models whose IDs end in ``:free`` (plus the ``openrouter/free``
router) may be called. Paid model IDs in OPENROUTER_MODEL, HYDRA_MODELS, or a
constructor argument are ignored/rejected. Every request also carries
``provider.max_price`` of zero for prompt and completion tokens, so OpenRouter
must refuse a priced endpoint instead of charging Roger's key. If every free
model is rate-limited or returns no usable text, the caller falls back to the
zero-key hydra-local-core. There is no paid fallback.
"""
import json, os, sys, time, urllib.request, urllib.error
from provider_router import ProviderReply
from grounding import GROUNDING

# Order checked Dec 27, 2026 against the live OpenRouter catalogue: every ID
# below was listed with prompt price 0 and completion price 0. The first four
# also returned usable text at usage.cost 0 in a direct free-route test; the
# rest are later free fallbacks for upstream rate limits.
# Order re-measured Dec 28, 2026 (faith/pi operational tolerance test):
# Nemotron Nano free answered 388 words in ~15s at cost 0 once reasoning was
# capped; openrouter/free answered 548 words in ~21s. Gemma/GLM were
# rate-limited that day; Liquid returned empty (reasoning ate the whole
# token budget), so it sits last. All IDs remain :free / openrouter/free.
DEFAULT_MODELS = [
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
    "openrouter/free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "z-ai/glm-5.3:free",
    "google/gemma-4-26b-a4b-it:free",
    "recursive/flint-v1.1:free",
    "liquid/lfm-3-1.7b:free",
]
ATTEMPT_TIMEOUT_S = float(os.environ.get("HYDRA_OPENROUTER_TIMEOUT", "18"))
TOTAL_BUDGET_S = float(os.environ.get("HYDRA_OPENROUTER_BUDGET", "20"))


def _valid_model(m):
    m = (m or "").strip()
    return m if m and len(m) <= 120 and all(c.isalnum() or c in "-_./:~" for c in m) else None


def _free_model(m):
    """Return m only when it names a free OpenRouter route; otherwise None."""
    m = _valid_model(m)
    if not m:
        return None
    return m if m == "openrouter/free" or m.endswith(":free") else None


def model_list():
    env_list = [m for m in (_free_model(x) for x in os.environ.get("HYDRA_MODELS", "").split(",")) if m]
    models = env_list or list(DEFAULT_MODELS)
    preferred = _free_model(os.environ.get("OPENROUTER_MODEL"))
    if preferred:
        models = [preferred] + [m for m in models if m != preferred]
    # Final guard: no path through this function can return a paid model.
    return [m for m in models if _free_model(m)] or list(DEFAULT_MODELS)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): raise RuntimeError("redirect refused")


class LiveProvider:
    provider_id = "openrouter"
    interface_version = 1
    free_only = True
    max_price_usd_per_million = {"prompt": 0, "completion": 0}

    def __init__(self, model=None):
        if model is not None and not _free_model(model):
            raise ValueError("Hydra OpenRouter route is free-only; paid model rejected")
        self.models = [_free_model(model)] if model else model_list()
        self.deadline = time.monotonic() + TOTAL_BUDGET_S
        self.last_model = None
        self.last_actual_model = None
        self.last_cost_usd = None
        self.total_cost_usd = 0
        self.failed = set()

    def _ordered(self):
        rest = [m for m in self.models if m not in self.failed]
        if self.last_model and self.last_model in rest:
            rest = [self.last_model] + [m for m in rest if m != self.last_model]
        return rest or list(self.models)

    def _propose_one(self, request, max_units, model, timeout):
        if not _free_model(model):
            raise ValueError("Hydra OpenRouter route is free-only; paid model rejected")
        # Faith/pi tolerance, measured Dec 28, 2026: uncapped reasoning ate
        # the whole 1024-token budget and returned empty/thin answers
        # (finish=length). Cap hidden reasoning at 128 tokens and give the
        # visible answer at least 2048, so the approximation arrives rich
        # inside the operational time tolerance instead of not arriving.
        body = json.dumps({"model": model,
            "messages": [{"role": "system", "content": GROUNDING}, {"role": "user", "content": request}],
            "max_tokens": max(int(max_units), 2048), "temperature": 0.5,
            "reasoning": {"max_tokens": 128, "exclude": True},
            "provider": {"max_price": {"prompt": 0, "completion": 0}}}).encode()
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
        usage = data.get("usage") or {}
        cost = usage.get("cost")
        # max_price should make a nonzero charge impossible. If a provider ever
        # reports one anyway, surface it as a failure rather than hiding it.
        if cost not in (None, 0, 0.0):
            raise RuntimeError(f"free-only route reported nonzero cost: {cost}")
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("provider returned no choices")
        msg = choices[0].get("message") or {}
        text = (msg.get("content") or "").strip()
        if not text:
            raise RuntimeError(f"empty provider reply (finish={choices[0].get('finish_reason')})")
        self.last_actual_model = data.get("model") or model
        self.last_cost_usd = 0 if cost is None else cost
        self.total_cost_usd += self.last_cost_usd
        units = int(usage.get("completion_tokens") or min(max_units, len(text.split())))
        return ProviderReply(text[:15000], self.provider_id, min(units, max_units))

    def propose(self, request, max_units):
        # Each propose phase gets its own time budget. A single deadline set at
        # construction is shared by calculate, recalculate, and variation, so a
        # slow first phase starves the later ones into the local fallback.
        self.deadline = time.monotonic() + TOTAL_BUDGET_S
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
        raise RuntimeError(f"all free OpenRouter models failed: {last}")
