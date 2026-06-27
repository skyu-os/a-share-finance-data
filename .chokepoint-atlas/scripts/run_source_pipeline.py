#!/usr/bin/env python3
"""run_source_pipeline.py — Source Bundle 一键流水线

Chokepoint Atlas 工作流C：
  从原始材料直接跑到完整研究包。

两阶段：
  01_draft/  → 草稿（抽取+清洗）
  02_final/  → 最终研究包（交叉验证+纠错+完整输出）

用法:
  python run_source_pipeline.py <source_bundle.json> [--out-dir <dir>]
"""

import json
import os
import sys
from datetime import datetime, timezone


def load_input(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_draft(source_bundle: dict) -> dict:
    """从source bundle提取草稿输入。"""
    system_name = source_bundle.get("system", "Unknown")
    sources = source_bundle.get("sources", [])
    raw_claims = source_bundle.get("claims", source_bundle.get("themes", []))

    extraction_report = {
        "total_sources": len(sources),
        "total_claims": len(raw_claims),
        "sources_by_type": {},
        "extraction_notes": [],
    }

    for src in sources:
        st = src.get("source_type", "unknown")
        extraction_report["sources_by_type"][st] = (
            extraction_report["sources_by_type"].get(st, 0) + 1
        )

    claims = []
    for claim_entry in raw_claims:
        claim_text = claim_entry.get("claim", claim_entry.get("name", ""))
        claim_sources = claim_entry.get("sources", claim_entry.get("evidence", []))

        structured_evidence = []
        for src in claim_sources:
            # 如果source是一个字符串，尝试在sources列表中查找
            if isinstance(src, str):
                matched = next(
                    (s for s in sources if s.get("id") == src or s.get("name") == src),
                    None,
                )
                if matched:
                    structured_evidence.append({
                        "claim": claim_text,
                        "signal": matched.get("signal", "neutral"),
                        "quote_snippet": matched.get("quote", matched.get("content", "")),
                        "source": matched.get("name", matched.get("source", "")),
                        "source_type": matched.get("source_type", "其他"),
                        "source_url": matched.get("url", ""),
                        "published_date": matched.get("date", matched.get("published_date", "")),
                        "source_confidence": matched.get("confidence", "medium"),
                        "link_reason": matched.get("relevance", f"与{claim_text}相关"),
                    })
                else:
                    extraction_report["extraction_notes"].append(
                        f"找不到来源: {src}"
                    )
            elif isinstance(src, dict):
                structured_evidence.append({
                    "claim": claim_text,
                    "signal": src.get("signal", "neutral"),
                    "quote_snippet": src.get("quote", src.get("quote_snippet", "")),
                    "source": src.get("source", src.get("name", "")),
                    "source_type": src.get("source_type", "其他"),
                    "source_url": src.get("url", src.get("source_url", "")),
                    "published_date": src.get("date", src.get("published_date", "")),
                    "source_confidence": src.get("confidence", "medium"),
                    "link_reason": src.get("relevance", src.get("link_reason", "")),
                })

        claims.append({
            "claim": claim_text,
            "evidence": structured_evidence,
        })

    draft = {
        "system": system_name,
        "claims": claims,
        "stack": source_bundle.get("stack", source_bundle.get("supply_chain_stack", [])),
    }

    extraction_report["total_evidence_extracted"] = sum(
        len(c["evidence"]) for c in claims
    )

    return draft, extraction_report


def main():
    if len(sys.argv) < 2:
        print("用法: python run_source_pipeline.py <source_bundle.json> [--out-dir <dir>]")
        sys.exit(1)

    input_file = sys.argv[1]
    out_dir = "pipeline_output"
    if "--out-dir" in sys.argv:
        idx = sys.argv.index("--out-dir")
        if idx + 1 < len(sys.argv):
            out_dir = sys.argv[idx + 1]

    bundle = load_input(input_file)

    # 第一阶段：草稿
    draft_dir = os.path.join(out_dir, "01_draft")
    os.makedirs(draft_dir, exist_ok=True)

    draft_input, extraction_report = extract_draft(bundle)

    with open(os.path.join(draft_dir, "draft_pack_input.json"), "w", encoding="utf-8") as f:
        json.dump(draft_input, f, ensure_ascii=False, indent=2)

    with open(os.path.join(draft_dir, "extraction_report.json"), "w", encoding="utf-8") as f:
        json.dump(extraction_report, f, ensure_ascii=False, indent=2)

    print(f"第一阶段草稿完成: {draft_dir}/")

    # 第二阶段：运行build_research_pack
    from build_research_pack import main as build_main

    final_dir = os.path.join(out_dir, "02_final_pack")
    sys.argv = [
        "build_research_pack.py",
        os.path.join(draft_dir, "draft_pack_input.json"),
        "--out-dir",
        final_dir,
    ]
    build_main()

    print(f"\n完整流水线完成!")
    print(f"  草稿: {draft_dir}/")
    print(f"  最终研究包: {final_dir}/")


if __name__ == "__main__":
    main()
