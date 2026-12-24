#!/usr/bin/env python3
"""publish_queue.json 小工具：选下一条 ready / 回写 published / 查看队列。

用法:
    python queue_tool.py --root <你的 workspace 目录> ...
    python queue_tool.py next   --date 2026-12-24
    python queue_tool.py mark   --date 2026-12-24 --slot 1900 --note "作品列表可见：..."
    python queue_tool.py status --date 2026-12-24

项目根（workspace）解析顺序:
    --root 参数  >  环境变量 POETRY_WORKSPACE  >  skill 包内自带的 <包根>/workspace（自动识别）  >  当前目录
队列路径:   <root>/<date>/publish_queue.json

next 的选条规则:
    1. 当前时点对应 slot（<= 现在的最近一个档位）是 ready → 选它
    2. 否则取 videos[] 里第一条 status == "ready" 的
    3. 没有 ready → 输出 {"none": true}，什么都不做

mark 只改指定 slot 的三项（status / published_at / note），其它条目不动。
"""

import argparse
import datetime
import hashlib
import json
import os
import sys

TZ8 = datetime.timezone(datetime.timedelta(hours=8))


def default_root():
    """workspace 目录：env POETRY_WORKSPACE > 包内 ../workspace（自动识别）> 当前目录。"""
    env = os.environ.get("POETRY_WORKSPACE", "").strip()
    if env:
        return os.path.abspath(os.path.expanduser(env))
    here = os.path.dirname(os.path.abspath(__file__))          # <skill>/scripts
    pkg = here
    for _ in range(4):                                          # 向上找 包根/skills/<skill>/scripts
        pkg = os.path.dirname(pkg)
        for cand in (os.path.join(pkg, "workspace"), pkg):
            if os.path.isfile(os.path.join(cand, "config_template.json")):
                return cand
    return os.getcwd()


def queue_path(root, date_str):
    return os.path.join(root, date_str, "publish_queue.json")


def load_queue(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save_queue(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def today_str():
    return datetime.datetime.now(TZ8).strftime("%Y-%m-%d")


def cmd_next(args):
    path = queue_path(args.root, args.date)
    q = load_queue(path)
    videos = q.get("videos", [])
    now_hm = args.now or datetime.datetime.now(TZ8).strftime("%H:%M")

    past = [v for v in videos if str(v.get("time", ""))[:5] <= now_hm]
    current = max(past, key=lambda v: str(v.get("time", ""))[:5]) if past else None

    pick = None
    reason = ""
    if current is not None and current.get("status") == "ready":
        pick = current
        reason = "current slot %s is ready" % current.get("slot")
    else:
        for v in videos:
            if v.get("status") == "ready":
                pick = v
                reason = "first ready (current slot %s is %s)" % (
                    current.get("slot") if current else "none",
                    current.get("status") if current else "n/a",
                )
                break

    if pick is None:
        print(json.dumps({"none": True, "date": args.date, "now": now_hm,
                          "message": "no ready video in queue"}, ensure_ascii=False, indent=1))
        return 0

    f = pick.get("file", "")
    info = {
        "slot": pick.get("slot"),
        "time": pick.get("time"),
        "file": f,
        "title": q.get("title"),
        "first_question": pick.get("first_question"),
        "duration_sec": pick.get("duration_sec"),
        "size_bytes": pick.get("size_bytes"),
        "sha256": pick.get("sha256"),
        "reason": reason,
        "now": now_hm,
    }
    if not os.path.isfile(f):
        info.update({"exists": False, "verified": False, "error": "file missing"})
    else:
        size = os.path.getsize(f)
        digest = sha256_of(f)
        info.update({
            "exists": True,
            "size_actual": size,
            "size_match": size == pick.get("size_bytes"),
            "sha256_actual": digest,
            "sha256_match": digest == pick.get("sha256"),
        })
        info["verified"] = bool(info["size_match"] and info["sha256_match"])
    print(json.dumps(info, ensure_ascii=False, indent=1))
    return 0


def cmd_mark(args):
    path = queue_path(args.root, args.date)
    q = load_queue(path)
    videos = q.get("videos", [])

    note = args.note
    if args.note_file:
        with open(args.note_file, "r", encoding="utf-8") as fh:
            note = fh.read().strip()

    target = None
    for v in videos:
        if v.get("slot") == args.slot:
            target = v
            break
    if target is None:
        print(json.dumps({"error": "slot not found", "slot": args.slot}, ensure_ascii=False))
        return 1
    if target.get("status") == "published" and not args.force:
        print(json.dumps({"error": "already published, not modified",
                          "slot": args.slot, "published_at": target.get("published_at")},
                         ensure_ascii=False, indent=1))
        return 1

    ts = args.at or datetime.datetime.now(TZ8).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    target["status"] = "published"
    target["published_at"] = ts
    if note:
        target["note"] = note
    save_queue(path, q)
    print(json.dumps({"ok": True, "slot": args.slot, "status": "published",
                      "published_at": ts, "note": target.get("note")},
                     ensure_ascii=False, indent=1))
    return 0


def cmd_status(args):
    path = queue_path(args.root, args.date)
    q = load_queue(path)
    print("date: %s  title: %s" % (q.get("date"), q.get("title")))
    print("%-6s %-10s %-28s %-22s %s" % ("slot", "status", "published_at", "first_question", "note"))
    for v in q.get("videos", []):
        print("%-6s %-10s %-28s %-22s %s" % (
            v.get("slot"), v.get("status"), v.get("published_at") or "-",
            v.get("first_question") or "-", v.get("note") or ""))
    return 0


def main():
    ap = argparse.ArgumentParser(description="publish_queue.json helper")
    ap.add_argument("--root", default=None,
                    help="workspace 目录（默认: POETRY_WORKSPACE 环境变量，或包内 workspace/，或当前目录）")
    ap.add_argument("--date", default=None, help="日期 YYYY-MM-DD（默认今天，UTC+8）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_common(p):
        # SUPPRESS：子命令没写时不要覆盖主命令上已给的 --root / --date
        p.add_argument("--root", default=argparse.SUPPRESS,
                       help="workspace 目录（默认: POETRY_WORKSPACE 环境变量，或包内 workspace/，或当前目录）")
        p.add_argument("--date", default=argparse.SUPPRESS)

    p_next = sub.add_parser("next", help="pick the next ready video")
    add_common(p_next)
    p_next.add_argument("--now", help="HH:MM override (default: current time)")
    p_next.set_defaults(func=cmd_next)

    p_mark = sub.add_parser("mark", help="mark a slot as published")
    add_common(p_mark)
    p_mark.add_argument("--slot", required=True)
    p_mark.add_argument("--note")
    p_mark.add_argument("--note-file")
    p_mark.add_argument("--at", help="override published_at (ISO, +08:00)")
    p_mark.add_argument("--force", action="store_true")
    p_mark.set_defaults(func=cmd_mark)

    p_status = sub.add_parser("status", help="show the whole queue")
    add_common(p_status)
    p_status.set_defaults(func=cmd_status)

    args = ap.parse_args()
    args.root = os.path.abspath(os.path.expanduser(args.root)) if getattr(args, "root", None) else default_root()
    if not getattr(args, "date", None):
        args.date = today_str()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()