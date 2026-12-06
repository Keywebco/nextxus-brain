"""Tiny GitHub REST helper (stdlib only). Token from GH_TOKEN; never printed."""
import json
import os
import urllib.error
import urllib.request

API = "https://api.github.com"


def _req(method, path, body=None, accept="application/vnd.github+json", token=None):
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode() if body is not None else None
    tok = token or os.getenv("GH_TOKEN", "")
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {tok}",
        "Accept": accept,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "federation-advisor",
    })
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode()
            if accept.endswith("diff"):
                return raw
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        msg = e.read().decode()[:300]
        raise RuntimeError(f"GitHub {method} {path} -> {e.code}: {msg}")


def get(path, **kw):
    return _req("GET", path, **kw)


def post(path, body, **kw):
    return _req("POST", path, body, **kw)


def put(path, body, **kw):
    return _req("PUT", path, body, **kw)


def delete(path, **kw):
    return _req("DELETE", path, **kw)


def paged(path, limit=500):
    out, page = [], 1
    sep = "&" if "?" in path else "?"
    while len(out) < limit:
        chunk = get(f"{path}{sep}per_page=100&page={page}")
        items = chunk.get("items", chunk) if isinstance(chunk, dict) else chunk
        if not items:
            break
        out.extend(items)
        if len(items) < 100:
            break
        page += 1
    return out


def ensure_label(repo, name, color="5319e7", desc=""):
    try:
        post(f"/repos/{repo}/labels", {"name": name, "color": color, "description": desc[:100]})
    except RuntimeError as e:
        if "422" not in str(e):
            raise


def add_labels(repo, num, labels):
    for l in labels:
        ensure_label(repo, l, *LABEL_STYLE.get(l, ("5319e7", "")))
    post(f"/repos/{repo}/issues/{num}/labels", {"labels": labels})


def remove_label(repo, num, label):
    try:
        delete(f"/repos/{repo}/issues/{num}/labels/{urllib.request.quote(label)}")
    except RuntimeError:
        pass


LABEL_STYLE = {
    "needs-roger": ("b60205", "Federation loop: Roger's word is needed"),
    "needs-human-merge": ("d93f0b", "Advisor agreed but a person (Chief of Staff) must merge"),
    "advisor:agree": ("0e8a16", "Federation advisor agreed"),
    "advisor:changes": ("fbca04", "Federation advisor asked for changes"),
    "advisor-unavailable": ("c5def5", "No advisor model answered; will retry"),
    "federation-review": ("1d76db", "Goes through the builder/advisor loop"),
    "evolution": ("5319e7", "Evolution rewrite of older content"),
    "autoblog": ("0052cc", "Written by the daily blog writer"),
}
