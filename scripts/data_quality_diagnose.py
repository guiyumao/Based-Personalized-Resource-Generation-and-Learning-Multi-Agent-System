"""数据质量只读诊断：量化 408 知识库的三项指标 + 问题清单。

严格只读：不写数据库、不改文件、不触发模型调用。复用业务层的
coverage() / plan_preflight() / ChromaRetriever，避免另写判定逻辑失真。

用法：
    python scripts/data_quality_diagnose.py [--json OUT.json]

指标：
  1. coverage>0 的知识点数（knowledge_documents.coverage 四要素口径）
  2. plan_preflight READY 率（精确知识点名 + active 版本 + 检索可用）
  3. 检索命中率（有 corpus 源的点，retrieve 是否返回该点 chunk）
  附：旧占位 active 版本（corpus 文件缺失/路径越界）清单
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from common.models.learning import KnowledgeVersion, KnowledgePoint, SystemSubject
from services.agent_service.app.services.knowledge_documents import coverage
from services.agent_service.app.services.plan_knowledge import KNOWLEDGE_ROOT, plan_preflight
from services.agent_service.app.services.rag import ChromaRetriever

CODES = ("data_structures", "computer_networks", "computer_architecture", "operating_systems")
DB_PATH = ROOT / "artifacts" / "local-start-20261019" / "runtime.sqlite"
CORPUS = (KNOWLEDGE_ROOT / "knowledge_base" / "corpus").resolve()


def load_session():
    engine = create_engine(f"sqlite+pysqlite:///{DB_PATH}", connect_args={"timeout": 60})
    return sessionmaker(bind=engine, expire_on_commit=False)()


def stale_active_versions(db) -> list[dict]:
    """active 版本但 corpus 文件缺失或路径越界 = 旧占位，会污染 READY 判定。"""
    stale = []
    for v in db.query(KnowledgeVersion).filter_by(is_active=True).all():
        if not v.corpus_path:
            stale.append({"id": v.id, "point": v.knowledge_point, "reason": "NO_CORPUS_PATH"})
            continue
        path = (KNOWLEDGE_ROOT / v.corpus_path).resolve()
        if not path.is_relative_to(CORPUS):
            stale.append({"id": v.id, "point": v.knowledge_point, "reason": "PATH_OUTSIDE_CORPUS"})
        elif not path.is_file():
            stale.append({"id": v.id, "point": v.knowledge_point, "reason": "FILE_MISSING", "path": str(path)})
    return stale


def diagnose() -> dict:
    db = load_session()
    result: dict = {"db": str(DB_PATH.relative_to(ROOT)), "subjects": [], "total_points": 0}
    retriever = ChromaRetriever()
    index_available = bool(getattr(retriever, "is_available", False))
    result["index_available"] = index_available

    all_ready = 0
    all_covered = 0
    all_retrieval_ok = 0
    all_retrieval_checked = 0

    for code in CODES:
        subject = db.query(SystemSubject).filter_by(code=code).first()
        if subject is None:
            result["subjects"].append({"code": code, "error": "SUBJECT_MISSING"})
            continue
        cov = coverage(db, subject.id)
        covered_ids = {p["id"] for p in cov["points"] if p["covered"]}
        points = db.query(KnowledgePoint).filter_by(subject_id=subject.id).order_by(KnowledgePoint.id).all()

        ready_ids: set[int] = set()
        retrieval_ok: set[int] = set()
        retrieval_checked: set[int] = set()
        point_rows = []
        for p in points:
            pre = plan_preflight(db, 0, code, p.name, record_gap=False)
            if pre.get("ready"):
                ready_ids.add(p.id)
            # plan_preflight 内部已做完整检索验证（lexical + source/version 匹配），
            # usable_chunks 非空即"检索命中且版本一致"，直接复用，避免二次检索。
            has_published = bool(pre.get("published_versions"))
            if has_published:
                retrieval_checked.add(p.id)
                if pre.get("usable_chunks"):
                    retrieval_ok.add(p.id)
            point_rows.append({
                "id": p.id,
                "name": p.name,
                "covered": p.id in covered_ids,
                "ready": bool(pre.get("ready")),
                "reason": None if pre.get("ready") else _pre_reason(pre),
                "published_versions": len(pre.get("published_versions") or []),
                "usable_chunks": len(pre.get("usable_chunks") or []),
                "public_resources": pre.get("public_resources", 0),
            })

        s_ready = len(ready_ids)
        s_covered = len(covered_ids)
        s_ret_ok = len(retrieval_ok)
        s_ret_checked = len(retrieval_checked)
        all_ready += s_ready
        all_covered += s_covered
        all_retrieval_ok += s_ret_ok
        all_retrieval_checked += s_ret_checked
        result["total_points"] += len(points)
        result["subjects"].append({
            "code": code,
            "name": subject.name,
            "total_points": len(points),
            "covered_points": s_covered,
            "coverage_ratio": round(s_covered / len(points), 4) if points else None,
            "ready_points": s_ready,
            "ready_ratio": round(s_ready / len(points), 4) if points else None,
            "retrieval_checked": s_ret_checked,
            "retrieval_ok": s_ret_ok,
            "points": point_rows,
        })

    total = result["total_points"]
    result["summary"] = {
        "total_points": total,
        "covered_points": all_covered,
        "coverage_ratio": round(all_covered / total, 4) if total else None,
        "ready_points": all_ready,
        "ready_ratio": round(all_ready / total, 4) if total else None,
        "retrieval_checked": all_retrieval_checked,
        "retrieval_ok": all_retrieval_ok,
        "retrieval_hit_ratio": round(all_retrieval_ok / all_retrieval_checked, 4) if all_retrieval_checked else None,
    }
    result["stale_active_versions"] = stale_active_versions(db)
    db.close()
    return result


def _pre_reason(pre: dict) -> str:
    if pre.get("retrieval_error"):
        return "INDEX_UNAVAILABLE"
    if not pre.get("published_versions"):
        return "PUBLISHED_CONTENT_MISSING"
    return "NOT_READY"


def gate_failures(data: dict, thresholds: dict) -> list[str]:
    """按阈值判定门禁失败项；三项指标 + 旧占位 + 索引可用性。"""
    failures: list[str] = []
    s = data["summary"]
    if not data.get("index_available"):
        failures.append("检索索引不可用")
    for key, label in (
        ("coverage_ratio", "coverage 覆盖率"),
        ("ready_ratio", "plan_preflight READY 率"),
        ("retrieval_hit_ratio", "检索命中率"),
    ):
        value = s.get(key)
        floor = thresholds[key]
        if value is None or value < floor:
            failures.append(f"{label} {value} < 阈值 {floor}")
    for sub in data["subjects"]:
        if "error" in sub:
            failures.append(f"学科 {sub['code']}: {sub['error']}")
    if data["stale_active_versions"]:
        failures.append(f"存在 {len(data['stale_active_versions'])} 个旧占位 active 版本")
    return failures


def main() -> int:
    ap = argparse.ArgumentParser(description="408 知识库数据质量只读诊断 / 门禁")
    ap.add_argument("--json", type=Path, help="可选：输出完整 JSON 到文件")
    ap.add_argument("--fail-under", type=float, default=None,
                    help="三项指标统一阈值；低于则退出码 1（默认 1.0 即全绿门禁）")
    ap.add_argument("--coverage-floor", type=float, default=None)
    ap.add_argument("--ready-floor", type=float, default=None)
    ap.add_argument("--retrieval-floor", type=float, default=None)
    args = ap.parse_args()

    data = diagnose()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    s = data["summary"]
    print("=== 408 数据质量诊断（只读）===")
    print(f"数据库: {data['db']}  索引可用: {data['index_available']}")
    print(f"知识点总数: {s['total_points']}")
    print(f"1) coverage>0 知识点: {s['covered_points']}/{s['total_points']} = {s['coverage_ratio']}")
    print(f"2) plan_preflight READY: {s['ready_points']}/{s['total_points']} = {s['ready_ratio']}")
    print(f"3) 检索命中: {s['retrieval_ok']}/{s['retrieval_checked']} = {s['retrieval_hit_ratio']}")
    print(f"旧占位 active 版本: {len(data['stale_active_versions'])}")
    for v in data["stale_active_versions"][:15]:
        print(f"   - v{v['id']} {v['point']}: {v['reason']}")
    print("\n--- 分学科 ---")
    for sub in data["subjects"]:
        if "error" in sub:
            print(f"  {sub['code']}: {sub['error']}")
            continue
        print(f"  {sub['code']:22} pts={sub['total_points']:3} cov={sub['covered_points']:3} ({sub['coverage_ratio']}) "
              f"ready={sub['ready_points']:3} ({sub['ready_ratio']}) ret={sub['retrieval_ok']}/{sub['retrieval_checked']}")

    default_floor = args.fail_under if args.fail_under is not None else 1.0
    thresholds = {
        "coverage_ratio": args.coverage_floor if args.coverage_floor is not None else default_floor,
        "ready_ratio": args.ready_floor if args.ready_floor is not None else default_floor,
        "retrieval_hit_ratio": args.retrieval_floor if args.retrieval_floor is not None else default_floor,
    }
    failures = gate_failures(data, thresholds)
    if failures:
        print("\nDATA_QUALITY_GATE: FAIL")
        for f in failures:
            print("  - " + f)
        return 1
    print("\nDATA_QUALITY_GATE: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
