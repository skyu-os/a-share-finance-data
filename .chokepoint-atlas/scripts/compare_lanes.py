#!/usr/bin/env python3
"""compare_lanes.py — 多条 Lane 横向比较

Chokepoint Atlas 工作流B：
  对多条research lane进行标准化评分和优先级排序。

用法:
  python compare_lanes.py <input_file.json> [--out-dir <dir>]
"""

import json
import os
import sys
from datetime import datetime, timezone


def load_input(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def score_lane(lane: dict) -> dict:
    """对单条lane进行多维评分。"""

    # 从lane数据中提取评分因子
    market_size = lane.get("market_size_score", 5)  # 1-10
    bottleneck_severity = lane.get("bottleneck_severity", 5)  # 1-10
    evidence_quality = lane.get("evidence_quality_score", 5)  # 1-10
    timeliness = lane.get("timeliness_score", 5)  # 1-10
    moat_width = lane.get("moat_width", 5)  # 1-10
    risk_level = lane.get("risk_level", 5)  # 1-10（高=高风险）

    # 综合评分（市场吸引力 × 瓶颈紧迫性 × 证据充分性 ÷ 风险）
    opportunity_score = round(
        (market_size * 0.25)
        + (bottleneck_severity * 0.25)
        + (evidence_quality * 0.20)
        + (timeliness * 0.15)
        + (moat_width * 0.15),
        1,
    )

    risk_adjusted_score = round(
        opportunity_score * (1 - (risk_level - 1) / 18), 1
    )

    return {
        "name": lane.get("name", ""),
        "description": lane.get("description", ""),
        "system": lane.get("system", ""),
        "scores": {
            "market_size": market_size,
            "bottleneck_severity": bottleneck_severity,
            "evidence_quality": evidence_quality,
            "timeliness": timeliness,
            "moat_width": moat_width,
            "risk_level": risk_level,
        },
        "opportunity_score": opportunity_score,
        "risk_adjusted_score": risk_adjusted_score,
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python compare_lanes.py <input_file.json> [--out-dir <dir>]")
        sys.exit(1)

    input_file = sys.argv[1]
    out_dir = "lane_compare_output"
    if "--out-dir" in sys.argv:
        idx = sys.argv.index("--out-dir")
        if idx + 1 < len(sys.argv):
            out_dir = sys.argv[idx + 1]

    data = load_input(input_file)
    lanes = data.get("lanes", [])

    scored = [score_lane(lane) for lane in lanes]
    ranked = sorted(scored, key=lambda x: x["risk_adjusted_score"], reverse=True)

    os.makedirs(out_dir, exist_ok=True)

    # lane_ranking.json
    ranking = {
        "rankings": [
            {
                "rank": i + 1,
                "name": l["name"],
                "system": l["system"],
                "opportunity_score": l["opportunity_score"],
                "risk_adjusted_score": l["risk_adjusted_score"],
                "detail_scores": l["scores"],
            }
            for i, l in enumerate(ranked)
        ],
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(os.path.join(out_dir, "lane_ranking.json"), "w", encoding="utf-8") as f:
        json.dump(ranking, f, ensure_ascii=False, indent=2)

    # lane_details.json
    details = {
        "lanes": ranked,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(os.path.join(out_dir, "lane_details.json"), "w", encoding="utf-8") as f:
        json.dump(details, f, ensure_ascii=False, indent=2)

    # ranked_lane_table.md
    lines = ["# Lane 排名表\n"]
    lines.append(f"生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")
    lines.append("| 排名 | Lane | 系统 | 机会评分 | 风险调整分 | 市场规模 | 瓶颈严重性 | 证据质量 | 护城河 | 风险 |")
    lines.append("|------|------|------|----------|------------|----------|------------|----------|--------|------|")
    for l in ranked:
        s = l["scores"]
        lines.append(
            f"| {ranked.index(l)+1} | {l['name']} | {l['system']} "
            f"| {l['opportunity_score']} | {l['risk_adjusted_score']} "
            f"| {s['market_size']} | {s['bottleneck_severity']} "
            f"| {s['evidence_quality']} | {s['moat_width']} | {s['risk_level']} |"
        )
    lines.append("")
    lines.append("### 评分说明\n")
    lines.append("- 机会评分 = 市场规模×0.25 + 瓶颈严重性×0.25 + 证据质量×0.20 + 时效性×0.15 + 护城河×0.15")
    lines.append("- 风险调整分 = 机会评分 × (1 - (风险等级-1)/18)")
    lines.append("- 所有维度均为1-10分制\n")

    with open(os.path.join(out_dir, "ranked_lane_table.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # lane_compare_memo.md
    best = ranked[0] if ranked else None
    lines2 = ["# Lane 比较备忘录\n"]
    lines2.append(f"生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")
    if best:
        lines2.append(f"## 优先级建议\n")
        lines2.append(f"推荐优先研究: **{best['name']}** ({best['system']})\n")
        lines2.append(f"风险调整分: {best['risk_adjusted_score']}/10\n")
        lines2.append(f"理由: 该Lane在市场规模({best['scores']['market_size']}/10)和瓶颈严重性({best['scores']['bottleneck_severity']}/10)上综合表现最佳\n")

    lines2.append("\n## 排名汇总\n")
    for i, l in enumerate(ranked, 1):
        lines2.append(f"{i}. **{l['name']}** — 机会{round(l['opportunity_score'],1)} / 风险调整{round(l['risk_adjusted_score'],1)}")

    lines2.append("\n## 后续步骤\n")
    lines2.append("1. 对Top 1-2 lane运行 build_research_pack.py 生成完整研究包")
    lines2.append("2. 对评分接近的lane进行深度定性分析")
    lines2.append("3. 结合当前市场和催化剂事件更新评分\n")

    with open(os.path.join(out_dir, "lane_compare_memo.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines2))

    print(f"比较结果已写入: {out_dir}")
    print(f"  Top: {best['name']} (风险调整分: {best['risk_adjusted_score']})" if best else "  无lane数据")


if __name__ == "__main__":
    main()
