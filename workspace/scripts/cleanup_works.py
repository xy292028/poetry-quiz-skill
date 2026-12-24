#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日诗词 · 清理已发布满 N 小时的作品（默认 72 小时 = 3 天，见记忆 2026-12-10 规则）。

默认只干跑（列清单，不删）；确认后加 --apply 真删。
只处理 publish_queue.json 里 status=published 且有 published_at 的条目：
  · 删除 <日期>/<slot>.mp4
  · 删除 <日期>/video_<slot>/ 工作目录
不改队列、不改台账；余量不足的日期目录保持原样。

用法：
  python cleanup_works.py            # 干跑
  python cleanup_works.py --apply    # 真删
  python cleanup_works.py --hours 72 --apply
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_build as db  # noqa: E402


def parse_iso(s: str):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description="清理已发布满 N 小时的诗词视频")
    ap.add_argument("--hours", type=float, default=72.0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    now = dt.datetime.now().astimezone()
    deleted, skipped = [], []
    for name in sorted(os.listdir(db.ROOT)):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", name):
            continue
        date_dir = os.path.join(db.ROOT, name)
        q = db.load_json(os.path.join(date_dir, "publish_queue.json"))
        if not isinstance(q, dict):
            continue
        for v in q.get("videos", []):
            if v.get("status") != "published":
                continue
            pub = parse_iso(v.get("published_at", ""))
            if not pub:
                continue
            age_h = (now - pub).total_seconds() / 3600.0
            if age_h < args.hours:
                continue
            mp4 = v.get("file") or os.path.join(date_dir, f"{v.get('slot')}.mp4")
            work = os.path.join(date_dir, f"video_{v.get('slot')}")
            targets = [p for p in (mp4, work) if os.path.exists(p)]
            if not targets:
                continue
            deleted.append((v.get("slot"), pub.isoformat(timespec="seconds"), targets))
            if args.apply:
                for p in targets:
                    if os.path.isdir(p):
                        shutil.rmtree(p)
                    else:
                        os.remove(p)

    if not deleted:
        print(f"没有发布满 {args.hours} 小时的作品需要清理。")
        return
    tag = "已删除" if args.apply else "干跑（未删除，加 --apply 才删）"
    print(f"{tag}：共 {len(deleted)} 条")
    for slot, pub, targets in deleted:
        print(f"  slot={slot} published_at={pub}")
        for p in targets:
            print(f"    - {p}")


if __name__ == "__main__":
    main()