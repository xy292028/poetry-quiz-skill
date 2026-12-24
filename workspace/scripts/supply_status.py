#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日诗词 · 供题量统计。

用法：
  python supply_status.py                 # 看明天（默认）的可用题量与缺口
  python supply_status.py --date 2026-12-22
  python supply_status.py --days 3        # 看未来 N 天每天的需求（按每天 5 条、50 题估）

退出码：0=当天够用；2=有缺口。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily_build as db  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description="每日诗词 供题量统计")
    ap.add_argument("--date", default="")
    ap.add_argument("--days", type=int, default=1)
    args = ap.parse_args()

    rules = db.load_json(db.RULES_PATH)
    bank = db.load_bank()
    ledger = db.load_ledger()
    date = db.parse_date(args.date) if args.date else (dt.date.today() + dt.timedelta(days=1))
    quota = {int(k): int(v) for k, v in rules["difficulty_quota"].items()}
    n_slots = len(rules.get("slots", []))
    per_day = {d: quota[d] * n_slots for d in (1, 2, 3)}

    total = {1: 0, 2: 0, 3: 0}
    for it in bank:
        try:
            total[int(it["difficulty"])] += 1
        except Exception:
            pass
    eligible = db.eligible_by_difficulty(bank, ledger, date, rules)
    counts = {d: len(eligible[d]) for d in (1, 2, 3)}
    never = {1: 0, 2: 0, 3: 0}
    for it in bank:
        d = int(it["difficulty"])
        if not db.item_dates(ledger, it["id"]):
            never[d] += 1

    print(f"日期: {date.isoformat()}")
    print(f"题库总量: {len(bank)}  (D1={total[1]} D2={total[2]} D3={total[3]})")
    print(f"台账: 已用条目 {len(ledger.get('items', {}))} / 已记录视频 {len(ledger.get('episodes', []))} 条")
    print(f"从未使用: D1={never[1]} D2={never[2]} D3={never[3]}")
    print(f"当天可用(过冷却/次数): D1={counts[1]} D2={counts[2]} D3={counts[3]}")
    print(f"当天需求(5条×10题):   D1={per_day[1]} D2={per_day[2]} D3={per_day[3]}")

    short = {d: per_day[d] - counts[d] for d in (1, 2, 3) if counts[d] < per_day[d]}
    if short:
        print("结论: 不足 → " + " / ".join(f"D{d} 缺 {n}" for d, n in short.items()) + "，请先补题")
        sys.exit(2)

    support_days = min(counts[d] // per_day[d] for d in (1, 2, 3))
    print(f"结论: 充足。按当前可用量、不补题可支撑约 {support_days} 天（每天 5 条 50 题）。")
    if args.days > 1:
        print(f"未来 {args.days} 天预计需求: 每天 D1={per_day[1]}/D2={per_day[2]}/D3={per_day[3]}，共 {args.days * n_slots * 10} 题；"
              f"建议保持每日补题约 {max(0, args.days * n_slots * 10 - sum(counts.values()))} 条以上。")


if __name__ == "__main__":
    main()