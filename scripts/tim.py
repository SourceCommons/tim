#!/usr/bin/env python3
"""TIM (Team Intelligence Model) — single tool, no dependencies (standard library only).

Markdown notes are canonical. Everything this script writes to index/ can be
rebuilt. No command sends data anywhere except the Git repository (`save`
pushes to `origin`).

Usage: python3 scripts/tim.py [--root DIR] <command> …   (help: -h)
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((REPO / "schema" / "types.json").read_text(encoding="utf-8"))
NS = json.loads((REPO / "schema" / "notes.json").read_text(encoding="utf-8"))
TYPES = SCHEMA["note_types"]
LIMITS = SCHEMA["limits"]
CONF = SCHEMA["confidentiality_levels"]
AUTO_START = "<!-- tim:auto:start -->"
AUTO_END = "<!-- tim:auto:end -->"
FM_RE = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
H2 = re.compile(r"^## (.+?)\s*$")
STRUCT = re.compile(r"^\s*([-*+]\s|\d+[.)]\s|\|)")
TABLE_SEP = re.compile(r"^\|\s*:?-{3,}")
TBC = "*(to be confirmed)*"
FILTERING = ".filtering"   # outside Git: confidential documents being read, deleted by "finish"
# What must never enter the repository (checked by `capture` and `check`): obvious secrets and identifiers.
SECRET_RES = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key"),
    (re.compile(r"\b(?:ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}\b"), "GitHub token"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "API key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS key"),
    (re.compile(r"\b(?:xox[abpr])-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    (re.compile(r"(?i)\b(?:password|passwd|pwd|passcode)\s*[:=]\s*\S+"), "password"),
    (re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}\b"), "IBAN"),
]


# ---------------------------------------------------------------- utilities

def now():
    forced = os.environ.get("TIM_NOW")
    if forced:
        return datetime.datetime.fromisoformat(forced)
    return datetime.datetime.now().astimezone().replace(microsecond=0)


def today():
    return now().date().isoformat()


def sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-") or "untitled"


def count_words(text):
    """A word = a run of non-space characters containing at least one letter or digit."""
    return sum(1 for tok in text.split() if any(ch.isalnum() for ch in tok))


def as_list(v):
    if isinstance(v, list):
        return v
    return [v] if v else []


# ---------------------------------------------------------------- front matter

def _scalar(s):
    s = s.strip()
    if s in ("", "~", "null"):
        return ""
    if s[0] == '"':
        try:
            return json.loads(s)
        except ValueError:
            return s.strip('"')
    if s[0] == "'" and s[-1] == "'" and len(s) > 1:
        return s[1:-1]
    return s


def parse_fm(text):
    """YAML subset: `key: value`, `key: [a, b]`, or a block list with "-"."""
    meta, key = {}, None
    for raw in text.split("\n"):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^\s+-\s*(.*)$", raw) or (re.match(r"^-\s+(.*)$", raw) if key else None)
        if m and key is not None:
            if not isinstance(meta[key], list):
                meta[key] = []
            meta[key].append(_scalar(m.group(1)))
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", raw)
        if not m:
            raise ValueError(f"unreadable front matter line: {raw!r}")
        key, val = m.group(1), m.group(2).strip()
        if val.startswith("["):
            try:
                meta[key] = [str(x) for x in json.loads(val)]
            except ValueError:
                meta[key] = [_scalar(x) for x in val.strip("[]").split(",") if x.strip()]
        else:
            meta[key] = _scalar(val)
    return meta


def dump_fm(meta):
    out = []
    for k, v in meta.items():
        if isinstance(v, list):
            out.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
        else:
            v = str(v)
            plain = re.match(r"^[\w][\w .,'’()/+-]*$", v) and ": " not in v and not v.endswith(":")
            out.append(f"{k}: {v if plain else json.dumps(v, ensure_ascii=False)}")
    return "\n".join(out)


def read_doc(path):
    text = Path(path).read_text(encoding="utf-8")
    m = FM_RE.match(text)
    if not m:
        raise ValueError("missing YAML front matter")
    return parse_fm(m.group(1)), m.group(2).lstrip("\n")


def write_doc(path, meta, body):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(f"---\n{dump_fm(meta)}\n---\n\n{body.strip()}\n", encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- reading the repository

def note_paths(root):
    for info in TYPES.values():
        d = root / info["dir"]
        if d.is_dir():
            for p in sorted(d.rglob("*.md")):
                if p.name.lower() != "readme.md":
                    yield p


def load_notes(root):
    notes, errors = [], []
    for p in note_paths(root):
        rel = p.relative_to(root).as_posix()
        try:
            meta, body = read_doc(p)
        except (ValueError, OSError) as e:
            errors.append(f"{rel}: {e}")
            continue
        notes.append({"meta": meta, "body": body, "path": p, "rel": rel})
    return notes, errors


def load_docs(root, sub, prefix):
    out, d = [], root / sub
    if d.is_dir():
        for p in sorted(d.rglob(prefix + "*.md")):
            if "attachments" in p.relative_to(d).parts:
                continue
            try:
                meta, body = read_doc(p)
            except (ValueError, OSError) as e:
                meta, body = {"id": p.stem, "_error": str(e)}, ""
            out.append({"meta": meta, "body": body, "path": p, "rel": p.relative_to(root).as_posix()})
    return out


def load_inputs(root):
    return load_docs(root, "inbox", "in-")


def load_history(root):
    return load_docs(root, "history", "run-")


def qfile(root):
    return root / "questions" / "questions.jsonl"


def load_questions(root):
    f = qfile(root)
    if not f.exists():
        return []
    return [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_questions(root, qs):
    f = qfile(root)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in qs), encoding="utf-8")


def strip_code(text):
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def local_links(text):
    for href in LINK_RE.findall(strip_code(text)):
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("#"):
            continue
        yield href.split("#")[0]


def resolve(root, from_rel, href):
    return Path(os.path.normpath((root / from_rel).parent / href))


def body_note_links(root, note, by_rel):
    ids = []
    for href in local_links(note["body"]):
        try:
            rel = resolve(root, note["rel"], href).relative_to(root).as_posix()
        except ValueError:
            continue
        if rel in by_rel and by_rel[rel] != note["meta"].get("id"):
            ids.append(by_rel[rel])
    return sorted(set(ids))


# ---------------------------------------------------------------- note structure (schema/notes.json)

def _n(s):
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip(" :")


def spec(t):
    return NS["types"].get(t)


def canon_map(sp):
    out = {}
    for s in sp.get("sections", []):
        out[_n(s["title"])] = s["title"]
        for a in s.get("aliases", []):
            out.setdefault(_n(a), s["title"])
    return out


def default_section(sp):
    return next((s["title"] for s in sp.get("sections", []) if s.get("default")), sp.get("sections", [{}])[0].get("title"))


def parse_body(body):
    """(before the title, title, introduction, [[section, lines]])."""
    lines = body.split("\n")
    i, pre = 0, []
    while i < len(lines) and not lines[i].startswith("# "):
        pre.append(lines[i])
        i += 1
    h1 = lines[i][2:].strip() if i < len(lines) else None
    intro, secs, cur, code = [], [], None, False
    for line in lines[i + 1:]:
        if line.lstrip().startswith("```"):
            code = not code
        m = None if code else H2.match(line)
        if m:
            cur = [m.group(1).strip(), []]
            secs.append(cur)
            continue
        (cur[1] if cur else intro).append(line)
    return pre, h1, intro, secs


def blocks(lines):
    out, cur = [], []
    for l in lines:
        if l.strip():
            cur.append(l)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def split_intro(intro):
    """(opening, rest): the opening = paragraphs before the first bullet or table."""
    opening, rest, seen = [], [], False
    for b in blocks(intro):
        if seen:
            rest.append(b)
            continue
        k = next((j for j, l in enumerate(b) if STRUCT.match(l)), None)
        if k is None:
            opening.append(b)
        else:
            if k:
                opening.append(b[:k])
            rest.append(b[k:])
            seen = True
    return opening, rest


def _clean(lines):
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines).strip("\n")).rstrip()


def _demote(lines):
    out, code = [], False
    for l in lines:
        if l.lstrip().startswith("```"):
            code = not code
        out.append("#" + l if not code and re.match(r"^#{2,5} ", l) else l)
    return out


def _promote_first_bullet(rest):
    b = rest[0]
    if not re.match(r"^[-*+]\s", b[0]):
        return None, rest
    j = 1
    while j < len(b) and b[j].startswith((" ", "\t")) and not STRUCT.match(b[j]):
        j += 1
    para = [re.sub(r"^[-*+]\s+", "", b[0])] + [x.strip() for x in b[1:j]]
    left = b[j:]
    return [" ".join(para)], ([left] if left else []) + rest[1:]


def normalize(meta, body):
    """Put a note back into the shape of its type, without losing anything."""
    sp = spec(meta.get("type"))
    if not sp:
        return body
    pre, h1, intro, secs = parse_body(body)
    title = str(meta.get("title", "")).strip()
    if h1 and h1 == title + " " + TBC:
        title = h1
    intro = [l for l in pre if l.strip()] + ([""] if any(l.strip() for l in pre) else []) + intro
    opening, rest = split_intro(intro)
    out = [f"# {title}", ""]
    if sp.get("free"):
        if opening or rest:
            out += [_clean(["\n".join(b) + "\n" for b in opening + rest]), ""]
        for t, lines in secs:
            c = _clean(lines)
            out += [f"## {t}", ""] + ([c, ""] if c else [])
    else:
        cmap, dflt = canon_map(sp), default_section(sp)
        if not opening and rest:
            p, rest = _promote_first_bullet(rest)
            if p:
                opening = [p]
        order = [s["title"] for s in sp["sections"]]
        content = collections.OrderedDict((t, []) for t in order)
        if rest:
            content[dflt] += ["\n".join(b) + "\n" for b in rest]
        last = None
        for t, lines in secs:
            c = cmap.get(_n(t))
            if c:
                content[c] += [""] + lines
                last = c
            else:
                content[last or dflt] += ["", f"### {t}"] + _demote(lines)
        if opening:
            out += [_clean(["\n".join(b) + "\n" for b in opening]), ""]
        for t in order:
            c = _clean(content[t])
            if c:
                out += [f"## {t}", "", c, ""]
    return "\n".join(out).rstrip() + "\n"


def tables(lines):
    out, n, inside = [], 0, False
    for l in lines:
        if l.lstrip().startswith("|"):
            if TABLE_SEP.match(l.strip()):
                inside = True
                continue
            if inside:
                n += 1
        else:
            if inside:
                out.append(n)
            n, inside = 0, False
    if inside:
        out.append(n)
    return out


def check_structure(n):
    """(errors, gaps) in a note's structure."""
    m, rel = n["meta"], n["rel"]
    sp = spec(m.get("type"))
    if not sp:
        return [], []
    errors, gaps = [], []
    pre, h1, intro, secs = parse_body(n["body"])
    if any(l.strip() for l in pre):
        errors.append(f"{rel}: text before the title \"# {m.get('title')}\"")
    if h1 is None:
        errors.append(f"{rel}: title \"# {m.get('title')}\" missing")
    elif h1 not in (str(m.get("title", "")).strip(), str(m.get("title", "")).strip() + " " + TBC):
        errors.append(f"{rel}: title \"# {h1}\" differs from the title field \"{m.get('title')}\"")
    opening, rest = split_intro(intro)
    if not sp.get("free"):
        cmap, order = canon_map(sp), [s["title"] for s in sp["sections"]]
        if rest:
            errors.append(f"{rel}: bullets or table outside any section (put them in \"{default_section(sp)}\")")
        seen = []
        for t, _ in secs:
            c = cmap.get(_n(t))
            if not c:
                errors.append(f"{rel}: section \"{t}\" unknown for this type (sections: {', '.join(order)})")
            elif c != t:
                errors.append(f"{rel}: section \"{t}\" should be renamed \"{c}\"")
            elif t in seen:
                errors.append(f"{rel}: section \"{t}\" duplicated")
            elif seen and order.index(t) < order.index(seen[-1]):
                errors.append(f"{rel}: section \"{t}\" out of order (order: {', '.join(order)})")
            if c and c not in seen:
                seen.append(c)
    if not errors and normalize(m, n["body"]) != n["body"]:
        errors.append(f"{rel}: formatting to fix (run \"normalize\")")
    if not opening:
        gaps.append(("opening", rel, sp.get("opening", "")))
    if m.get("long_table") != "yes":
        for t, lines in [("(introduction)", intro)] + [(t, l) for t, l in secs]:
            big = [x for x in tables(lines) if x > NS["limits"]["table_rows"]]
            if big:
                gaps.append(("table", rel, f"section \"{t}\": table of {max(big)} rows; make it a note of its own"))
    return errors, gaps


def guide_text(t):
    sp = spec(t)
    if not sp:
        return f"Unknown type \"{t}\"."
    out = [f"Structure of a \"{t}\" note ({TYPES[t]['label']}):", "  # Title", f"  Opening: {sp.get('opening', '')}"]
    if sp.get("free"):
        out.append("  Sections: free (## …), short, one idea per section.")
    for s in sp.get("sections", []):
        out.append(f"  ## {s['title']}{' (default)' if s.get('default') else ''} — {s['contains']}")
    return "\n".join(out)


# ---------------------------------------------------------------- gaps and freshness

def review_due(m):
    """Review date passed: explicit `review_by`, otherwise `updated` + review_months for active notes."""
    if m.get("status") in ("archived", "superseded"):
        return None
    d = m.get("review_by")
    if not d and m.get("updated"):
        try:
            u = datetime.date.fromisoformat(str(m["updated"]))
        except ValueError:
            return None
        y, mo = divmod(u.month - 1 + LIMITS["review_months"], 12)
        d = datetime.date(u.year + y, mo + 1, min(u.day, 28)).isoformat()
    return d if d and str(d) < today() else None


def find_gaps(root, notes, with_review=False):
    """Structural gaps; with with_review, also notes due for review (date-dependent: never in index/)."""
    res = {"opening": [], "table": [], "owner": [], "review": []}
    for n in notes:
        for kind, rel, detail in check_structure(n)[1]:
            res[kind].append((rel, detail))
        m = n["meta"]
        d = review_due(m) if with_review else None
        if d:
            res["review"].append((n["rel"], f"due for review since {d}"))
        if m.get("type") in ("process", "policy", "tool") and not m.get("owner"):
            res["owner"].append((n["rel"], "no owner"))
    return res


GAP_TITLES = {"opening": "Notes without an opening sentence", "table": "Hand-written tables that are too long",
              "owner": "Processes, policies and tools without an owner", "review": "Notes due for review"}


def gaps_md(res):
    lines = ["# Gaps", "", "_Generated by `scripts/tim.py index` — do not edit by hand._", ""]
    total = 0
    for k, items in res.items():
        if not items:
            continue
        total += len(items)
        lines += [f"## {GAP_TITLES[k]} ({len(items)})", ""]
        lines += [f"- [{rel}](../{rel}) — {d}" for rel, d in items]
        lines.append("")
    if not total:
        lines.append("No gaps.")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- index

OVERVIEW_SEED = """# Overview

Short entry point to the organization's memory. The hand-kept part summarizes current
priorities; the rest is generated. Size limit: `schema/types.json`.

## Current priorities (kept by hand)

- (nothing yet)

## Waiting for a decision (kept by hand)

- (nothing yet)

""" + AUTO_START + "\n" + AUTO_END + "\n"


def build_index(root):
    notes, _ = load_notes(root)
    by_rel = {n["rel"]: n["meta"].get("id", "") for n in notes}
    out_links = {n["meta"].get("id", ""): sorted(set(as_list(n["meta"].get("links"))) | set(body_note_links(root, n, by_rel))) for n in notes}
    used_by = {}
    for src, targets in out_links.items():
        for t in targets:
            used_by.setdefault(t, set()).add(src)
    entries, topics = [], {}
    for n in notes:
        m = n["meta"]
        e = {"id": m.get("id", ""), "path": n["rel"], "title": m.get("title", ""), "type": m.get("type", ""),
             "confidentiality": m.get("confidentiality", ""), "aliases": as_list(m.get("aliases")),
             "keywords": as_list(m.get("keywords")), "topics": as_list(m.get("topics")),
             "summary": m.get("summary", ""), "owner": m.get("owner", ""),
             "links": out_links.get(m.get("id", ""), []), "used_by": sorted(used_by.get(m.get("id", ""), [])),
             "status": m.get("status", ""), "updated": m.get("updated", ""),
             "hash": sha(n["path"].read_bytes())[:16]}
        if m.get("type") == "source":
            e["trust"] = m.get("trust", "")
        entries.append(e)
        for t in e["topics"]:
            topics.setdefault(t, []).append(e)
    entries.sort(key=lambda e: e["id"])
    files = {"index/catalog.jsonl": "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries)}
    for t, es in sorted(topics.items()):
        lines = [f"# Topic: {t}", "", "_Generated by `scripts/tim.py index` — do not edit by hand._", ""]
        for e in sorted(es, key=lambda e: (e["type"], norm(e["title"]))):
            s = f" — {e['summary']}" if e["summary"] else ""
            lines.append(f"- [{e['title']}](../../{e['path']}) · {e['type']} · {e['status']}{s}")
        files[f"index/topics/{slugify(t)}.md"] = "\n".join(lines) + "\n"
    gaps = find_gaps(root, notes)
    files["index/gaps.md"] = gaps_md(gaps)

    inputs, hist, qs = load_inputs(root), load_history(root), load_questions(root)
    per_type = collections.Counter(e["type"] for e in entries)
    detail = ", ".join(f"{TYPES[t]['label'].lower()} {c}" for t, c in per_type.items() if t in TYPES)
    auto = ["## Status (generated)", "", f"- Notes: {len(entries)}" + (f" ({detail})" if detail else "")]
    auto.append(f"- Pending inputs: {sum(1 for i in inputs if i['meta'].get('status') != 'processed')}")
    auto.append(f"- Interrupted runs: {sum(1 for h in hist if h['meta'].get('status') == 'in-progress')}")
    auto.append(f"- [Gaps](gaps.md): {sum(len(v) for v in gaps.values())}")
    states = collections.Counter(q.get("state") for q in qs)
    auto.append("- Questions: " + (", ".join(f"{c} {s}" for s, c in sorted(states.items())) or "none"))
    todo = [e for e in entries if e["status"] == "to-verify"]
    prop = [e for e in entries if e.get("trust") == "proposed"]
    if todo:
        auto += ["", "### Notes to verify", ""] + [f"- [{e['title']}](../{e['path']})" for e in todo]
    if prop:
        auto += ["", "### Sources whose qualification awaits a decision", ""] + [f"- [{e['title']}](../{e['path']})" for e in prop]
    auto += ["", "### Topics", ""]
    auto += [f"- [{t}](topics/{slugify(t)}.md) — {len(es)} note(s)" for t, es in sorted(topics.items())] or ["- (no topics yet)"]
    block = AUTO_START + "\n" + "\n".join(auto) + "\n" + AUTO_END
    ov = root / "index" / "overview.md"
    text = ov.read_text(encoding="utf-8") if ov.exists() else OVERVIEW_SEED
    if AUTO_START in text and AUTO_END in text:
        a, b = text.index(AUTO_START), text.index(AUTO_END) + len(AUTO_END)
        text = text[:a] + block + text[b:]
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    files["index/overview.md"] = text
    return files


def index_diff(root):
    files = build_index(root)
    stale = [rel for rel, c in files.items() if not (root / rel).exists() or (root / rel).read_text(encoding="utf-8") != c]
    td = root / "index" / "topics"
    if td.is_dir():
        stale += [p.relative_to(root).as_posix() + " (obsolete)" for p in td.glob("*.md") if p.relative_to(root).as_posix() not in files]
    return files, stale


def write_index(root):
    files, _ = index_diff(root)
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.read_text(encoding="utf-8") != content:
            p.write_text(content, encoding="utf-8")
    td = root / "index" / "topics"
    if td.is_dir():
        for p in td.glob("*.md"):
            if p.relative_to(root).as_posix() not in files:
                p.unlink()


def read_catalog(root):
    f = root / "index" / "catalog.jsonl"
    if not f.exists():
        return []
    return [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]


# ---------------------------------------------------------------- checks

def q_level(q):
    return q.get("level") or "reflective"


def q_words_ok(level, n):
    lo, hi = LIMITS["question_simple_words"] if level == "simple" else LIMITS["question_words"]
    return lo <= n <= hi, f"between {lo} and {hi} words"


def checked_md_files(root):
    skip = {".git", "inbox", "templates", "examples", "tests", "scripts"}
    for p in sorted(root.rglob("*.md")):
        parts = p.relative_to(root).parts
        if parts[0] in skip or any(x.startswith(".") for x in parts[:-1]):
            continue
        yield p


def secret_hits(text):
    return [label for rx, label in SECRET_RES if rx.search(text)]


def run_check(root):
    errors, warns = [], []
    notes, errs = load_notes(root)
    errors += errs
    inputs, hist, qs = load_inputs(root), load_history(root), load_questions(root)
    input_ids = {i["meta"].get("id") for i in inputs}
    seen = {}
    for n in notes:
        m, rel = n["meta"], n["rel"]
        for k in SCHEMA["note_required"]:
            if k not in m or (m[k] == "" and k not in ("provenance", "links")):
                errors.append(f"{rel}: missing required field \"{k}\"")
        t = m.get("type", "")
        if t not in TYPES:
            errors.append(f"{rel}: unknown type \"{t}\"")
        else:
            if not str(m.get("id", "")).startswith(TYPES[t]["prefix"] + "-"):
                errors.append(f"{rel}: the id must start with \"{TYPES[t]['prefix']}-\"")
            if not rel.startswith(TYPES[t]["dir"] + "/"):
                errors.append(f"{rel}: a \"{t}\" note must be in {TYPES[t]['dir']}/")
        if m.get("status") and m["status"] not in SCHEMA["note_statuses"]:
            errors.append(f"{rel}: unknown status \"{m['status']}\"")
        if m.get("confidentiality") and m["confidentiality"] not in CONF:
            errors.append(f"{rel}: unknown confidentiality \"{m['confidentiality']}\" ({', '.join(CONF)})")
        for k in ("provenance", "links", "aliases", "keywords", "topics"):
            if k in m and not isinstance(m[k], list):
                errors.append(f"{rel}: \"{k}\" must be a list")
        if m.get("review_by") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(m["review_by"])):
            errors.append(f"{rel}: review_by must be a YYYY-MM-DD date")
        i = m.get("id")
        if i in seen:
            errors.append(f"duplicate id \"{i}\": {seen[i]} and {rel}")
        seen[i] = rel
    ids = set(seen)
    by_rel = {n["rel"]: n["meta"].get("id", "") for n in notes}
    for n in notes:
        m, rel = n["meta"], n["rel"]
        for i in as_list(m.get("provenance")):
            if i not in input_ids:
                errors.append(f"{rel}: unknown provenance \"{i}\" (no input in inbox/)")
        declared = set(as_list(m.get("links")))
        for i in declared:
            if i not in ids:
                errors.append(f"{rel}: link to a missing note \"{i}\"")
        for i in body_note_links(root, n, by_rel):
            if i not in declared:
                errors.append(f"{rel}: the text links to \"{i}\", which is missing from the links field")
        if m.get("type") == "source":
            trust = m.get("trust", "")
            if trust not in SCHEMA["source_trust"]:
                errors.append(f"{rel}: unknown trust \"{trust}\"")
            if not (m.get("url") or m.get("reference")):
                errors.append(f"{rel}: a source needs \"url\" or \"reference\"")
            if trust in SCHEMA["source_trust_explicit"]:
                if m.get("trust_declared_in") not in input_ids:
                    errors.append(f"{rel}: \"{trust}\" requires trust_declared_in = the input where it was stated explicitly")
                if not m.get("trust_scope"):
                    errors.append(f"{rel}: \"{trust}\" requires a scope (trust_scope)")
            if trust == "proposed" and not m.get("trust_proposed"):
                errors.append(f"{rel}: \"proposed\" requires the proposal text (trust_proposed)")
        errors += check_structure(n)[0]
    for p in list(note_paths(root)) + [i["path"] for i in inputs] + [qfile(root)]:
        if p.exists():
            for label in secret_hits(p.read_text(encoding="utf-8")):
                errors.append(f"{p.relative_to(root).as_posix()}: appears to contain a secret ({label}) — remove it before saving")
    for p in checked_md_files(root):
        rel = p.relative_to(root).as_posix()
        for href in local_links(p.read_text(encoding="utf-8")):
            if not resolve(root, rel, href).exists():
                errors.append(f"{rel}: broken link → {href}")
    hist_by_input = {h["meta"].get("input"): h for h in hist}
    seen_in = set()
    for i in inputs:
        m, rel = i["meta"], i["rel"]
        if m.get("_error"):
            errors.append(f"{rel}: {m['_error']}")
            continue
        if m.get("id") in seen_in:
            errors.append(f"duplicate input \"{m.get('id')}\"")
        seen_in.add(m.get("id"))
        if m.get("status") not in SCHEMA["input_statuses"]:
            errors.append(f"{rel}: unknown input status \"{m.get('status')}\"")
        if sha(i["body"].strip()) != m.get("sha256"):
            errors.append(f"{rel}: the input text was modified (hash differs)")
        for a, h in zip(as_list(m.get("attachments")), as_list(m.get("attachment_sha256"))):
            ap = root / a
            if not ap.exists():
                errors.append(f"{rel}: missing attachment → {a}")
            elif sha(ap.read_bytes()) != h:
                errors.append(f"{rel}: modified attachment → {a}")
        if m.get("mode") == "filtering" and m.get("status") == "processed" and (root / FILTERING / m["id"]).exists():
            errors.append(f"{rel}: confidential document still present in {FILTERING}/ after processing")
        if m.get("status") == "processed":
            h = hist_by_input.get(m.get("id"))
            if not h or h["meta"].get("status") != "done":
                errors.append(f"{rel}: marked processed without a finished run in history/")
    for h in hist:
        m, rel = h["meta"], h["rel"]
        if m.get("input") not in input_ids:
            errors.append(f"{rel}: unknown input \"{m.get('input')}\"")
        if m.get("status") not in SCHEMA["processing_statuses"]:
            errors.append(f"{rel}: unknown run status")
        for i in as_list(m.get("notes")):
            if i not in ids:
                errors.append(f"{rel}: unknown note \"{i}\"")
        if m.get("status") == "in-progress":
            warns.append(f"{rel}: interrupted run, to resume (begin {m.get('input')})")
    seen_q, seen_t = set(), set()
    for q in qs:
        qid = q.get("id", "?")
        if qid in seen_q:
            errors.append(f"duplicate question \"{qid}\"")
        seen_q.add(qid)
        key = norm(q.get("text", ""))
        if key in seen_t:
            errors.append(f"{qid}: duplicate question text")
        seen_t.add(key)
        ok, want = q_words_ok(q_level(q), count_words(q.get("text", "")))
        if not ok:
            errors.append(f"{qid}: length out of bounds, expected {want} ({q_level(q)})")
        if q.get("theme") not in SCHEMA["question_themes"]:
            errors.append(f"{qid}: unknown theme \"{q.get('theme')}\"")
        if q.get("state") not in SCHEMA["question_states"]:
            errors.append(f"{qid}: unknown state \"{q.get('state')}\"")
        if not q.get("reason"):
            errors.append(f"{qid}: missing reason")
        for i in q.get("notes", []):
            if i not in ids:
                errors.append(f"{qid}: unknown linked note \"{i}\"")
        if q.get("state") == "answered" and q.get("answer_input") not in input_ids:
            errors.append(f"{qid}: answered without a recorded answer input")
    ready = sum(1 for q in qs if q.get("state") == "ready")
    if notes and ready < LIMITS["question_reserve"]:
        warns.append(f"question reserve: {ready} ready out of {LIMITS['question_reserve']} targeted — to replenish")
    _, stale = index_diff(root)
    errors += [f"stale index: {s} (run \"index\")" for s in stale]
    ov = root / "index" / "overview.md"
    if ov.exists() and len(ov.read_text(encoding="utf-8")) > LIMITS["overview_chars"]:
        errors.append(f"index/overview.md exceeds {LIMITS['overview_chars']} characters: condense it")
    return errors, warns


# ---------------------------------------------------------------- commands: reading

def cmd_init(root, args):
    for info in TYPES.values():
        (root / info["dir"]).mkdir(parents=True, exist_ok=True)
    for d in ("inbox/attachments", "history", "questions", "reviews", "index/topics"):
        (root / d).mkdir(parents=True, exist_ok=True)
    if not qfile(root).exists():
        qfile(root).write_text("", encoding="utf-8")
    write_index(root)
    print(f"Memory initialized in {root}")


def cmd_index(root, args):
    write_index(root)
    print(f"Index rebuilt: {len(read_catalog(root))} note(s).")


def cmd_check(root, args):
    errors, warns = run_check(root)
    for w in warns:
        print("WARNING", w)
    for e in errors:
        print("ERROR", e)
    print("OK" if not errors else f"{len(errors)} error(s).")
    return 1 if errors else 0


def match_score(e, terms):
    fields = [e["title"], " ".join(e["aliases"]), " ".join(e["keywords"]), " ".join(e["topics"]), e["summary"], e["id"]]
    weights = [5, 4, 3, 2, 1, 5]
    hay = [norm(f) for f in fields]
    whole = norm(" ".join(terms))
    exact = 20 if whole in [norm(x) for x in [e["title"], e["id"]] + e["aliases"]] else 0
    score, hit_all = exact, True
    for t in terms:
        t = norm(t)
        s = sum(w for h, w in zip(hay, weights) if t in h)
        hit_all &= s > 0
        score += s
    return score, hit_all


def catalog(root):
    return read_catalog(root) or [json.loads(l) for l in build_index(root)["index/catalog.jsonl"].splitlines() if l.strip()]


def cmd_find(root, args):
    res = []
    for e in catalog(root):
        if args.type and e["type"] != args.type:
            continue
        s, all_ = match_score(e, args.terms)
        if s and (all_ or args.any):
            res.append((s, e))
    res.sort(key=lambda x: (-x[0], x[1]["title"]))
    for _, e in res[:args.limit]:
        print(f"{e['id']}  {e['path']}  [{e['type']}, {e['confidentiality']}] {e['title']}" + (f" — {e['summary']}" if e["summary"] else ""))
    if not res:
        print("No matching note (try --any, an alias or a shorter word).")


def allowed(conf, maxi):
    return CONF.index(conf if conf in CONF else "restricted") <= CONF.index(maxi)


def cmd_brief(root, args):
    """A note plus a summary of its neighbors: the context to give an AI on a topic."""
    cat = {e["id"]: e for e in catalog(root)}
    target = cat.get(args.query)
    if not target:
        scored = sorted(((match_score(e, args.query.split())[0], e) for e in cat.values()), key=lambda x: -x[0])
        target = scored[0][1] if scored and scored[0][0] else None
    if not target:
        sys.exit("No note found.")
    if not allowed(target["confidentiality"], args.max):
        sys.exit(f"{target['id']} is \"{target['confidentiality']}\": above the requested level (--max {args.max}).")
    print((root / target["path"]).read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip())
    near = [cat[i] for i in dict.fromkeys(target["links"] + target["used_by"]) if i in cat and allowed(cat[i]["confidentiality"], args.max)]
    if near:
        print("\n## Related notes\n")
        for e in near:
            print(f"- {e['title']} ({e['type']}, `{e['path']}`)" + (f" — {e['summary']}" if e["summary"] else ""))


def cmd_bundle(root, args):
    """All active notes up to a confidentiality level, in a single Markdown file (for an AI without repository access)."""
    notes, _ = load_notes(root)
    keep = [n for n in notes if allowed(n["meta"].get("confidentiality", ""), args.max)
            and n["meta"].get("status") not in ("archived", "superseded")]
    keep.sort(key=lambda n: (list(TYPES).index(n["meta"]["type"]) if n["meta"].get("type") in TYPES else 99, norm(n["meta"].get("title", ""))))
    out = [f"# Organization memory (TIM) — \"{args.max}\" export", "",
           f"_Generated on {today()} by `scripts/tim.py bundle --max {args.max}`; {len(keep)} note(s). Do not edit: the repository is the source._", ""]
    for n in keep:
        body = re.sub(r"^# ", "## ", n["body"].strip(), count=1)
        body = re.sub(r"\n## ", "\n### ", body)
        body = re.sub(r"\[([^\]]*)\]\((?![a-zA-Z][a-zA-Z0-9+.-]*:)[^)\s]+\)", r"\1", body)   # internal links: text only
        out += [body, "", f"_`{n['meta']['id']}` · {n['meta'].get('type')} · {n['meta'].get('confidentiality')} · updated {n['meta'].get('updated')}_", ""]
    text = "\n".join(out).rstrip() + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"{len(keep)} note(s) written to {args.out}.")
    else:
        print(text)


def cmd_audit(root, args):
    """Gaps, including notes whose review date has passed."""
    notes, _ = load_notes(root)
    total = 0
    for k, items in find_gaps(root, notes, with_review=True).items():
        if items:
            total += len(items)
            print(f"{GAP_TITLES[k]}: {len(items)}")
            for rel, d in items[:args.limit]:
                print(f"  - {rel} — {d}")
    print(f"{total} gap(s).")


def cmd_guide(root, args):
    for t in ([args.type] if args.type else list(NS["types"])):
        print(guide_text(t) + "\n")


def cmd_where(root, args):
    """Which notes a text names (titles, aliases) and their sections."""
    notes, _ = load_notes(root)
    hits = []
    for n in notes:
        m = n["meta"]
        for x in [m.get("title", "")] + as_list(m.get("aliases")):
            if x and len(x) >= 3 and re.search(r"(?<![\w’'-])" + re.escape(x) + r"(?![\w-])", args.text, re.I):
                hits.append(n)
                break
    for n in hits:
        sp = spec(n["meta"]["type"]) or {}
        secs = [s["title"] for s in sp.get("sections", [])]
        print(f"{n['meta']['id']}  {n['rel']}  — {n['meta'].get('title')}" + (f"  sections: {', '.join(secs)}" if secs else "  free sections"))
    if not hits:
        print("No note is named in this text: search with \"find\", otherwise create one with \"new\" (see \"guide\").")
    print("Reminder: one fact, one place; pick the section with \"guide <type>\".")


def cmd_titles(root, args):
    for e in catalog(root):
        print(f"{e['id']}\t{e['type']}\t{e['title']}")


# ---------------------------------------------------------------- commands: writing

def new_id(root, prefix):
    existing = {n["meta"].get("id") for n in load_notes(root)[0]}
    while True:
        i = f"{prefix}-{secrets.token_hex(3)}"
        if i not in existing:
            return i


def cmd_new(root, args):
    if args.type not in TYPES:
        sys.exit(f"Unknown type. Types: {', '.join(TYPES)}")
    if args.confidentiality not in CONF:
        sys.exit(f"Unknown confidentiality. Levels: {', '.join(CONF)}")
    info = TYPES[args.type]
    path = root / info["dir"] / (slugify(args.slug or args.title) + ".md")
    if path.exists():
        sys.exit(f"Already exists: {path.relative_to(root)}")
    tpl = (REPO / "templates" / ("source.md" if args.type == "source" else "note.md")).read_text(encoding="utf-8")
    nid = args.id or new_id(root, info["prefix"])
    tpl = tpl.replace("{{id}}", nid).replace("{{type}}", args.type).replace("{{date}}", today())
    tpl = tpl.replace("confidentiality: internal", f"confidentiality: {args.confidentiality}")
    tpl = tpl.replace("title: {{title}}", "title: " + json.dumps(args.title, ensure_ascii=False)).replace("{{title}}", args.title)
    tpl = re.sub(r"\n<!--.*?-->\n", "\n", tpl, flags=re.S)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(tpl, encoding="utf-8")
    print(f"{nid} {path.relative_to(root).as_posix()}")
    print(guide_text(args.type))


def do_capture(root, text, channel="agent", attachments=(), answers="", author="", received=None):
    body = text.strip()
    att = []
    for a in attachments:
        ap = Path(a).expanduser()
        if not ap.is_file():
            raise SystemExit(f"Attachment not accessible to this process: {a} — nothing was recorded.")
        att.append((ap, sha(ap.read_bytes())))
    if not body and not att:
        raise SystemExit("Empty input: nothing to record.")
    hits = secret_hits(body)
    if hits:
        raise SystemExit(f"Refused: the input appears to contain a secret ({', '.join(hits)}). Remove it, or use --filter.")
    body = body or "(input without text: see the attachment)"
    h = sha(body)
    att_h = sorted(x[1] for x in att)
    for i in load_inputs(root):
        if (i["meta"].get("sha256") == h and sorted(as_list(i["meta"].get("attachment_sha256"))) == att_h
                and str(i["meta"].get("answers") or "") == str(answers or "")):
            return i["meta"]["id"], i["rel"], True
    when = received or now()
    iid = f"in-{when.strftime('%Y%m%d')}-{sha(h + ''.join(att_h) + (answers or ''))[:8]}"
    meta = {"id": iid, "type": "input", "received": when.isoformat(), "channel": channel, "status": "pending", "sha256": h}
    if author:
        meta["author"] = author
    if answers:
        meta["answers"] = answers
    stored, hashes, refused = [], [], []
    for ap, ah in att:
        if ap.stat().st_size > LIMITS["attachment_bytes"]:
            refused.append(f"{ap.name} ({ap.stat().st_size} bytes, sha256 {ah[:16]})")
            continue
        dest = root / "inbox" / "attachments" / f"{iid}--{re.sub(r'[^A-Za-z0-9._-]+', '-', ap.name)}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ap, dest)
        stored.append(dest.relative_to(root).as_posix())
        hashes.append(ah)
    if stored:
        meta["attachments"], meta["attachment_sha256"] = stored, hashes
    if refused:
        meta["attachments_not_stored"] = refused
    path = root / "inbox" / when.strftime("%Y") / f"{iid}.md"
    write_doc(path, meta, body)
    write_index(root)
    return iid, path.relative_to(root).as_posix(), False


def do_capture_filtering(root, text, files, channel, answers="", author=""):
    """Filter mode: the document never enters the repository; only its hash is kept."""
    srcs = [Path(f).expanduser() for f in files]
    for s in srcs:
        if not s.is_file():
            raise SystemExit(f"File not accessible to this process: {s} — nothing was recorded.")
    parts = ([("text.txt", text.strip().encode("utf-8"))] if text.strip() else []) + [(s.name, s.read_bytes()) for s in srcs]
    if not parts:
        raise SystemExit("Empty input: nothing to record.")
    hashes = sorted(sha(b) for _, b in parts)
    desc = [f"{Path(n).suffix.lstrip('.') or 'text'}, {len(b) // 1024 + 1} KB" for n, b in parts]
    body = f"Document submitted in filter mode ({'; '.join(desc)}). It is not kept: only what was extracted from it appears in the notes."
    for i in load_inputs(root):
        if sorted(as_list(i["meta"].get("filtering_sha256"))) == hashes:
            return i["meta"]["id"], i["rel"], True
    when = now()
    iid = f"in-{when.strftime('%Y%m%d')}-{sha(''.join(hashes))[:8]}"
    tmp = root / FILTERING / iid
    tmp.mkdir(parents=True, exist_ok=True)
    for k, (n, b) in enumerate(parts):
        (tmp / f"{k + 1}-{re.sub(r'[^A-Za-z0-9._-]+', '-', n)}").write_bytes(b)
    for s in srcs:
        s.unlink()
    meta = {"id": iid, "type": "input", "received": when.isoformat(), "channel": channel, "status": "pending",
            "mode": "filtering", "filtering_sha256": hashes, "sha256": sha(body)}
    if author:
        meta["author"] = author
    if answers:
        meta["answers"] = answers
    path = root / "inbox" / when.strftime("%Y") / f"{iid}.md"
    write_doc(path, meta, body)
    write_index(root)
    return iid, path.relative_to(root).as_posix(), False


def cmd_capture(root, args):
    if args.file:
        text = Path(args.file).read_text(encoding="utf-8")
    elif args.text is not None:
        text = args.text
    elif args.attach or sys.stdin.isatty():
        text = ""   # attachments only: do not wait for text
    else:
        text = sys.stdin.read()
    if args.filter:
        if args.file:
            Path(args.file).unlink()
        iid, rel, dup = do_capture_filtering(root, text, args.attach or [], args.channel, args.answers or "", args.by or "")
        print(f"{iid} {rel}" + (" (already captured: no duplicate created)" if dup else f" — read the document in {FILTERING}/{iid}/, deleted by \"finish\""))
        return
    iid, rel, dup = do_capture(root, text, args.channel, args.attach or [], args.answers or "", args.by or "")
    print(f"{iid} {rel}" + (" (already captured: no duplicate created)" if dup else ""))
    if not dup:
        m, _ = read_doc(root / rel)
        for r in as_list(m.get("attachments_not_stored")):
            print(f"WARNING attachment too large, not stored in Git: {r}")


def find_input(root, iid):
    for i in load_inputs(root):
        if i["meta"].get("id") == iid:
            return i
    sys.exit(f"Unknown input: {iid}")


def hist_path(root, iid):
    return root / "history" / iid[3:7] / f"run-{iid[3:]}.md"


def cmd_begin(root, args):
    inp = find_input(root, args.input)
    hp = hist_path(root, args.input)
    if hp.exists():
        m, _ = read_doc(hp)
        if m.get("status") == "done":
            print(f"ALREADY PROCESSED {m['id']} — notes: {', '.join(as_list(m.get('notes'))) or 'none'}. Do not rewrite anything.")
            return 0
        print(f"RESUMING {m['id']} (started {m.get('started')}) — check the notes already modified before continuing.")
        return 0
    meta = {"id": f"run-{args.input[3:]}", "type": "run", "input": args.input,
            "started": now().isoformat(), "status": "in-progress", "notes": []}
    write_doc(hp, meta, f"Processing of input [{args.input}]({os.path.relpath(inp['path'], hp.parent)}) in progress.")
    write_index(root)
    print(f"STARTED {meta['id']} {hp.relative_to(root).as_posix()}")
    if inp["meta"].get("mode") == "filtering":
        print(f"FILTER MODE: document in {FILTERING}/{args.input}/ — extract only what is allowed (AGENTS.md, \"Filter mode\").")


def cmd_finish(root, args):
    inp = find_input(root, args.input)
    hp = hist_path(root, args.input)
    if not hp.exists():
        sys.exit("No run started: use \"begin\" first.")
    meta, _ = read_doc(hp)
    notes, _ = load_notes(root)
    by_id = {n["meta"].get("id"): n for n in notes}
    ids = [x for x in (args.notes or "").split(",") if x]
    for i in ids:
        if i not in by_id:
            sys.exit(f"Unknown note: {i} — run not closed.")
    for i in ids:
        n = by_id[i]
        b = normalize(n["meta"], n["body"])
        if b != n["body"]:
            write_doc(n["path"], n["meta"], b)
            print(f"Reformatted: {n['rel']}")
    meta.update({"status": "done", "finished": now().isoformat(), "notes": ids})
    if args.uncertain:
        meta["uncertainties"] = args.uncertain
    body = [f"Input: [{args.input}]({os.path.relpath(inp['path'], hp.parent)})", "", "## Summary", "", args.summary, ""]
    if ids:
        body += ["## Notes touched", ""] + [f"- [{by_id[i]['meta'].get('title', i)}]({os.path.relpath(by_id[i]['path'], hp.parent)}) (`{i}`)" for i in ids] + [""]
    if args.uncertain:
        body += ["## Uncertainties and pending approvals", ""] + [f"- {u}" for u in args.uncertain] + [""]
    write_doc(hp, meta, "\n".join(body))
    im, ib = inp["meta"], inp["body"]
    im["status"] = "processed"
    write_doc(inp["path"], im, ib)
    if im.get("answers"):
        qs = load_questions(root)
        for q in qs:
            if q["id"] == im["answers"]:
                q.update({"state": "answered", "answered": today(), "answer_input": im["id"]})
        save_questions(root, qs)
    write_index(root)
    if im.get("mode") == "filtering":
        shutil.rmtree(root / FILTERING / im["id"], ignore_errors=True)
        print("Filtered document deleted.")
    print(f"DONE {meta['id']} — still to be saved with \"save\".")


def normalize_all(root, quiet=False):
    notes, _ = load_notes(root)
    done = []
    for n in notes:
        b = normalize(n["meta"], n["body"])
        if b != n["body"]:
            write_doc(n["path"], n["meta"], b)
            done.append(n["rel"])
    if not quiet:
        for r in done:
            print("Reformatted:", r)
        print(f"{len(done)} note(s) reformatted.")
    return done


def cmd_normalize(root, args):
    normalize_all(root)
    write_index(root)


def cmd_mv(root, args):
    old, new = (root / args.old).resolve(), (root / args.new).resolve()
    if not old.is_file():
        sys.exit(f"Not found: {args.old}")
    if new.exists():
        sys.exit(f"Already exists: {args.new}")

    def rewrite(text, from_dir_old, from_dir_new, moved):
        def fix(m):
            href = m.group(1)
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith("#"):
                return m.group(0)
            path, _, frag = href.partition("#")
            target = Path(os.path.normpath(from_dir_old / path))
            if target == old:
                target = new
            elif not moved:
                return m.group(0)
            rel = os.path.relpath(target, from_dir_new).replace(os.sep, "/")
            return m.group(0).replace(f"({href})", f"({rel}{'#' + frag if frag else ''})")
        return LINK_RE.sub(fix, text)

    new.parent.mkdir(parents=True, exist_ok=True)
    new.write_text(rewrite(old.read_text(encoding="utf-8"), old.parent, new.parent, True), encoding="utf-8")
    old.unlink()
    n = 0
    for p in root.rglob("*.md"):
        if ".git" in p.parts or p == new or (root / "inbox") in p.parents:
            continue
        t = p.read_text(encoding="utf-8")
        t2 = rewrite(t, p.parent, p.parent, False)
        if t2 != t:
            p.write_text(t2, encoding="utf-8")
            n += 1
    write_index(root)
    print(f"Moved; links fixed in {n} file(s).")


# ---------------------------------------------------------------- Git

def git(root, *a):
    e = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true")
    return subprocess.run(["git", "-C", str(root)] + list(a), capture_output=True, text=True, env=e)


def git_state(root, fetch=False):
    st = {"repo": git(root, "rev-parse", "--show-toplevel").returncode == 0}
    if not st["repo"]:
        return st
    st["branch"] = git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    st["dirty"] = [l for l in git(root, "status", "--porcelain", "--", ".").stdout.splitlines() if l.strip()]
    st["remote"] = git(root, "remote", "get-url", "origin").returncode == 0
    st["ahead"] = st["behind"] = None
    if st["remote"]:
        if fetch:
            git(root, "fetch", "origin")
        r = git(root, "rev-list", "--left-right", "--count", f"HEAD...origin/{st['branch']}")
        if r.returncode == 0:
            st["ahead"], st["behind"] = (int(x) for x in r.stdout.split())
    return st


def cmd_status(root, args):
    inputs, hist = load_inputs(root), load_history(root)
    pend = [i for i in inputs if i["meta"].get("status") != "processed"]
    running = {h["meta"].get("input") for h in hist if h["meta"].get("status") == "in-progress"}
    print(f"Pending inputs: {len(pend)}")
    for i in pend:
        print(f"  {i['meta'].get('id')} ({str(i['meta'].get('received', ''))[:10]})" + (" — interrupted run, to resume" if i["meta"].get("id") in running else ""))
    _, stale = index_diff(root)
    print("Index: " + ("up to date" if not stale else "STALE (" + ", ".join(stale) + ")"))
    qs = load_questions(root)
    print(f"Ready questions: {sum(1 for q in qs if q['state'] == 'ready')} · asked, awaiting answer: {', '.join(q['id'] for q in qs if q['state'] == 'asked') or 'none'}")
    st = git_state(root, fetch=args.fetch)
    if not st["repo"]:
        print("Git: no repository.")
        return
    print(f"Git: branch {st['branch']}, {len(st['dirty'])} unsaved file(s)")
    if not st["remote"]:
        print("Remote: no \"origin\" configured.")
    elif st["ahead"] is None:
        print("Remote: the branch does not exist there yet.")
    else:
        ok = not st["dirty"] and st["ahead"] == 0 and st["behind"] == 0
        print(f"Remote: {st['ahead']} commit(s) to push, {st['behind']} to pull" + (" — everything is saved." if ok else " — NOT SAVED YET."))


def cmd_save(root, args):
    normalize_all(root, quiet=True)
    write_index(root)
    errors, _ = run_check(root)
    if errors:
        for e in errors:
            print("ERROR", e)
        print("NOT SAVED: fix the errors above.")
        return 1
    if git(root, "rev-parse", "--show-toplevel").returncode != 0:
        print("NOT SAVED: no Git repository.")
        return 1
    git(root, "add", "-A", "--", ".")
    if git(root, "diff", "--cached", "--quiet").returncode != 0:
        r = git(root, "commit", "-m", args.message)
        if r.returncode != 0:
            print("NOT SAVED: commit failed.\n" + r.stdout + r.stderr)
            return 1
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if git(root, "remote", "get-url", "origin").returncode != 0:
        print("SAVED LOCALLY ONLY: no \"origin\" remote.")
        return 0
    if git(root, "fetch", "origin").returncode != 0:
        print("NOT SAVED to the remote: unreachable. The local commit is kept; run \"save\" again.")
        return 2
    if git(root, "rev-parse", "--verify", "-q", f"origin/{branch}").returncode == 0:
        r = git(root, "rebase", "--autostash", f"origin/{branch}")
        tries = 0
        while r.returncode != 0 and tries < 20:
            tries += 1
            conflicted = git(root, "diff", "--name-only", "--diff-filter=U").stdout.split()
            top = Path(git(root, "rev-parse", "--show-toplevel").stdout.strip())
            idx = (root / "index").resolve()
            if not conflicted or not all(idx in (top / c).resolve().parents for c in conflicted):
                git(root, "rebase", "--abort")
                print("NOT SAVED: another session modified the same files:\n  " + "\n  ".join(conflicted)
                      + "\nNothing was overwritten. The local commit is kept; resolve, then run \"save\" again.")
                return 2
            write_index(root)   # the index can be rebuilt: regenerate it instead of merging
            git(root, "add", "-A", "--", str(idx))
            r = git(root, "rebase", "--continue")
        write_index(root)
        errors, _ = run_check(root)
        if errors:
            for e in errors:
                print("ERROR", e)
            print("NOT SAVED: merging with remote changes created inconsistencies.")
            return 2
        git(root, "add", "-A", "--", ".")
        if git(root, "diff", "--cached", "--quiet").returncode != 0:
            git(root, "commit", "-m", "index: rebuild after sync")
    r = git(root, "push", "-u", "origin", branch)
    if r.returncode != 0:
        print("NOT SAVED to the remote: push failed.\n" + r.stderr.strip())
        return 2
    git(root, "fetch", "origin")
    head = git(root, "rev-parse", "HEAD").stdout.strip()
    remote = git(root, "rev-parse", f"origin/{branch}").stdout.strip()
    if head and head == remote:
        print(f"SAVED to the remote: {branch} @ {head[:10]} (confirmed by reading the remote back).")
        return 0
    print("NOT SAVED: the remote does not match the local commit.")
    return 2


# ---------------------------------------------------------------- questions

def q_add(root, theme, text, reason, notes=(), level="reflective", to=""):
    text = " ".join(text.split())
    if level not in SCHEMA["question_levels"]:
        raise SystemExit(f"Unknown level. Levels: {', '.join(SCHEMA['question_levels'])}")
    ok, want = q_words_ok(level, count_words(text))
    if not ok:
        raise SystemExit(f"Refused: expected {want} for a {level} question — \"{text}\".")
    if theme not in SCHEMA["question_themes"]:
        raise SystemExit(f"Unknown theme. Themes: {', '.join(SCHEMA['question_themes'])}")
    qs = load_questions(root)
    if any(norm(q["text"]) == norm(text) for q in qs):
        return None
    q = {"id": "q-" + sha(norm(text))[:6], "theme": theme, "text": text, "notes": list(notes),
         "reason": reason, "state": "ready", "created": today()}
    if level == "simple":
        q["level"] = "simple"
    if to:
        q["to"] = to   # role or team best placed to answer
    qs.append(q)
    save_questions(root, qs)
    return q


def q_next_level(qs):
    pat = LIMITS["question_pattern"]
    asked = sorted((q for q in qs if q.get("asked")), key=lambda q: (q["asked"], q.get("asked_seq", 0)))
    run = 0
    for q in reversed(asked):
        if q_level(q) != "simple":
            break
        run += 1
    return "reflective" if run >= pat.count("simple") else "simple"


def q_next(root, theme=None, to=None):
    qs = load_questions(root)
    for q in qs:
        if q["state"] == "asked":
            q.update({"state": "skipped", "skipped": today()})
    limit = (now().date() - datetime.timedelta(days=LIMITS["skip_cooldown_days"])).isoformat()
    pool = [q for q in qs if q["state"] == "ready" or (q["state"] == "skipped" and q.get("skipped", "") <= limit)]
    if theme:
        pool = [q for q in pool if q["theme"] == theme]
    if to:
        pool = [q for q in pool if norm(to) in norm(q.get("to", ""))] or pool
    want = q_next_level(qs)
    if any(q_level(q) == want for q in pool):
        pool = [q for q in pool if q_level(q) == want]
    if not pool:
        save_questions(root, qs)
        return None
    last = {}
    for q in qs:
        d = q.get("asked", "")
        if d and d > last.get(q["theme"], ""):
            last[q["theme"]] = d
    pool.sort(key=lambda q: (last.get(q["theme"], ""), -len(q.get("notes", [])), q["state"] != "ready", sha(q["id"] + today())))
    chosen = pool[0]
    seq = max((q.get("asked_seq", 0) for q in qs), default=0) + 1
    chosen.update({"state": "asked", "asked": today(), "asked_seq": seq})
    save_questions(root, qs)
    write_index(root)
    return chosen


def cmd_question(root, args):
    a = args.action
    if a == "count":
        print(count_words(args.text or ""))
        return 0
    if a == "add":
        notes = [x for x in (args.notes or "").split(",") if x]
        q = q_add(root, args.theme, args.text or "", args.reason or "", notes, args.level, args.to or "")
        write_index(root)
        print(f"{q['id']} added" if q else "Already present: no duplicate created.")
        return 0
    if a == "next":
        q = q_next(root, args.theme, args.to)
        if not q:
            print("No question available: replenish the reserve.")
            return 1
        print(f"{q['id']} [{q['theme']}] {q['text']}" + (f"\n  for: {q['to']}" if q.get("to") else "")
              + f"\n  reason: {q['reason']}\n  linked notes: {', '.join(q.get('notes', [])) or 'none'}")
        return 0
    if a == "list":
        for q in load_questions(root):
            if not args.state or q["state"] == args.state:
                print(f"{q['id']} | {q['state']} | {q_level(q)} | {q['theme']} | {q.get('to', '')} | {q['text']}")
        return 0
    qs = load_questions(root)
    target = [q for q in qs if q["id"] == args.id]
    if not target:
        sys.exit(f"Unknown question: {args.id}")
    q = target[0]
    if a == "skip":
        q.update({"state": "skipped", "skipped": today()})
    elif a == "exclude":
        q.update({"state": "excluded", "excluded": today()})
    save_questions(root, qs)
    write_index(root)
    print(f"{q['id']} → {q['state']}")
    return 0


# ---------------------------------------------------------------- entry point

def main(argv=None):
    ap = argparse.ArgumentParser(prog="tim", description="TIM — Team Intelligence Model")
    ap.add_argument("--root", default=str(REPO), help="memory folder (default: this repository)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create folders and the index")
    sub.add_parser("index", help="rebuild index/")
    sub.add_parser("check", help="check consistency")
    p = sub.add_parser("status", help="pending inputs, index, Git state"); p.add_argument("--fetch", action="store_true")
    p = sub.add_parser("find", help="search the catalog"); p.add_argument("terms", nargs="+"); p.add_argument("--type"); p.add_argument("--limit", type=int, default=8); p.add_argument("--any", action="store_true")
    p = sub.add_parser("brief", help="a note and its neighbors (context for an AI)"); p.add_argument("query"); p.add_argument("--max", default="internal", choices=CONF)
    p = sub.add_parser("bundle", help="Markdown export of the whole memory up to a level"); p.add_argument("--max", default="public", choices=CONF); p.add_argument("--out")
    p = sub.add_parser("new", help="create a note"); p.add_argument("type"); p.add_argument("title"); p.add_argument("--slug"); p.add_argument("--id"); p.add_argument("--confidentiality", default="internal")
    p = sub.add_parser("capture", help="record an input"); p.add_argument("--text"); p.add_argument("--file"); p.add_argument("--channel", default="agent"); p.add_argument("--attach", action="append"); p.add_argument("--answers"); p.add_argument("--by", help="who contributes (name or role)"); p.add_argument("--filter", action="store_true")
    p = sub.add_parser("begin", help="open a run"); p.add_argument("input")
    p = sub.add_parser("finish", help="close a run"); p.add_argument("input"); p.add_argument("--notes", default=""); p.add_argument("--summary", required=True); p.add_argument("--uncertain", action="append")
    p = sub.add_parser("save", help="check, commit, push, verify"); p.add_argument("-m", "--message", required=True)
    p = sub.add_parser("mv", help="rename a note and fix links"); p.add_argument("old"); p.add_argument("new")
    sub.add_parser("normalize", help="put every note back into shape")
    p = sub.add_parser("audit", help="gaps, including notes due for review"); p.add_argument("--limit", type=int, default=20)
    p = sub.add_parser("guide", help="structure of a note type"); p.add_argument("type", nargs="?")
    p = sub.add_parser("where", help="notes named in a text"); p.add_argument("text")
    sub.add_parser("titles", help="id, type and title of every note")
    p = sub.add_parser("question", help="question reserve")
    p.add_argument("action", choices=["next", "add", "skip", "exclude", "list", "count"]); p.add_argument("id", nargs="?")
    p.add_argument("--theme"); p.add_argument("--text"); p.add_argument("--reason"); p.add_argument("--notes")
    p.add_argument("--level", default="reflective"); p.add_argument("--to", help="role or team to ask"); p.add_argument("--state")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.cmd == "question" and args.action == "count" and args.text is None:
        args.text = args.id or ""
    return globals()["cmd_" + args.cmd](root, args) or 0


if __name__ == "__main__":
    sys.exit(main())
