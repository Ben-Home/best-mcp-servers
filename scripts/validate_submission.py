#!/usr/bin/env python3
"""Automated criteria check for submissions (issues) and pull requests.

Uses only the built-in GITHUB_TOKEN. For each GitHub repo it checks:
  exists and public, not archived, not a fork, pushed within the last 6 months, star count.
It posts a comment with the results and labels the issue/PR `meets-criteria` or `needs-review`.

Environment: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_EVENT_NAME, GITHUB_EVENT_PATH.
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.github.com"
TOKEN = os.environ["GITHUB_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]
MARKER = "<!-- best-mcp-servers:auto-check -->"
STAR_MIN = 100
MAX_AGE_DAYS = 183  # about 6 months


def api(method, path, body=None, raw=False):
    url = path if path.startswith("http") else API + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "best-mcp-servers-check")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            txt = r.read().decode()
            return r.status, (txt if raw else (json.loads(txt) if txt else None))
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        try:
            return e.code, json.loads(txt)
        except Exception:
            return e.code, txt


def parse_repo(url):
    if not url:
        return None
    url = url.strip().strip("<>")
    m = re.search(r"github\.com[:/]+([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", url)
    if not m:
        m = re.fullmatch(r"\s*([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)\s*", url)
    if not m:
        return None
    owner, name = m.group(1), m.group(2)
    name = re.sub(r"\.git$", "", name)
    return f"{owner}/{name}"


def field(body, label):
    """Read a '### Label' section from a GitHub issue-form body."""
    m = re.search(r"^###\s+" + re.escape(label) + r"\s*\n+(.*?)(?=^###\s|\Z)", body or "", re.S | re.M)
    if not m:
        return ""
    v = m.group(1).strip()
    return "" if v == "_No response_" else v


def check_repo(full):
    status, r = api("GET", f"/repos/{full}")
    res = {"input": full, "exists": False, "notes": []}
    if status == 404:
        res["notes"].append("Repository not found or not public.")
        return res
    if status != 200:
        res["notes"].append(f"GitHub API returned HTTP {status}; could not check.")
        res["error"] = True
        return res
    res["exists"] = True
    res["full_name"] = r["full_name"]
    res["html_url"] = r["html_url"]
    res["archived"] = bool(r.get("archived"))
    res["fork"] = bool(r.get("fork"))
    res["stars"] = r.get("stargazers_count", 0)
    pushed = r.get("pushed_at")
    res["pushed_at"] = pushed
    if pushed:
        dt = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
        res["recent"] = dt >= datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    else:
        res["recent"] = False
    if r["full_name"].lower() != full.lower():
        res["notes"].append(f"Repo moved or renamed: now `{r['full_name']}`.")
    return res


def evaluate(res, official_claim):
    """Return (passed, reasons)."""
    reasons = []
    if not res["exists"]:
        return False, res["notes"] or ["Repository could not be checked."]
    if res["archived"]:
        reasons.append("Repository is archived.")
    if res["fork"]:
        reasons.append("Repository is a fork.")
    if not res["recent"]:
        reasons.append("No push in the last 6 months.")
    if official_claim is False and res["stars"] < STAR_MIN:
        reasons.append(f"Community server with fewer than {STAR_MIN} stars.")
    return (not reasons), reasons


def yn(v, good_when_true=True):
    ok = v if good_when_true else not v
    return ("✅ Yes" if v else "❌ No") if ok else ("❌ Yes" if v else "✅ No")


def row(name, res, official_claim):
    passed, reasons = evaluate(res, official_claim)
    if not res["exists"]:
        return f"| {name} | `{res['input']}` | ❌ | – | – | – | – |", passed, reasons
    pushed = (res["pushed_at"] or "")[:10]
    cells = [
        name,
        f"[{res['full_name']}]({res['html_url']})",
        "✅ Yes",
        yn(res["archived"], good_when_true=False),
        yn(res["fork"], good_when_true=False),
        f"{'✅' if res['recent'] else '❌'} {pushed}",
        f"{res['stars']:,}",
    ]
    return "| " + " | ".join(cells) + " |", passed, reasons + res["notes"]


def build_comment(items, readme_note=None):
    lines = [MARKER, "### Automated submission check", ""]
    lines.append("| Server | Repository | Exists | Archived | Fork | Pushed in last 6 months | Stars |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    overall = True
    details = []
    for name, res, official in items:
        r, passed, reasons = row(name, res, official)
        lines.append(r)
        if not passed:
            overall = False
        for x in reasons:
            details.append(f"- **{name}:** {x}")
    lines.append("")
    if readme_note:
        lines.append(readme_note)
        lines.append("")
        if readme_note.startswith("❌"):
            overall = False
    if details:
        lines += ["Notes:", *details, ""]
    lines.append("**Result:** " + ("`meets-criteria` (automated checks passed)" if overall else "`needs-review`"))
    lines.append("")
    lines.append(
        "This check only looks at the GitHub repo. A maintainer still reviews the README, install method, "
        "duplicates and official/community status against the [inclusion criteria]"
        f"(https://github.com/{REPO}/blob/main/CONTRIBUTING.md#inclusion-criteria). "
        "Passing does not guarantee a listing."
    )
    return "\n".join(lines), overall


def post_comment(number, text):
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as sf:
            sf.write(text + '
')
    status, comments = api("GET", f"/repos/{REPO}/issues/{number}/comments?per_page=100")
    if status == 200:
        for c in comments:
            if MARKER in (c.get("body") or ""):
                api("PATCH", f"/repos/{REPO}/issues/comments/{c['id']}", {"body": text})
                return
    api("POST", f"/repos/{REPO}/issues/{number}/comments", {"body": text})


def set_label(number, label):
    other = "needs-review" if label == "meets-criteria" else "meets-criteria"
    api("DELETE", f"/repos/{REPO}/issues/{number}/labels/{other}")
    api("POST", f"/repos/{REPO}/issues/{number}/labels", {"labels": [label]})


def handle_issue(ev):
    issue = ev["issue"]
    labels = {l["name"] for l in issue.get("labels", [])}
    if "submission" not in labels:
        print("Issue is not labelled submission; skipping.")
        return
    body = issue.get("body") or ""
    name = field(body, "Server name") or issue.get("title", "Submission")
    repo_url = field(body, "GitHub repo URL")
    official_txt = field(body, "Is this an official vendor server?").lower()
    official = True if official_txt.startswith("yes") else (False if official_txt.startswith("no") else None)
    full = parse_repo(repo_url)
    if not repo_url:
        text = (f"{MARKER}\n### Automated submission check\n\nNo GitHub repo URL was given. "
                "Official vendor-hosted remotes without a public repo are reviewed manually.\n\n**Result:** `needs-review`")
        overall = False
    elif not full:
        text = (f"{MARKER}\n### Automated submission check\n\n`{repo_url}` does not look like a GitHub repository URL.\n\n"
                "**Result:** `needs-review`")
        overall = False
    else:
        text, overall = build_comment([(name, check_repo(full), official)])
    post_comment(issue["number"], text)
    set_label(issue["number"], "meets-criteria" if overall else "needs-review")
    print(f"Issue #{issue['number']}: {'meets-criteria' if overall else 'needs-review'}")


def get_file(path, ref):
    status, r = api("GET", f"/repos/{REPO}/contents/{path}?ref={ref}")
    if status != 200:
        return None
    return base64.b64decode(r["content"]).decode()


def handle_pr(ev):
    pr = ev["pull_request"]
    n = pr["number"]
    status, files = api("GET", f"/repos/{REPO}/pulls/{n}/files?per_page=100")
    changed = {f["filename"] for f in files} if status == 200 else set()
    if not changed & {"data/servers.json", "README.md"}:
        print("PR does not touch data/servers.json or README.md; skipping.")
        return
    head = get_file("data/servers.json", pr["head"]["sha"])
    base = get_file("data/servers.json", pr["base"]["sha"])
    readme = get_file("README.md", pr["head"]["sha"])
    try:
        head_data = json.loads(head) if head else None
    except json.JSONDecodeError as e:
        post_comment(n, f"{MARKER}\n### Automated submission check\n\n❌ `data/servers.json` is not valid JSON: {e}\n\n**Result:** `needs-review`")
        set_label(n, "needs-review")
        return
    base_data = json.loads(base) if base else {"servers": []}
    base_by = {s["slug"]: s for s in base_data.get("servers", [])}
    targets = [s for s in head_data.get("servers", []) if base_by.get(s["slug"]) != s]

    readme_note = None
    if readme is not None:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import generate_readme  # noqa: E402  (pure renderer, from the base branch)
        expected = generate_readme.render(head_data)
        readme_note = ("✅ `README.md` matches `data/servers.json`." if readme == expected
                       else "❌ `README.md` does not match `data/servers.json`. Run `python3 scripts/generate_readme.py` and commit the result.")

    items = []
    manual = []
    for s in targets:
        full = parse_repo(s.get("repo"))
        if not full:
            manual.append(s["name"])
            continue
        items.append((s["name"], check_repo(full), bool(s.get("official"))))
    if not targets:
        text = f"{MARKER}\n### Automated submission check\n\nNo added or changed entries found in `data/servers.json`."
        if readme_note:
            text += "\n\n" + readme_note
        post_comment(n, text)
        return
    if items:
        text, overall = build_comment(items, readme_note)
    else:
        text, overall = f"{MARKER}\n### Automated submission check\n\n", True
        if readme_note:
            overall = not readme_note.startswith("❌")
            text += readme_note + "\n\n"
    if manual:
        text += "\n\nNo GitHub repo (manual review): " + ", ".join(manual)
        overall = False
    post_comment(n, text)
    set_label(n, "meets-criteria" if overall else "needs-review")
    print(f"PR #{n}: {'meets-criteria' if overall else 'needs-review'}")


def main():
    ev = json.load(open(os.environ["GITHUB_EVENT_PATH"]))
    kind = os.environ["GITHUB_EVENT_NAME"]
    if kind == "issues":
        handle_issue(ev)
    elif kind in ("pull_request", "pull_request_target"):
        handle_pr(ev)
    else:
        print(f"Unsupported event {kind}")


if __name__ == "__main__":
    main()
