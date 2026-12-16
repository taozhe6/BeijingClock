#!/usr/bin/env python3
"""BeijingClock 4D GitHub Issue workflow and schedule gate CLI."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import pwd
import re
import signal
import subprocess
import tempfile

REPO = "taozhe6/BeijingClock"
PRIORITIES = ("P0", "P1", "P2", "P3")
TYPES = ("type:bug", "type:feature", "type:improvement", "type:task")
AREAS = ("area:menubar", "area:icon", "area:timer", "area:build")
STATUSES = (
    "status:ready",
    "status:in-progress",
    "status:triage",
    "status:needs-decision",
    "status:blocked",
)
PRIORITY_RANK = {name: idx for idx, name in enumerate(PRIORITIES)}
STALE_LOCK_HOURS = 24.0
SECTIONS = (
    ("status:ready", "READY 可即刻领单 (schedule 绿灯)"),
    ("status:in-progress", "IN-PROGRESS 开发中互斥锁"),
    ("status:triage", "TRIAGE 待分诊取证"),
    ("status:needs-decision", "DECISION 待拍板分岔"),
    ("status:blocked", "BLOCKED 外部挂起与实机留证"),
)
DECISION_RE = re.compile(r"^\s*[-*\d.]+\s*(?:\*\*)?(D\d+[^*\n]*)(?:\*\*)?(.*)$")
UPSTREAM_RE = re.compile(
    r"(?:https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)"
    r"|(?<![A-Za-z0-9_.-])([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(\d+))"
)
FORM_PRIO_RE = re.compile(r"###\s*初始优先级\s+.*?\b(P[0-3])\b", re.DOTALL)
FORM_AREA_RE = re.compile(r"\b(area:(?:menubar|icon|timer|build))\b")


def gh_env() -> dict[str, str]:
    real_home = pwd.getpwuid(os.getuid()).pw_dir
    base_path = os.environ.get("PATH", "/usr/bin:/bin")
    return {
        **os.environ,
        "HOME": real_home,
        "PATH": f"/opt/homebrew/bin:/usr/local/bin:{base_path}",
    }


def run_gh(args: list[str], timeout: int = 30) -> str:
    proc = subprocess.Popen(
        ["gh", *args],
        env=gh_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=True,
    )
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        raise
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed ({proc.returncode}): {out.strip()}")
    return out.strip()


def split_dimensions(label_names: list[str]) -> dict[str, list[str]]:
    known = (*PRIORITIES, *TYPES, *AREAS, *STATUSES)
    return {
        "priority": [x for x in label_names if x in PRIORITIES],
        "type": [x for x in label_names if x in TYPES],
        "area": [x for x in label_names if x in AREAS],
        "status": [x for x in label_names if x in STATUSES],
        "unknown": [x for x in label_names if x not in known],
    }


def validate_open_issue(issue: dict) -> list[str]:
    dims = split_dimensions([lbl["name"] for lbl in issue["labels"]])
    problems = []
    if len(dims["priority"]) != 1:
        problems.append(f"priority={dims['priority']}")
    if len(dims["type"]) != 1:
        problems.append(f"type={dims['type']}")
    if not dims["area"]:
        problems.append("missing area:*")
    if len(dims["status"]) != 1:
        problems.append(f"status={dims['status']}")
    if dims["unknown"]:
        problems.append(f"unknown={dims['unknown']}")
    return problems


def extract_decisions(body: str) -> list[str]:
    items = []
    for raw_line in body.splitlines():
        match = DECISION_RE.match(raw_line)
        if not match:
            continue
        head = match.group(1).strip()
        rest = match.group(2).strip().lstrip("：:").strip()
        snippet = f"{head}: {rest}" if rest else head
        items.append(snippet[:140] + ("..." if len(snippet) > 140 else ""))
    return items


def extract_upstreams(body: str) -> list[tuple[str, int]]:
    seen: list[tuple[str, int]] = []
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith(">") or stripped.startswith("- [x]") or "已关闭" in stripped:
            continue
        for match in UPSTREAM_RE.finditer(stripped):
            slug = match.group(1) or match.group(3)
            num = int(match.group(2) or match.group(4))
            pair = (slug, num)
            if slug != REPO and pair not in seen:
                seen.append(pair)
    return seen


def infer_form_dimensions(issue: dict) -> tuple[str, tuple[str, ...]]:
    dims = split_dimensions([lbl["name"] for lbl in issue["labels"]])
    body = issue["body"] or ""
    prio = ""
    if not dims["priority"]:
        pm = FORM_PRIO_RE.search(body)
        if pm:
            prio = pm.group(1)
    areas: tuple[str, ...] = ()
    if not dims["area"]:
        found = list(dict.fromkeys(FORM_AREA_RE.findall(body)))
        areas = tuple(found)
    return prio, areas


def sort_key(issue: dict) -> tuple[int, int]:
    names = [lbl["name"] for lbl in issue["labels"]]
    prios = [PRIORITY_RANK[x] for x in names if x in PRIORITY_RANK]
    return (min(prios) if prios else 99, issue["number"])


def has_label(issue: dict, label_name: str) -> bool:
    return any(lbl["name"] == label_name for lbl in issue["labels"])


def age_hours(iso_ts: str) -> float:
    dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0


def fetch_open_issues() -> list[dict]:
    pages = json.loads(run_gh(["api", "--paginate", "--slurp", f"repos/{REPO}/issues?state=open&per_page=100"]))
    items = [
        {
            "number": x["number"],
            "title": x["title"],
            "labels": x["labels"],
            "body": x.get("body") or "",
            "url": x["html_url"],
            "updatedAt": x["updated_at"],
        }
        for page in pages
        for x in page
        if "pull_request" not in x
    ]
    return sorted(items, key=sort_key)


def fetch_open_prs() -> list[dict]:
    raw = run_gh(
        [
            "pr",
            "list",
            "--repo",
            REPO,
            "--state",
            "open",
            "--limit",
            "50",
            "--json",
            "number,title,body,headRefName",
        ]
    )
    return json.loads(raw)


def pr_mentions_issue(prs: list[dict], issue_num: int) -> bool:
    pat = re.compile(rf"(?:#|issue[-_/]?){issue_num}\b", re.IGNORECASE)
    return any(
        pat.search(f"{p['title']} {p['headRefName']} {p.get('body') or ''}")
        for p in prs
    )


def normalize_prefixed(val: str, prefix: str, allowed: tuple[str, ...]) -> str:
    full = val if val.startswith(f"{prefix}:") else f"{prefix}:{val}"
    if full not in allowed:
        raise SystemExit(f"Invalid {prefix}: {val} (allowed: {', '.join(allowed)})")
    return full


def normalize_areas(val: str) -> tuple[str, ...]:
    items = [x.strip() for x in val.split(",") if x.strip()]
    return tuple(normalize_prefixed(x, "area", AREAS) for x in items)


def format_issue_row(issue: dict) -> str:
    dims = split_dimensions([lbl["name"] for lbl in issue["labels"]])
    prio = dims["priority"][0] if dims["priority"] else "P?"
    itype = dims["type"][0].removeprefix("type:") if dims["type"] else "?"
    areas = ",".join(a.removeprefix("area:") for a in dims["area"])
    return f"  #{issue['number']:<3} [{prio}][{itype}][{areas}] {issue['title']}"


def print_section(status_lbl: str, header: str, bucket: list[dict]) -> None:
    print(f"\n[{header}] ({len(bucket)})")
    for issue in bucket:
        print(format_issue_row(issue))
        if status_lbl == "status:needs-decision":
            for d_line in extract_decisions(issue["body"]):
                print(f"       -> {d_line}")


def cmd_board(args: argparse.Namespace) -> None:
    issues = fetch_open_issues()
    bad = {i["number"]: validate_open_issue(i) for i in issues}
    bad = {k: v for k, v in bad.items() if v}
    if args.json:
        print(json.dumps({"issues": issues, "violations": bad}, ensure_ascii=False, indent=2))
        return
    audit_msg = "PASS" if not bad else f"WARN ({bad})"
    print(f"BeijingClock Open Issues: {len(issues)} | 4D Schema Audit: {audit_msg}")
    for status_lbl, header in SECTIONS:
        bucket = [i for i in issues if has_label(i, status_lbl)]
        if bucket:
            print_section(status_lbl, header, bucket)


def cmd_decisions(_args: argparse.Namespace) -> None:
    issues = [i for i in fetch_open_issues() if has_label(i, "status:needs-decision")]
    if not issues:
        print("当前无待拍板工单。")
        return
    for issue in issues:
        dims = split_dimensions([lbl["name"] for lbl in issue["labels"]])
        prio = dims["priority"][0] if dims["priority"] else "P?"
        print(f"#{issue['number']} [{prio}] {issue['title']} ({issue['url']})")
        for d_line in extract_decisions(issue["body"]):
            print(f"  - {d_line}")


def cmd_decide(args: argparse.Namespace) -> None:
    run_gh(["issue", "comment", str(args.number), "--repo", REPO, "--body", args.comment])
    updated = apply_atomic_labels(args.number, status=args.status)
    print(f"已写入拍板评论并更新 #{args.number} -> {updated}")


def cmd_next(args: argparse.Namespace) -> None:
    max_rank = PRIORITY_RANK[args.max_priority]
    ready = [
        i
        for i in fetch_open_issues()
        if has_label(i, "status:ready") and sort_key(i)[0] <= max_rank
    ]
    if not ready:
        print(f"无满足 <= {args.max_priority} 的 status:ready 工单。")
        return
    num = ready[0]["number"]
    if args.claim:
        apply_atomic_labels(num, status="status:in-progress")
        print(f"已认领 #{num} 并切换互斥门禁 -> status:in-progress\n")
    print(run_gh(["issue", "view", str(num), "--repo", REPO, "--comments"]))


def sync_form_labels(issues: list[dict], apply_fix: bool) -> None:
    for issue in issues:
        prio, areas = infer_form_dimensions(issue)
        if not (prio or areas):
            continue
        print(f"Form Sync #{issue['number']}: 检测到表单字段 priority={prio or '-'} areas={list(areas)}")
        if apply_fix:
            updated = apply_atomic_labels(issue["number"], priority=prio, areas=areas)
            print(f"  -> 已自动补齐标签: {updated}")


def check_stale_locks(issues: list[dict], apply_fix: bool) -> None:
    in_prog = [i for i in issues if has_label(i, "status:in-progress")]
    if not in_prog:
        return
    prs = fetch_open_prs()
    for issue in in_prog:
        hrs = age_hours(issue["updatedAt"])
        has_pr = pr_mentions_issue(prs, issue["number"])
        if has_pr or hrs < STALE_LOCK_HOURS:
            print(f"In-Progress #{issue['number']}: 活跃锁正常 (has_open_pr={has_pr}, idle={hrs:.1f}h)")
            continue
        print(f"Stale Lock #{issue['number']}: 已闲置 {hrs:.1f}h 且无关联开放 PR")
        if apply_fix:
            apply_atomic_labels(issue["number"], status="status:ready")
            print("  -> 已自动释放超时互斥锁回 status:ready")


def check_blocked_issue(issue: dict, apply_unlock: bool) -> None:
    refs = extract_upstreams(issue["body"])
    if not refs:
        print(f"Blocked #{issue['number']}: 本地实机自然触发等待中 ({issue['title']})")
        return
    states = []
    for slug, up_num in refs:
        up_data = json.loads(run_gh(["api", f"repos/{slug}/issues/{up_num}"]))
        states.append((slug, up_num, up_data["state"]))
    summary = ", ".join(f"{s}#{n}={st}" for s, n, st in states)
    print(f"Blocked #{issue['number']}: 上游状态 [{summary}]")
    if apply_unlock and all(st == "closed" for _, _, st in states):
        apply_atomic_labels(issue["number"], status="status:ready")
        note = f"巡检检测到关联上游工单已全部关闭（{summary}），门禁自动切换为 `status:ready`。"
        run_gh(["issue", "comment", str(issue["number"]), "--repo", REPO, "--body", note])
        print(f"  -> 已自动解锁 #{issue['number']} 为 status:ready")


def sync_single_form_issue(i: dict, apply_changes: bool) -> None:
    d, body = split_dimensions([l["name"] for l in i["labels"]]), i.get("body") or ""
    pm = re.search(r"###\s*初始优先级\s+([\s\S]*?)(?=\n###\s|\Z)", body)
    ph = re.search(r"\b(P[0-3])\b", pm.group(1)) if pm else None
    prio = ph.group(1) if (ph and not d["priority"]) else ""
    am = re.search(r"###\s*所属模块域\s+([\s\S]*?)(?=\n###\s|\Z)", body)
    areas = tuple(a for a in dict.fromkeys(FORM_AREA_RE.findall(am.group(1))) if a in AREAS) if (am and not d["area"]) else ()
    cleaned = strip_no_response_sections(body)
    body_dirty = bool(cleaned and cleaned != body.strip())
    if not (prio or areas or body_dirty) or not apply_changes:
        return
    if prio or areas:
        print(f"Form Sync #{i['number']} -> {apply_atomic_labels(i['number'], priority=prio, areas=areas)}")
    if body_dirty:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
            tf.write(cleaned + "\n")
            tmp_p = Path(tf.name)
        try:
            run_gh(["issue", "edit", str(i["number"]), "--repo", REPO, "--body-file", str(tmp_p)])
        finally:
            tmp_p.unlink(missing_ok=True)


def sync_single_form_issue(i: dict, apply_changes: bool) -> None:
    d, body = split_dimensions([l["name"] for l in i["labels"]]), i.get("body") or ""
    pm = re.search(r"###\s*初始优先级\s+([\s\S]*?)(?=\n###\s|\Z)", body)
    ph = re.search(r"\b(P[0-3])\b", pm.group(1)) if pm else None
    prio = ph.group(1) if (ph and not d["priority"]) else ""
    am = re.search(r"###\s*所属模块域\s+([\s\S]*?)(?=\n###\s|\Z)", body)
    areas = tuple(a for a in dict.fromkeys(FORM_AREA_RE.findall(am.group(1))) if a in AREAS) if (am and not d["area"]) else ()
    cleaned = strip_no_response_sections(body)
    body_dirty = bool(cleaned and cleaned != body.strip())
    if not (prio or areas or body_dirty) or not apply_changes:
        return
    if prio or areas:
        print(f"Form Sync #{i['number']} -> {apply_atomic_labels(i['number'], priority=prio, areas=areas)}")
    if body_dirty:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as tf:
            tf.write(cleaned + "\n")
            tmp_p = Path(tf.name)
        try:
            run_gh(["issue", "edit", str(i["number"]), "--repo", REPO, "--body-file", str(tmp_p)])
        finally:
            tmp_p.unlink(missing_ok=True)


def cmd_patrol(args: argparse.Namespace) -> None:
    for i in fetch_open_issues():
        sync_single_form_issue(i, args.apply)

def apply_atomic_labels(
    number: int,
    priority: str = "",
    issue_type: str = "",
    status: str = "",
    areas: tuple[str, ...] = (),
) -> list[str]:
    if priority and priority not in PRIORITIES:
        raise SystemExit(f"Invalid priority: {priority}")
    current_raw = json.loads(
        run_gh(["issue", "view", str(number), "--repo", REPO, "--json", "labels"])
    )
    current = {lbl["name"] for lbl in current_raw["labels"]}
    target = set(current)
    if priority:
        target = (target - set(PRIORITIES)) | {priority}
    if issue_type:
        full_type = normalize_prefixed(issue_type, "type", TYPES)
        target = (target - set(TYPES)) | {full_type}
    if status:
        full_status = normalize_prefixed(status, "status", STATUSES)
        target = (target - set(STATUSES)) | {full_status}
    if areas:
        target = (target - set(AREAS)) | set(areas)
    to_add = sorted(target - current)
    to_remove = sorted(current - target)
    if to_add or to_remove:
        cmd = ["issue", "edit", str(number), "--repo", REPO]
        for lbl in to_add:
            cmd.extend(["--add-label", lbl])
        for lbl in to_remove:
            cmd.extend(["--remove-label", lbl])
        run_gh(cmd)
    return sorted(target)


def cmd_set(args: argparse.Namespace) -> None:
    areas = normalize_areas(args.area) if args.area else ()
    updated = apply_atomic_labels(
        args.number,
        priority=args.priority,
        issue_type=args.type,
        status=args.status,
        areas=areas,
    )
    print(f"#{args.number} labels -> {updated}")


TPL_MAP = {
    "type:bug": "1-bug.yml",
    "type:improvement": "2-improvement.yml",
    "type:feature": "3-feature.yml",
    "type:task": "4-task.yml",
}
TPL_FIELD_RE = re.compile(
    r"-\s*type:\s*(?:textarea|input)\s*\n\s*id:\s*([A-Za-z0-9_-]+)\s*\n\s*attributes:\s*\n\s*label:\s*\"([^\"]+)\""
)
BAD_EVIDENCE_RE = re.compile(
    r"issue-evidence/(?:(?:tree|blob)/issue-evidence/)?(?:archives\b|[A-Za-z0-9_.-]+/(?:archives\b|\d{6,}))"
)
NO_RESPONSE_VALUES = ("_no response_", "*no response*", "no response")
EMPTY_SEC_RE = re.compile(
    r"\n*#{2,3}\s+[^\n]+\n+\s*(?:_No response_|\*No response\*)\s*(?=\n+#{2,3}\s|\Z)",
    re.IGNORECASE,
)


def strip_no_response_sections(body: str) -> str:
    return EMPTY_SEC_RE.sub("", body or "").strip()


def required_form_labels(full_type: str) -> list[str]:
    tpl_root = Path(__file__).resolve().parents[1] / ".github/ISSUE_TEMPLATE"
    tpl_text = (tpl_root / TPL_MAP[full_type]).read_text(encoding="utf-8")
    return [lbl for fid, lbl in TPL_FIELD_RE.findall(tpl_text) if fid != "evidence_dir"]


def has_filled_section(body: str, label: str) -> bool:
    pat = re.compile(rf"(?ms)^#{{2,3}}\s*{re.escape(label)}\s*\n(.*?)(?=^#{{2,3}}\s|\Z)")
    match = pat.search(body)
    val = match.group(1).strip() if match else ""
    return bool(val and val.lower() not in NO_RESPONSE_VALUES)


def validate_ai_form_body(full_type: str, body: str) -> None:
    missing = [f"### {lbl}" for lbl in required_form_labels(full_type) if not has_filled_section(body, lbl)]
    if missing:
        raise SystemExit(f"AI create 须填齐表单全部项目（证据文件夹按实际选填），缺失或为空: {', '.join(missing)}")
    if BAD_EVIDENCE_RE.search(body):
        raise SystemExit("证据目录须使用纯数字单号路径 issues/<单号>/，禁止日期或 archives 目录名。")


def cmd_create(args: argparse.Namespace) -> None:
    if args.priority not in PRIORITIES:
        raise SystemExit(f"Invalid priority: {args.priority}")
    full_type = normalize_prefixed(args.type, "type", TYPES)
    full_status = normalize_prefixed(args.status, "status", STATUSES)
    full_areas = normalize_areas(args.area)
    labels_csv = ",".join([args.priority, full_type, *full_areas, full_status])
    body_text = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else args.body
    validate_ai_form_body(full_type, body_text)
    cmd = ["issue", "create", "--repo", REPO, "--title", args.title, "--label", labels_csv]
    if args.body_file:
        cmd.extend(["--body-file", str(Path(args.body_file))])
    else:
        cmd.extend(["--body", args.body])
    print(run_gh(cmd))


def cmd_close(args: argparse.Namespace) -> None:
    current_raw = json.loads(
        run_gh(["issue", "view", str(args.number), "--repo", REPO, "--json", "labels"])
    )
    stale_statuses = [
        lbl["name"] for lbl in current_raw["labels"] if lbl["name"] in STATUSES
    ]
    if stale_statuses:
        edit_cmd = ["issue", "edit", str(args.number), "--repo", REPO]
        for st in stale_statuses:
            edit_cmd.extend(["--remove-label", st])
        run_gh(edit_cmd)
    close_cmd = ["issue", "close", str(args.number), "--repo", REPO, "--reason", args.reason]
    if args.comment:
        close_cmd.extend(["--comment", args.comment])
    print(run_gh(close_cmd))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_board = sub.add_parser("board", help="四维门禁总览与结构自检")
    p_board.add_argument("--json", action="store_true")
    p_board.set_defaults(func=cmd_board)

    p_dec = sub.add_parser("decisions", help="汇总全部待人工拍板的 D1..Dn 事项")
    p_dec.set_defaults(func=cmd_decisions)

    p_decide = sub.add_parser("decide", help="一步写入拍板结论并放行门禁状态")
    p_decide.add_argument("number", type=int)
    p_decide.add_argument("--comment", required=True, help="拍板结论，如 'D1 选 A'")
    p_decide.add_argument("--status", default="ready", help="目标门禁，默认 ready")
    p_decide.set_defaults(func=cmd_decide)

    p_next = sub.add_parser("next", help="读取最高优先级 status:ready 工单（支持原子认领）")
    p_next.add_argument("--claim", action="store_true", help="原子切换为 status:in-progress")
    p_next.add_argument("--max-priority", default="P3", choices=PRIORITIES)
    p_next.set_defaults(func=cmd_next)

    p_patrol = sub.add_parser("patrol", help="表单标签自动补齐、死锁回收与上游阻塞巡检")
    p_patrol.add_argument("--apply", action="store_true", help="自动写回补齐标签、释放死锁并解锁已结上游单")
    p_patrol.set_defaults(func=cmd_patrol)

    p_set = sub.add_parser("set", help="原子更新工单四维标签（自动剥离同维旧标签）")
    p_set.add_argument("number", type=int)
    p_set.add_argument("--priority", default="", choices=("", *PRIORITIES))
    p_set.add_argument("--type", default="")
    p_set.add_argument("--status", default="")
    p_set.add_argument("--area", default="", help="逗号分隔，如 menubar,icon")
    p_set.set_defaults(func=cmd_set)

    p_create = sub.add_parser("create", help="按必填四维标签创建新工单")
    p_create.add_argument("--title", required=True)
    p_create.add_argument("--priority", required=True, choices=PRIORITIES)
    p_create.add_argument("--type", required=True)
    p_create.add_argument("--area", required=True)
    p_create.add_argument("--status", required=True)
    body_group = p_create.add_mutually_exclusive_group(required=True)
    body_group.add_argument("--body", default="")
    body_group.add_argument("--body-file", default="")
    p_create.set_defaults(func=cmd_create)

    p_close = sub.add_parser("close", help="剥离活跃 status:* 门禁并规范关单")
    p_close.add_argument("number", type=int)
    p_close.add_argument("--reason", default="completed", choices=("completed", "not planned"))
    p_close.add_argument("--comment", default="")
    p_close.set_defaults(func=cmd_close)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
