"""Live free-model adapter. Credential stays in Muse secure connection / env on host.
Local Muse route: dynamic_credentials surrogate to openrouter.ai only.
Host route: OPENROUTER_API_KEY env var set in Render/host secret store, never code/chat.
Free models only; refuses non-:free except openrouter/free router."""
import json, os, sys, urllib.request, urllib.error
from provider_router import ProviderReply
from grounding import GROUNDING

MODEL = os.environ.get("HYDRA_MODEL", "google/gemma-4-31b-it:free")
if not (MODEL == "openrouter/free" or MODEL.endswith(":free")):
    raise ValueError("free model only in this stage")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): raise RuntimeError("redirect refused")

FALLBACK = [m.strip() for m in os.environ.get("HYDRA_MODELS",
    "google/gemma-4-31b-it:free,z-ai/glm-5.3:free,openrouter/free").split(",") if m.strip()]
class LiveProvider:
    provider_id = "openrouter-free"
    interface_version = 1
    def __init__(self, model=None): self.models = [model] if model else FALLBACK
    def _propose_one(self, request, max_units, model):
        body = json.dumps({"model": model,
            "messages": [{"role":"system","content":GROUNDING},{"role": "user", "content": request}],
            "max_tokens": int(max_units), "temperature": 0.4, "reasoning": {"exclude": True}}).encode()
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
            data=body, headers={"Content-Type": "application/json"})
        key = os.environ.get("OPENROUTER_API_KEY")
        if key:
            req.add_header("Authorization", "Bearer " + key)
        else:
            sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
            from dynamic_credentials import add_surrogate_to_request
            add_surrogate_to_request(req, "custom.openrouter", allowed_hosts=["openrouter.ai"])
        try:
            with urllib.request.build_opener(NoRedirect()).open(req, timeout=90) as r:
                data = json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"provider HTTP {e.code}: {e.read().decode('utf-8','replace')[:300]}")
        msg = data["choices"][0]["message"]
        text = (msg.get("content") or "").strip()
        if not text: raise RuntimeError("empty provider reply")
        units = int((data.get("usage") or {}).get("completion_tokens") or min(max_units, len(text.split())))
        return ProviderReply(text[:15000], self.provider_id, min(units, max_units))

    def propose(self, request, max_units):
        last = None
        for model in self.models:
            if not (model == "openrouter/free" or model.endswith(":free")):
                raise ValueError("free model only in this stage")
            try:
                return self._propose_one(request, max_units, model)
            except Exception as e:
                last = e
        raise RuntimeError(f"all free models failed: {last}")
