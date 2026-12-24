#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日诗词 · 每日组题 + 批量出片（台账 v2）

2026-12-21 旧 PC 丢失后按豆包记忆里的「选题与复用规则」重建。

用法：
  python daily_build.py --date 2026-12-22             # 组题并渲染当天 5 档
  python daily_build.py --date 2026-12-22 --dry-run   # 只组题校验（不渲染、不写文件、不记台账）
  python daily_build.py --date 2026-12-22 --only 0500 # 只处理一档
  python daily_build.py --date 2026-12-22 --force     # 忽略就绪保护重建（已有 questions.json 时沿用原题）
  python daily_build.py --date 2026-12-22 --only 1900 --force --skip-tts   # 单条重渲（不改题）
  python daily_build.py --date 2026-12-22 --reselect  # 强制重新组题

规则（见 rules/reuse_rules.json）：
  · 条目 45 天冷却，180 天内最多使用 3 次
  · 同诗篇：硬冷却 poem_days（现行 0 天）+ 7 天软避让
  · 同日 5 条零交叉；7 天内两条视频共享 ≤1 题；30 天内题集 Jaccard ≤0.25
  · 10 题题集哈希永久唯一
  · 每条 10 题：D1×2 + D2×5 + D3×3，难度升序，首题 D1
  · 同视频 first / ans / source / full 唯一；选项防泄题；字母 3/3/2/2 且相邻不重复
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK_PATH = os.path.join(ROOT, "bank", "poem_bank.json")
USED_PATH = os.path.join(ROOT, "state", "used.json")
RULES_PATH = os.path.join(ROOT, "rules", "reuse_rules.json")
TEMPLATE_PATH = os.path.join(ROOT, "config_template.json")

DEFAULT_TITLE = "古诗词快问快答，看看你能答对几道#诗词"
TITLE = DEFAULT_TITLE  # 运行时可由 config_template.json 的 publish_title 覆盖

# poetry-quiz-video skill 的查找顺序（可用 --skill 或环境变量 POETRY_SKILL_DIR 显式指定）
SKILL_CANDIDATES = [
    os.environ.get("POETRY_SKILL_DIR", ""),
    os.path.join(ROOT, "skills", "poetry-quiz-video"),
    os.path.join(ROOT, "skill", "poetry-quiz-video"),
    os.path.join(os.path.dirname(ROOT), "skills", "poetry-quiz-video"),
    os.path.join(os.path.dirname(ROOT), "poetry-quiz-video"),
]


class BankShortage(Exception):
    def __init__(self, message: str, detail: dict):
        super().__init__(message)
        self.detail = detail


# --------------------------------------------------------------------------- 基础工具

def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(str(s)[:10])


def load_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json_atomic(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def find_skill(explicit: str = "") -> str:
    cands = ([explicit] if explicit else []) + SKILL_CANDIDATES
    for c in cands:
        if c and os.path.exists(os.path.join(c, "scripts", "build_all.py")):
            return c
    raise SystemExit("找不到 poetry-quiz-video Skill（需要 scripts/build_all.py）。可用 --skill 或环境变量 POETRY_SKILL_DIR 指定。")


def normalize_text(s: str) -> str:
    return re.sub(r"[\s，。、！？；：,.!?;:“”\"'‘’《》()（）]", "", str(s or ""))


def poem_key(source: str) -> str:
    m = re.search(r"《([^》]+)》", str(source or ""))
    if m:
        return m.group(1)
    return str(source or "").strip()


def full_line(item: dict) -> str:
    first = str(item["first"]).strip().rstrip("，,。.")
    ans = str(item["ans"]).strip().rstrip("。.")
    return f"{first}，{ans}。"


def episode_hash(ids) -> str:
    payload = "|".join(sorted(str(i) for i in ids))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- 题库 / 台账

def load_bank():
    bank = load_json(BANK_PATH)
    if not isinstance(bank, list) or not bank:
        raise SystemExit(f"题库不存在或为空: {BANK_PATH}")
    return bank


def empty_ledger():
    return {"version": 2, "items": {}, "episodes": [], "hashes": []}


def load_ledger():
    data = load_json(USED_PATH)
    if not data:
        return empty_ledger()
    if isinstance(data, list):
        # 兼容 v1 列表：逐条 {"id","date",...} -> episodes
        eps = {}
        for rec in data:
            if not isinstance(rec, dict):
                continue
            d = str(rec.get("date", ""))[:10]
            slot = str(rec.get("slot", "")) or "0000"
            iid = rec.get("id") or rec.get("question_id")
            if not d or not iid:
                continue
            eps.setdefault((d, slot), []).append(iid)
        ledger = empty_ledger()
        for (d, slot), ids in sorted(eps.items()):
            ledger["episodes"].append({"date": d, "slot": slot, "ids": ids, "hash": episode_hash(ids), "first": ""})
        rebuild_index(ledger)
        return ledger
    ledger = dict(empty_ledger())
    ledger.update({k: data.get(k, ledger[k]) for k in ("version", "items", "episodes", "hashes")})
    if not ledger["episodes"] and ledger.get("items"):
        # 只有 items 没有 episodes：保留 items 原样
        pass
    return ledger


def rebuild_index(ledger) -> None:
    items = {}
    hashes = []
    for ep in ledger.get("episodes", []):
        for iid in ep.get("ids", []):
            rec = items.setdefault(iid, {"dates": []})
            if ep["date"] not in rec["dates"]:
                rec["dates"].append(ep["date"])
        h = ep.get("hash")
        if h and h not in hashes:
            hashes.append(h)
    for rec in items.values():
        rec["dates"].sort()
    ledger["items"] = items
    ledger["hashes"] = hashes
    ledger["version"] = 2


def item_dates(ledger, item_id: str):
    rec = ledger.get("items", {}).get(item_id)
    if not rec:
        return []
    if isinstance(rec, list):
        return list(rec)
    return list(rec.get("dates", []))


def record_episode(ledger, date_str: str, slot: str, ids, hash_: str, first_line: str) -> None:
    ledger["episodes"] = [
        ep for ep in ledger.get("episodes", [])
        if not (ep.get("date") == date_str and ep.get("slot") == slot)
    ]
    ledger["episodes"].append({
        "date": date_str,
        "slot": slot,
        "ids": list(ids),
        "hash": hash_,
        "first": first_line,
        "built_at": now_iso(),
    })
    rebuild_index(ledger)


# --------------------------------------------------------------------------- 选题

def _poems_used_within(ledger, bank_by_id, date: dt.date, days: int):
    out = set()
    if days <= 0:
        return out
    for ep in ledger.get("episodes", []):
        delta = (date - parse_date(ep["date"])).days
        if 0 <= delta < days:
            for iid in ep.get("ids", []):
                it = bank_by_id.get(iid)
                if it:
                    out.add(poem_key(it.get("source", "")))
    return out


def eligible_by_difficulty(bank, ledger, date: dt.date, rules: dict):
    """返回 {1:[...],2:[...],3:[...]}：当天可用的条目（45 天冷却 / 180 天≤3 次 / 诗篇硬冷却）。"""
    cd = rules["cooldown"]
    item_days = int(cd["item_days"])
    max_uses = int(cd["item_max_uses_180d"])
    poem_days = int(cd.get("poem_days", 0))
    bank_by_id = {it["id"]: it for it in bank}
    hard_poems = _poems_used_within(ledger, bank_by_id, date, poem_days)
    out = {1: [], 2: [], 3: []}
    for it in bank:
        try:
            d = int(it["difficulty"])
        except (KeyError, TypeError, ValueError):
            continue
        if d not in out:
            continue
        parsed = [parse_date(x) for x in item_dates(ledger, it["id"])]
        if any(0 <= (date - x).days < item_days for x in parsed):
            continue
        if sum(1 for x in parsed if 0 <= (date - x).days < 180) >= max_uses:
            continue
        if poem_days > 0 and poem_key(it.get("source", "")) in hard_poems:
            continue
        out[d].append(it)
    return out


def _video_lines_unique(items) -> bool:
    for field in ("first", "ans", "source", "full"):
        vals = [normalize_text(it.get("ans")) if field == "ans" else
                (normalize_text(it.get("first")) if field == "first" else
                 (it.get("source", "") if field == "source" else normalize_text(full_line(it))))
                for it in items]
        if len(set(vals)) != len(vals):
            return False
    return True


def _validate_similarity(video_id_sets, ledger, date: dt.date, rules: dict):
    sim = rules["similarity"]
    pair_days = int(sim.get("window_pair_days", 7))
    jac_days = int(sim.get("window_jaccard_days", 30))
    max_shared = int(sim.get("pair_max_shared_within_7d", 1))
    jac_max = float(sim.get("jaccard_30d_max", 0.25))
    cur = [set(s) for s in video_id_sets]
    if int(sim.get("same_day_overlap", 0)) == 0:
        for i in range(len(cur)):
            for j in range(i + 1, len(cur)):
                if cur[i] & cur[j]:
                    return False, "同日两条视频题目交叉"
    for ep in ledger.get("episodes", []):
        delta = (date - parse_date(ep["date"])).days
        if delta < 0:
            continue
        prev = set(ep.get("ids", []))
        for S in cur:
            shared = len(S & prev)
            if delta < pair_days and shared > max_shared:
                return False, f"与 {ep['date']} {ep.get('slot')} 在 {pair_days} 天内共享 {shared} 题"
            if delta < jac_days:
                union = len(S | prev)
                if union and (shared / union) > jac_max:
                    return False, f"与 {ep['date']} {ep.get('slot')} 在 {jac_days} 天内 Jaccard>={jac_max}"
    return True, ""


def select_day(bank, ledger, date: dt.date, rules: dict, slots, tries: int = 400):
    """为 date 的 slots 选出互不交叉的题集。返回 list[list[item]]（与 slots 同序）。"""
    quota = {int(k): int(v) for k, v in rules["difficulty_quota"].items()}
    n_slots = len(slots)
    need = {d: quota[d] * n_slots for d in (1, 2, 3)}
    eligible = eligible_by_difficulty(bank, ledger, date, rules)
    counts = {d: len(eligible[d]) for d in (1, 2, 3)}
    shortage = {d: need[d] - counts[d] for d in (1, 2, 3) if counts[d] < need[d]}
    if shortage:
        detail = {"need": need, "eligible": counts, "shortage": shortage}
        raise BankShortage(
            f"可用题量不足：需要 D1={need[1]}/D2={need[2]}/D3={need[3]}，"
            f"当前可用 D1={counts[1]}/D2={counts[2]}/D3={counts[3]}，"
            f"缺口 D1={max(0, shortage.get(1, 0))}/D2={max(0, shortage.get(2, 0))}/D3={max(0, shortage.get(3, 0))}。请先补题。",
            detail,
        )

    bank_by_id = {it["id"]: it for it in bank}
    soft_days = int(rules["cooldown"].get("poem_soft_avoid_days", 0))
    soft_poems = _poems_used_within(ledger, bank_by_id, date, soft_days)
    hashes = set(ledger.get("hashes", []))
    last_reason = ""

    for attempt in range(tries):
        rng = random.Random(f"{date.isoformat()}|{'/'.join(slots)}|{attempt}")
        per_video = {i: {1: [], 2: [], 3: []} for i in range(n_slots)}
        for d in (1, 2, 3):
            fresh, soft = [], []
            for it in eligible[d]:
                (soft if poem_key(it.get("source", "")) in soft_poems else fresh).append(it)
            rng.shuffle(fresh)
            rng.shuffle(soft)
            pool = fresh + soft
            picked = pool[: need[d]]
            idx = 0
            for i in range(n_slots):
                per_video[i][d] = picked[idx: idx + quota[d]]
                idx += quota[d]
        videos = []
        ok = True
        for i in range(n_slots):
            items = per_video[i][1] + per_video[i][2] + per_video[i][3]
            if not _video_lines_unique(items):
                ok, last_reason = False, "同视频 first/ans/source/full 重复"
                break
            h = episode_hash([it["id"] for it in items])
            if h in hashes:
                ok, last_reason = False, "题集哈希与历史重复"
                break
            videos.append(items)
        if not ok:
            continue
        if len({episode_hash([it["id"] for it in v]) for v in videos}) != n_slots:
            continue
        ok, last_reason = _validate_similarity([[it["id"] for it in v] for v in videos], ledger, date, rules)
        if not ok:
            continue
        return videos
    raise RuntimeError(f"组题失败（{tries} 次尝试）：{last_reason}")


# --------------------------------------------------------------------------- 选项 / 字母

def assign_letters(n: int, rng: random.Random, rules: dict):
    counts = list(rules.get("letters", {}).get("counts", [3, 3, 2, 2]))
    if sum(counts) != n:
        counts = [3, 3, 2, 2] if n == 10 else [counts[0] + (n - sum(counts))] + counts[1:]
    letters = []
    for L, c in zip("ABCD", counts):
        letters.extend([L] * max(0, c))
    max_run = max(1, int(rules.get("letters", {}).get("max_consecutive", 1)))
    for _ in range(2000):
        rng.shuffle(letters)
        run, good = 1, True
        for i in range(1, len(letters)):
            run = run + 1 if letters[i] == letters[i - 1] else 1
            if run > max_run:
                good = False
                break
        if good:
            return letters
    return letters


def build_answer_pool(bank):
    seen = {}
    for it in bank:
        ans = str(it.get("ans", "")).strip().rstrip("。.")
        if not ans:
            continue
        key = normalize_text(ans)
        if key and key not in seen:
            seen[key] = ans
    return list(seen.values())


def build_questions(items, rng: random.Random, answer_pool, rules: dict):
    n = len(items)
    letters = assign_letters(n, rng, rules)
    lines = set()
    for it in items:
        lines.add(normalize_text(it["first"]))
        lines.add(normalize_text(it["ans"]))
        lines.add(normalize_text(full_line(it)))
    questions = []
    for i, it in enumerate(items):
        correct = str(it["ans"]).strip().rstrip("。.")
        cn = normalize_text(correct)
        candidates = []
        for a in answer_pool:
            na = normalize_text(a)
            if not na or na == cn:
                continue
            if na in lines:  # 本视频任何一题的任一行都不许当干扰项（防泄题）
                continue
            if any(len(L) >= 4 and L != cn and (na in L or L in na) for L in lines):
                continue
            candidates.append(a)
        same_len = [a for a in candidates if abs(len(normalize_text(a)) - len(cn)) <= 1]
        pool = same_len if len(same_len) >= 3 else candidates
        rng.shuffle(pool)
        chosen = []
        chosen_norm = set()
        for a in pool:
            na = normalize_text(a)
            if na in chosen_norm:
                continue
            if any(na in x or x in na for x in chosen_norm):
                continue
            chosen.append(a)
            chosen_norm.add(na)
            if len(chosen) == 3:
                break
        if len(chosen) < 3:
            raise RuntimeError(f"为「{it['first']}」找不到足够干扰项（候选 {len(candidates)}）")
        opts = [None] * 4
        idx = "ABCD".index(letters[i])
        opts[idx] = correct
        others = [k for k in range(4) if k != idx]
        for k, a in zip(others, chosen):
            opts[k] = a
        questions.append({
            "n": i + 1,
            "id": it["id"],
            "first": it["first"],
            "ans": correct,
            "letter": letters[i],
            "full": full_line(it),
            "difficulty": int(it["difficulty"]),
            "source": it.get("source", ""),
            "opts": opts,
        })
    return questions


# --------------------------------------------------------------------------- 工程 / 渲染

def write_project(date_dir: str, slot: str, questions, template: dict) -> str:
    proj = os.path.join(date_dir, f"video_{slot}")
    os.makedirs(proj, exist_ok=True)
    with open(os.path.join(proj, "config.json"), "w", encoding="utf-8") as f:
        json.dump(template, f, ensure_ascii=False, indent=2)
    with open(os.path.join(proj, "questions.json"), "w", encoding="utf-8") as f:
        json.dump(questions, f, ensure_ascii=False, indent=1)
    return proj


def probe_media(ffprobe: str, path: str) -> dict:
    out = subprocess.check_output([
        ffprobe, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path,
    ], text=True, encoding="utf-8", errors="ignore")
    data = json.loads(out)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), {})
    fps = v.get("avg_frame_rate") or v.get("r_frame_rate") or "0/1"
    num, den = fps.split("/")
    fps_val = round(float(num) / float(den), 3) if float(den) else 0.0
    return {
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": fps_val,
        "video_codec": v.get("codec_name"),
        "audio_codec": a.get("codec_name"),
        "duration": round(float(data["format"]["duration"]), 3),
        "size_bytes": int(data["format"]["size"]),
    }


def upsert_queue(date_dir: str, date_str: str, entry: dict) -> str:
    path = os.path.join(date_dir, "publish_queue.json")
    q = load_json(path)
    if not isinstance(q, dict) or "videos" not in q:
        q = {"date": date_str, "title": TITLE, "created_at": now_iso(), "videos": []}
    vids = [v for v in q.get("videos", []) if v.get("slot") != entry["slot"]]
    old = next((v for v in q.get("videos", []) if v.get("slot") == entry["slot"]), None)
    if old and old.get("status") == "published":
        entry = dict(entry)
        entry["status"] = "published"
        if old.get("published_at"):
            entry["published_at"] = old["published_at"]
        if old.get("note"):
            entry["note"] = old["note"]
    else:
        entry.setdefault("status", "ready")
    vids.append(entry)
    order = {s: i for i, s in enumerate(["0500", "0800", "1600", "1900", "2100"])}
    vids.sort(key=lambda v: order.get(v.get("slot", ""), 99))
    q["videos"] = vids
    q.setdefault("date", date_str)
    q.setdefault("title", TITLE)
    save_json_atomic(path, q)
    return path


# --------------------------------------------------------------------------- 展示

def print_questions(slot: str, questions) -> None:
    print(f"\n[{slot}] {questions[0]['first']} … 共 {len(questions)} 题  hash={episode_hash([q['id'] for q in questions])[:12]}")
    for q in questions:
        print(f"  Q{q['n']:>2} D{q['difficulty']} ({q['letter']}) {q['first']} → {q['ans']}")
        print(f"        opts: A.{q['opts'][0]} | B.{q['opts'][1]} | C.{q['opts'][2]} | D.{q['opts'][3]}")


# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description="每日诗词 组题 + 批量出片（台账 v2）")
    ap.add_argument("--date", default="", help="目标日期 YYYY-MM-DD，默认明天")
    ap.add_argument("--dry-run", action="store_true", help="只组题校验，不渲染不写文件不记台账")
    ap.add_argument("--force", action="store_true", help="忽略就绪保护强制重建（已有 questions.json 时沿用原题）")
    ap.add_argument("--reselect", action="store_true", help="强制重新组题（覆盖该档 questions.json 与台账记录）")
    ap.add_argument("--only", default="", help="只处理某一档，如 0500")
    ap.add_argument("--skip-tts", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    ap.add_argument("--skip-video", action="store_true")
    ap.add_argument("--force-tts", action="store_true")
    ap.add_argument("--skill", default="")
    args = ap.parse_args()

    date = parse_date(args.date) if args.date else (dt.date.today() + dt.timedelta(days=1))
    date_str = date.isoformat()
    rules = load_json(RULES_PATH)
    if not rules:
        raise SystemExit(f"缺少规则文件: {RULES_PATH}")
    bank = load_bank()
    ledger = load_ledger()
    template = load_json(TEMPLATE_PATH)
    if not template:
        raise SystemExit(f"缺少配置模板: {TEMPLATE_PATH}")
    global TITLE
    TITLE = str(template.get("publish_title") or DEFAULT_TITLE)

    all_slots = list(rules.get("slots", ["0500", "0800", "1600", "1900", "2100"]))
    slots = [args.only] if args.only else all_slots
    for s in slots:
        if s not in all_slots:
            raise SystemExit(f"未知 slot: {s}（可选 {all_slots}）")

    date_dir = os.path.join(ROOT, date_str)
    queue = load_json(os.path.join(date_dir, "publish_queue.json")) or {}
    done = {
        v.get("slot") for v in queue.get("videos", [])
        if v.get("status") in ("ready", "published") and v.get("file") and os.path.exists(v.get("file", ""))
    }
    pending = slots if (args.force or args.reselect) else [s for s in slots if s not in done]

    if args.dry_run:
        pending = slots

    if not pending:
        print(f"[就绪保护] {date_str} 的 {slots} 均已 ready/published 且文件存在，跳过重建。")
        return

    # ---- 分组：哪些档需要重新组题，哪些沿用已有 questions.json
    fresh_slots, reuse_slots = [], []
    for s in pending:
        qpath = os.path.join(date_dir, f"video_{s}", "questions.json")
        if args.reselect or args.dry_run or not os.path.exists(qpath):
            fresh_slots.append(s)
        else:
            reuse_slots.append(s)

    questions_by_slot = {}
    for s in reuse_slots:
        questions_by_slot[s] = load_json(os.path.join(date_dir, f"video_{s}", "questions.json"))
        print(f"[沿用原题] {date_str} {s} 已有 questions.json（{len(questions_by_slot[s])} 题）")

    remaining_ledger = ledger
    if args.dry_run and (args.force or args.only):
        remaining_ledger = json.loads(json.dumps(ledger))
        # 干跑重选某档时，先剔除该档旧记录，模拟“重选”
        for s in fresh_slots:
            for ep in list(remaining_ledger.get("episodes", [])):
                if ep.get("date") == date_str and ep.get("slot") == s:
                    remaining_ledger["episodes"].remove(ep)
            rebuild_index(remaining_ledger)

    if fresh_slots:
        try:
            selected = select_day(bank, remaining_ledger, date, rules, fresh_slots)
        except BankShortage as exc:
            print(f"[题库不足] {exc}", file=sys.stderr)
            print(json.dumps(exc.detail, ensure_ascii=False), file=sys.stderr)
            sys.exit(2)
        answer_pool = build_answer_pool(bank)
        for s, items in zip(fresh_slots, selected):
            rng = random.Random(f"opts|{date_str}|{s}|{episode_hash([it['id'] for it in items])}")
            questions_by_slot[s] = build_questions(items, rng, answer_pool, rules)

    if args.dry_run:
        for s in pending:
            print_questions(s, questions_by_slot[s])
        print(f"\n[dry-run] {date_str} 组题通过，共 {len(pending)} 条，未写文件、未记台账。")
        return

    # ---- 渲染前先检查关键依赖
    skill = find_skill(args.skill)
    bgm = str(template.get("bgm_path", "") or "")
    if bgm and not os.path.isabs(bgm):
        bgm = os.path.join(ROOT, bgm)  # 相对路径按 workspace 根目录解析
    if not bgm or not os.path.exists(bgm):
        print(f"[缺素材] 固定 BGM 不存在: {bgm}", file=sys.stderr)
        print("  请在 config_template.json 的 bgm_path 填入你的 BGM 文件（绝对路径，或相对 workspace 根目录的路径）；不要用别的音乐替代。", file=sys.stderr)
        sys.exit(3)
    template = dict(template)
    template["bgm_path"] = os.path.abspath(bgm)
    ffprobe = str(template.get("ffprobe", "") or "") or (shutil.which("ffprobe") or "")
    if not ffprobe or not os.path.exists(ffprobe):
        raise SystemExit("找不到 ffprobe：请安装 ffmpeg 并加入 PATH，或在 config_template.json 的 ffprobe 字段写绝对路径。")
    template["ffprobe"] = ffprobe
    ffmpeg = str(template.get("ffmpeg", "") or "")
    if ffmpeg and not os.path.isabs(ffmpeg):
        ffmpeg = os.path.join(ROOT, ffmpeg)
    if ffmpeg and os.path.exists(ffmpeg):
        template["ffmpeg"] = os.path.abspath(ffmpeg)
    else:
        template["ffmpeg"] = shutil.which("ffmpeg") or ""

    extra = []
    if args.skip_tts:
        extra.append("--skip-tts")
    if args.skip_audio:
        extra.append("--skip-audio")
    if args.skip_video:
        extra.append("--skip-video")
    if args.force_tts:
        extra.append("--force-tts")

    for s in pending:
        questions = questions_by_slot[s]
        proj = write_project(date_dir, s, questions, template)
        out_mp4 = os.path.join(date_dir, f"{s}.mp4")
        print(f"\n=== 构建 {date_str} {s} → {out_mp4}")
        cmd = [sys.executable, os.path.join(skill, "scripts", "build_all.py"), "--project", proj, "--output", out_mp4] + extra
        print("$", " ".join(cmd), flush=True)
        t0 = time.time()
        subprocess.run(cmd, check=True)
        print(f"=== 构建完成 {time.time() - t0:.1f}s")
        info = probe_media(ffprobe, out_mp4)
        meta = load_json(os.path.join(proj, "work", "audio_meta.json")) or {}
        ids = [q["id"] for q in questions]
        h = episode_hash(ids)
        entry = {
            "slot": s,
            "time": rules.get("slot_times", {}).get(s, f"{s[:2]}:{s[2:]}"),
            "file": out_mp4,
            "status": "ready",
            "size_bytes": info["size_bytes"],
            "duration_sec": info["duration"],
            "width": info["width"],
            "height": info["height"],
            "fps": info["fps"],
            "video_codec": info["video_codec"],
            "audio_codec": info["audio_codec"],
            "lufs": meta.get("final_lufs"),
            "tp": meta.get("final_tp"),
            "sha256": sha256_file(out_mp4),
            "questions_hash": h,
            "first_question": questions[0]["first"],
            "title": TITLE,
            "built_at": now_iso(),
        }
        if s not in reuse_slots or args.reselect:
            record_episode(ledger, date_str, s, ids, h, questions[0]["first"])
            save_json_atomic(USED_PATH, ledger)
        qpath = upsert_queue(date_dir, date_str, entry)
        print(f"[队列] {qpath} ← {s} {info['size_bytes']} B / {info['duration']} s / LUFS {entry['lufs']} / TP {entry['tp']}")

    print("\n全部完成。")
    final = load_json(os.path.join(date_dir, "publish_queue.json")) or {}
    for v in final.get("videos", []):
        print(f"  {v['slot']} {v['status']:<9} {v['file']}  {v.get('size_bytes')} B  {v.get('duration_sec')} s")


if __name__ == "__main__":
    main()