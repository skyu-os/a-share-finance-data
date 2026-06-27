#!/usr/bin/env python3
"""build_research_pack.py — 单条 Thesis 研究包生成器

Chokepoint Atlas 核心工作流A：
  输入 → 系统定义 → 栈拆解 → 瓶颈定位 → 证据收集 → 交叉验证 → 纠错 → 输出

用法:
  python build_research_pack.py <input_file.json> [--out-dir <dir>]
"""

import json
import os
import sys
from datetime import datetime, timezone

from cross_validate import cross_validate_claim, check_errors, generate_validation_report


def load_input(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_supply_chain_stack(system_name: str, stack_data: list[dict]) -> list[dict]:
    """构建标准化供应链栈。"""
    validated = []
    for layer in stack_data:
        validated.append({
            "layer": layer.get("layer"),
            "label": layer.get("label"),
            "description": layer.get("description", ""),
            "companies": layer.get("companies", []),
            "bottleneck_score": layer.get("bottleneck_score", 0),
            "substitutability": layer.get("substitutability", "high"),
            "capacity_elasticity": layer.get("capacity_elasticity", ""),
            "key_constraint": layer.get("key_constraint", ""),
        })
    return validated


def build_evidence_memo(claims: list[dict]) -> str:
    """生成证据备忘录Markdown。"""
    lines = []
    lines.append("# Evidence Memo\n")
    lines.append(f"生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")

    for i, claim in enumerate(claims, 1):
        lines.append(f"\n## {i}. {claim.get('claim', '')}\n")
        lines.append(f"**置信度**: {claim.get('confidence', 'N/A')}\n")
        lines.append(f"**来源数量**: {claim.get('cross_validation', {}).get('sources_used', 0)}\n\n")

        for ev in claim.get("evidence", []):
            lines.append(f"> **来源**: {ev.get('source', 'N/A')}\n")
            lines.append(f"> **类型**: {ev.get('source_type', 'N/A')} | **权重**: {ev.get('source_confidence', 'N/A')}\n")
            if ev.get("quote_snippet"):
                lines.append(f"> **原文**: {ev['quote_snippet']}\n")
            if ev.get("link_reason"):
                lines.append(f"> **关联**: {ev['link_reason']}\n")
            lines.append(">\n")

    return "\n".join(lines)


def build_quick_scan(
    system: str, stack: list[dict], claims: list[dict], report: dict
) -> str:
    """生成快速速览Markdown。"""
    summary = report.get("summary", {})
    bottlenecks = [l for l in stack if l.get("bottleneck_score", 0) > 7]

    lines = []
    lines.append(f"# Quick Scan: {system}\n")
    lines.append(f"生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")

    lines.append("## 系统定义\n")
    lines.append(f"目标系统: **{system}**\n")

    lines.append("\n## 供应链栈速览\n")
    for layer in stack:
        score = layer.get("bottleneck_score", 0)
        icon = "🔴" if score >= 8 else "🟡" if score >= 5 else "🟢"
        lines.append(f"- {icon} **L{layer['layer']} {layer['label']}** (瓶颈评分: {score}/10)")

    lines.append("\n## 关键瓶颈\n")
    if bottlenecks:
        for b in bottlenecks:
            lines.append(f"- **{b['label']}**: {b.get('key_constraint', 'N/A')}")
    else:
        lines.append("- 未识别出显著瓶颈\n")

    lines.append("\n## 证据质量\n")
    lines.append(f"- 总Claim数: **{summary.get('total_claims', 0)}**")
    lines.append(f"- ✅ Confirmed: **{summary.get('confirmed', 0)}**")
    lines.append(f"- 🔶 Likely: **{summary.get('likely', 0)}**")
    lines.append(f"- ⚠️ Speculative: **{summary.get('speculative', 0)}**")
    lines.append(f"- ❌ Contradicted: **{summary.get('contradicted', 0)}**")
    lines.append(f"- 平均每Claim来源数: **{report.get('cross_validation_stats', {}).get('avg_sources_per_claim', 0)}**")

    lines.append(f"\n## 总体建议\n{report.get('recommendation', '')}\n")

    return "\n".join(lines)


def build_catalyst_watch(claims: list[dict], stack: list[dict]) -> str:
    """生成催化剂事件跟踪列表。"""
    lines = []
    lines.append("# Catalyst Watch\n")
    lines.append(f"生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")

    # 从瓶颈层提取催化剂
    for layer in sorted(stack, key=lambda x: x.get("bottleneck_score", 0), reverse=True):
        if layer.get("bottleneck_score", 0) < 5:
            continue
        lines.append(f"### L{layer['layer']} {layer['label']} (评分: {layer['bottleneck_score']}/10)\n")
        lines.append(f"- 约束条件: {layer.get('key_constraint', 'N/A')}")
        lines.append(f"- 替代难度: {layer.get('substitutability', 'N/A')}")
        lines.append(f"- 扩产周期: {layer.get('capacity_elasticity', 'N/A')}")

        # 相关公司
        companies = layer.get("companies", [])
        if companies:
            lines.append("- 相关公司:")
            for c in companies:
                ticker = c.get("ticker", c.get("name", ""))
                role = c.get("role", "")
                lines.append(f"  - {ticker} ({role})")
        lines.append("")

    lines.append("### 需要跟踪的事件\n")
    lines.append("- 下次财报/法说会日期")
    lines.append("- 产能扩张/新工厂建设公告")
    lines.append("- 出口管制/制裁政策更新")
    lines.append("- 新技术路线发布")
    lines.append("- 关键客户份额变化\n")

    return "\n".join(lines)


def build_graph_mermaid(stack: list[dict]) -> str:
    """生成供应链图谱Mermaid定义。"""
    lines = []
    lines.append("graph TD")
    lines.append("    %% Chokepoint Atlas 供应链图谱")
    lines.append(f"    %% 生成时间: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")

    prev_layer = None
    for layer in stack:
        lid = f"L{layer['layer']}"
        label = layer.get("label", "")
        score = layer.get("bottleneck_score", 0)
        icon = "🔴" if score >= 8 else "🟡" if score >= 5 else "🟢"
        companies = layer.get("companies", [])
        tickers = [c.get("ticker", c.get("name", "")) for c in companies[:4]]
        ticker_str = "<br/>".join(tickers) if tickers else ""
        node_id = f"{lid}_{label.replace(' ', '_')}"

        lines.append(f'    {node_id}["{icon} {label}<br/>{ticker_str}"]')

        if prev_layer:
            lines.append(f"    {prev_layer} -->|supplies| {node_id}")
        prev_layer = node_id

    return "\n".join(lines)


def build_graph_json(stack: list[dict]) -> dict:
    """生成供应链图谱JSON结构。"""
    nodes = []
    edges = []

    for i, layer in enumerate(stack):
        node_id = f"L{layer['layer']}_{layer['label'].replace(' ', '_')}"
        score = layer.get("bottleneck_score", 0)
        nodes.append({
            "id": node_id,
            "layer": layer["layer"],
            "label": layer["label"],
            "description": layer.get("description", ""),
            "bottleneck_score": score,
            "bottleneck_level": "critical" if score >= 8 else "elevated" if score >= 5 else "normal",
            "companies": layer.get("companies", []),
        })
        if i > 0:
            edges.append({
                "source": f"L{stack[i-1]['layer']}_{stack[i-1]['label'].replace(' ', '_')}",
                "target": node_id,
                "relation": "supplies",
            })

    return {"nodes": nodes, "edges": edges}


def build_scorecard(stack: list[dict], claims: list[dict], report: dict) -> dict:
    """生成综合评分卡。"""
    return {
        "system_assessment": {
            "bottleneck_layers": [
                {
                    "layer": l["layer"],
                    "label": l["label"],
                    "bottleneck_score": l.get("bottleneck_score", 0),
                    "substitutability": l.get("substitutability", "high"),
                    "capacity_elasticity": l.get("capacity_elasticity", ""),
                }
                for l in stack
                if l.get("bottleneck_score", 0) >= 5
            ],
            "top_bottleneck": max(stack, key=lambda x: x.get("bottleneck_score", 0))
            if stack
            else None,
        },
        "evidence_quality": report.get("summary", {}),
        "research_quality_score": _calculate_quality_score(report),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def _calculate_quality_score(report: dict) -> float:
    """计算总体研究质量分数（0-100）。"""
    s = report.get("summary", {})
    total = s.get("total_claims", 0)
    if total == 0:
        return 0.0

    confirmed = s.get("confirmed", 0)
    contradicted = s.get("contradicted", 0)
    cs = report.get("cross_validation_stats", {})
    avg_sources = cs.get("avg_sources_per_claim", 0)
    single_source = cs.get("claims_single_source", 0)

    score = 0.0
    score += (confirmed / total) * 40  # 最高40分：确认率
    score += min(avg_sources / 5, 1.0) * 20  # 最高20分：平均来源数
    score += (1 - single_source / max(total, 1)) * 20  # 最高20分：避免单来源
    score += (1 - contradicted / max(total, 1)) * 20  # 最高20分：无矛盾claim

    return round(score, 1)


def write_outputs(
    out_dir: str,
    pack_data: dict,
    stack: list[dict],
    claims: list[dict],
    report: dict,
):
    """写入全部输出文件。"""
    os.makedirs(out_dir, exist_ok=True)

    # research_pack.json
    with open(os.path.join(out_dir, "research_pack.json"), "w", encoding="utf-8") as f:
        json.dump(pack_data, f, ensure_ascii=False, indent=2)

    # quick_scan.md
    qs = build_quick_scan(pack_data.get("system", ""), stack, claims, report)
    with open(os.path.join(out_dir, "quick_scan.md"), "w", encoding="utf-8") as f:
        f.write(qs)

    # evidence_memo.md
    em = build_evidence_memo(claims)
    with open(os.path.join(out_dir, "evidence_memo.md"), "w", encoding="utf-8") as f:
        f.write(em)

    # evidence_trace.json
    trace_data = []
    for claim in claims:
        trace_data.append({
            "claim": claim.get("claim", ""),
            "confidence": claim.get("confidence", ""),
            "evidence": claim.get("evidence", []),
            "cross_validation": claim.get("cross_validation", {}),
            "errors": claim.get("errors", []),
        })
    with open(os.path.join(out_dir, "evidence_trace.json"), "w", encoding="utf-8") as f:
        json.dump(trace_data, f, ensure_ascii=False, indent=2)

    # evidence_trace.md
    lines = ["# Evidence Trace\n"]
    for c in trace_data:
        lines.append(f"\n## {c['claim']}\n")
        lines.append(f"置信度: {c['confidence']}\n")
        for ev in c.get("evidence", []):
            lines.append(f"- [{ev.get('source_type','N/A')}] {ev.get('source','')} → {ev.get('signal','')}")
    with open(os.path.join(out_dir, "evidence_trace.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # graph.json
    gj = build_graph_json(stack)
    with open(os.path.join(out_dir, "graph.json"), "w", encoding="utf-8") as f:
        json.dump(gj, f, ensure_ascii=False, indent=2)

    # graph.mmd
    mmd = build_graph_mermaid(stack)
    with open(os.path.join(out_dir, "graph.mmd"), "w", encoding="utf-8") as f:
        f.write(mmd)

    # graph_mermaid.md
    with open(os.path.join(out_dir, "graph_mermaid.md"), "w", encoding="utf-8") as f:
        f.write(f"# 供应链图谱\n\n```mermaid\n{mmd}\n```\n")

    # graph_card.md
    with open(os.path.join(out_dir, "graph_card.md"), "w", encoding="utf-8") as f:
        f.write(f"# 供应链图谱卡片: {pack_data.get('system', '')}\n\n![供应链图谱](graph.mmd)\n\n[查看完整图谱](graph.json)\n")

    # scorecard.json
    sc = build_scorecard(stack, claims, report)
    with open(os.path.join(out_dir, "scorecard.json"), "w", encoding="utf-8") as f:
        json.dump(sc, f, ensure_ascii=False, indent=2)

    # validation_report.json
    with open(os.path.join(out_dir, "validation_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # catalyst_watch.md
    cw = build_catalyst_watch(claims, stack)
    with open(os.path.join(out_dir, "catalyst_watch.md"), "w", encoding="utf-8") as f:
        f.write(cw)

    print(f"研究包已写入: {out_dir}")
    print(f"  共 {len(claims)} 条claim, 报告质量评分: {sc['research_quality_score']}/100")


def main():
    if len(sys.argv) < 2:
        print("用法: python build_research_pack.py <input_file.json> [--out-dir <dir>]")
        sys.exit(1)

    input_file = sys.argv[1]
    out_dir = "research_output"
    if "--out-dir" in sys.argv:
        idx = sys.argv.index("--out-dir")
        if idx + 1 < len(sys.argv):
            out_dir = sys.argv[idx + 1]

    data = load_input(input_file)
    system_name = data.get("system", "Unknown")
    stack_data = data.get("supply_chain_stack", data.get("stack", []))
    claims_data = data.get("claims", [])

    # 构建供应链栈
    stack = build_supply_chain_stack(system_name, stack_data)

    # 交叉验证每条claim
    validated_claims = []
    for claim_entry in claims_data:
        claim_text = claim_entry.get("claim", "")
        evidence_list = claim_entry.get("evidence", claim_entry.get("sources", []))

        cv_result = cross_validate_claim(claim_text, evidence_list)
        errors = check_errors(claim_text, evidence_list)

        validated_claims.append({
            "claim": claim_text,
            "evidence": evidence_list,
            **cv_result,
            "errors": errors,
        })

    # 生成验证报告
    report = generate_validation_report(validated_claims)

    # 构造完整研究包数据
    pack_data = {
        "system": system_name,
        "schema_version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "supply_chain_stack": stack,
        "claims": validated_claims,
        "validation_report": report,
    }

    write_outputs(out_dir, pack_data, stack, validated_claims, report)


if __name__ == "__main__":
    main()
