"""Bulk portal discovery CLI for the school catalog.

The verification logic lives in
``services/teacher_service.app.services.jw_portal_probe``; the administrator UI
uses the same code for its "探测并收录" action. This script only drives the bulk
workflow over many schools.

Usage (run with the project interpreter)::

    python scripts/jw_catalog_discover.py                       # all candidates
    python scripts/jw_catalog_discover.py --only 广西科技大学
    python scripts/jw_catalog_discover.py --limit 30 --workers 16
    python scripts/jw_catalog_discover.py --verify-seed         # re-check seed

Output: ``services/teacher_service/app/data/jw_school_portals.json`` (merged
with existing verified rows, so a partial run never wipes earlier work).
"""

from __future__ import annotations

import argparse
import concurrent.futures as futures
import json
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.teacher_service.app.services import jw_portal_probe  # noqa: E402
from services.teacher_service.app.services.jw_portal_probe import _rank  # noqa: E402

CANDIDATES = ROOT / "scripts" / "data" / "jw_school_candidates.json"
SEED = ROOT / "services" / "teacher_service" / "app" / "data" / "jw_school_portals.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="探测并收录学校教务系统入口。")
    parser.add_argument("--only", help="只探测名称包含该子串的学校")
    parser.add_argument("--limit", type=int, default=0, help="最多探测多少所学校（0=全部）")
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--verify-seed", action="store_true", help="复核已收录门户是否仍可用")
    args = parser.parse_args()

    if args.verify_seed:
        existing = json.loads(SEED.read_text(encoding="utf-8")) if SEED.exists() else {"schools": []}
        schools = [
            {"school": item["school"], "domain": item.get("domain") or ""}
            for item in existing.get("schools", [])
        ]
    else:
        schools = json.loads(CANDIDATES.read_text(encoding="utf-8"))["schools"]

    if args.only:
        schools = [item for item in schools if args.only in item["school"]]
    if args.limit:
        schools = schools[: args.limit]
    if not schools:
        print("没有匹配的候选学校")
        return 1

    started = time.time()
    fetched: dict[str, list[dict]] = {}
    total_urls = sum(len(jw_portal_probe.candidate_urls(item["domain"])) for item in schools)
    print(f"探测 {len(schools)} 所学校 / {total_urls} 个候选地址…", flush=True)
    with futures.ThreadPoolExecutor(max_workers=max(4, args.workers)) as pool:
        tasks = {}
        for school in schools:
            for url in jw_portal_probe.candidate_urls(school["domain"]):
                tasks[pool.submit(jw_portal_probe.probe, url)] = school["school"]
        for job in futures.as_completed(tasks):
            fetched.setdefault(tasks[job], []).append(job.result())

    verified: list[dict] = []
    for school in schools:
        candidates = sorted(
            [item for item in fetched.get(school["school"], []) if item["login"]],
            key=_rank,
        )
        if candidates:
            best = candidates[0]
            parsed = urlparse(best["final_url"])
            row = {
                "school": school["school"],
                "domain": school["domain"],
                "system_code": best["system_code"],
                "base_url": f"{parsed.scheme}://{parsed.netloc}",
                "login_path": parsed.path or "/",
                "title": best["title"],
                "http_status": best["status"],
                "verified_at": date.today().isoformat(),
            }
            verified.append(row)
            print(f"✓ {school['school']:12s} {row['system_code']:16s} {row['base_url']}", flush=True)
        else:
            print(f"✗ {school['school']:12s} 未发现教务系统登录页（官网/教务处站点不算）", flush=True)

    if args.verify_seed:
        target = SEED.with_name("jw_school_portals_verify.json")
        report = {"_generated_at": date.today().isoformat(), "schools": verified}
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n复核结果：{len(verified)}/{len(schools)} 仍可用 → {target}")
    else:
        # Merge: a partial run must never erase previously verified schools.
        existing = json.loads(SEED.read_text(encoding="utf-8")) if SEED.exists() else {"schools": []}
        merged = {item["school"]: item for item in existing.get("schools", [])}
        for row in verified:
            merged[row["school"]] = row
        payload = {
            "_comment": "实测返回教务系统登录页的入口；学校官网/教务处站点不计入。",
            "_generated_at": date.today().isoformat(),
            "schools": sorted(merged.values(), key=lambda item: item["school"]),
        }
        SEED.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 {SEED}（本次新增/更新 {len(verified)}，累计 {len(payload['schools'])}）")
    print(f"耗时 {time.time() - started:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
