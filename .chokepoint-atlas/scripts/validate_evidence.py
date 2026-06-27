#!/usr/bin/env python3
"""validate_evidence.py — 证据质检与置信度评分

对单条evidence进行质量检查，包含：
  1. 来源可信度打分
  2. 时效性检查
  3. 引用完整性检查
  4. 证据链连续性检查
  5. 整体置信度聚合

用法:
  python validate_evidence.py <evidence_file.json> [--output <output_file.json>]
"""

import json
import sys
from datetime import datetime, timezone
from typing import Any

# ── 评分参数 ──────────────────────────────────────────────────────
WEIGHTS = {
    "source_reliability": 0.30,
    "timeliness": 0.20,
    "quote_completeness": 0.20,
    "source_diversity": 0.15,
    "chain_continuity": 0.15,
}

SOURCE_RELIABILITY_MAP: dict[str, float] = {
    "财报/正式披露": 95,
    "官方产品页/白皮书": 90,
    "电话会/投资者日": 85,
    "供应链公司交叉印证": 85,
    "权威第三方研报": 70,
    "行业新闻": 60,
    "学术/专利": 50,
    "社交媒体/论坛": 20,
}


def score_source_reliability(source_type: str) -> float:
    """来源可信度评分（0-100）。"""
    return SOURCE_RELIABILITY_MAP.get(source_type, 30)


def score_timeliness(published_date: str) -> float:
    """时效性评分（0-100）。

    规则：
      - 3个月以内: 100
      - 3-6个月: 85
      - 6-12个月: 65
      - 12-18个月: 40
      - >18个月: 15
    """
    if not published_date:
        return 50  # 无日期记为中等

    try:
        dt = datetime.strptime(published_date[:10], "%Y-%m-%d")
        age_days = (datetime.now() - dt).days

        if age_days <= 90:
            return 100
        elif age_days <= 180:
            return 85
        elif age_days <= 365:
            return 65
        elif age_days <= 548:
            return 40
        else:
            return 15
    except ValueError:
        return 50


def score_quote_completeness(evidence: dict) -> float:
    """引用完整性评分（0-100）。

    规则：
      - 有quote_snippet: +40
      - quote_snippet > 20字符: +20
      - 有source_url: +20
      - 有link_reason: +20
    """
    score = 0.0

    if evidence.get("quote_snippet"):
        score += 40
        if len(evidence["quote_snippet"]) > 20:
            score += 20

    if evidence.get("source_url"):
        score += 20

    if evidence.get("link_reason"):
        score += 20

    return score


def score_source_diversity(evidence_group: list[dict]) -> float:
    """来源多样性评分（0-100）。

    规则：
      - 每个额外来源类型 +25分
      - 满分100（4+类型）
    """
    types = set()
    for ev in evidence_group:
        st = ev.get("source_type", "其他")
        types.add(st)

    n = len(types)
    if n >= 4:
        return 100
    elif n == 3:
        return 80
    elif n == 2:
        return 50
    elif n == 1:
        return 20
    return 0


def score_chain_continuity(evidence_group: list[dict]) -> float:
    """证据链连续性评分（0-100）。

    检查是否有上下游公司交叉印证。
    """
    has_cross_chain = any(
        ev.get("source_type") == "供应链公司交叉印证"
        for ev in evidence_group
    )
    n = len(evidence_group)

    score = 0.0
    if has_cross_chain:
        score += 40

    if n >= 3:
        score += 30
    elif n >= 2:
        score += 15

    if n >= 3 and has_cross_chain:
        score += 30  # 多个来源且有交叉印证
    elif n >= 2:
        score += 10

    return min(score, 100.0)


def validate_single_evidence(
    evidence: dict, group: list[dict]
) -> dict[str, Any]:
    """对单条evidence进行完整质检。"""
    source_reliability = score_source_reliability(evidence.get("source_type", ""))
    timeliness = score_timeliness(evidence.get("published_date", ""))
    quote_completeness = score_quote_completeness(evidence)

    total_score = (
        source_reliability * WEIGHTS["source_reliability"]
        + timeliness * WEIGHTS["timeliness"]
        + quote_completeness * WEIGHTS["quote_completeness"]
    )

    return {
        "source": evidence.get("source", ""),
        "source_type": evidence.get("source_type", ""),
        "scores": {
            "source_reliability": round(source_reliability, 1),
            "timeliness": round(timeliness, 1),
            "quote_completeness": round(quote_completeness, 1),
        },
        "total_score": round(total_score, 1),
        "flags": _generate_flags(source_reliability, timeliness, quote_completeness),
    }


def validate_claim_evidence(claim_text: str, evidence_list: list[dict]) -> dict[str, Any]:
    """验证一组evidence（对应一条claim）的整体质量。"""
    individual = [validate_single_evidence(ev, evidence_list) for ev in evidence_list]

    source_diversity = score_source_diversity(evidence_list)
    chain_continuity = score_chain_continuity(evidence_list)

    # 聚合分数
    avg_source_reliability = (
        sum(s["scores"]["source_reliability"] for s in individual) / len(individual)
        if individual
        else 0
    )
    avg_timeliness = (
        sum(s["scores"]["timeliness"] for s in individual) / len(individual)
        if individual
        else 0
    )
    avg_quote_completeness = (
        sum(s["scores"]["quote_completeness"] for s in individual) / len(individual)
        if individual
        else 0
    )

    composite = (
        avg_source_reliability * WEIGHTS["source_reliability"]
        + avg_timeliness * WEIGHTS["timeliness"]
        + avg_quote_completeness * WEIGHTS["quote_completeness"]
        + source_diversity * WEIGHTS["source_diversity"]
        + chain_continuity * WEIGHTS["chain_continuity"]
    )

    return {
        "claim": claim_text,
        "evidence_count": len(evidence_list),
        "individual_scores": individual,
        "aggregate_scores": {
            "avg_source_reliability": round(avg_source_reliability, 1),
            "avg_timeliness": round(avg_timeliness, 1),
            "avg_quote_completeness": round(avg_quote_completeness, 1),
            "source_diversity": round(source_diversity, 1),
            "chain_continuity": round(chain_continuity, 1),
        },
        "composite_score": round(composite, 1),
        "quality_rating": _rating(composite),
    }


def _generate_flags(
    source_reliability: float,
    timeliness: float,
    quote_completeness: float,
) -> list[str]:
    flags = []
    if source_reliability < 40:
        flags.append("来源可信度偏低")
    if timeliness < 40:
        flags.append("数据时效性不足")
    if quote_completeness < 50:
        flags.append("引用完整性缺失")
    return flags


def _rating(score: float) -> str:
    if score >= 85:
        return "优秀"
    elif score >= 70:
        return "良好"
    elif score >= 50:
        return "一般"
    else:
        return "需改进"


def main():
    if len(sys.argv) < 2:
        print("用法: python validate_evidence.py <evidence_file.json> [--output <output_file.json>]")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = None
    if "--output" in sys.argv:
        idx = sys.argv.index("--output")
        if idx + 1 < len(sys.argv):
            output_file = sys.argv[idx + 1]

    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    claims = data if isinstance(data, list) else data.get("claims", [])
    results = []

    for c in claims:
        claim_text = c.get("claim", "")
        evidence_list = c.get("evidence", c.get("sources", []))
        result = validate_claim_evidence(claim_text, evidence_list)
        results.append(result)

    output = {
        "validation_results": results,
        "summary": {
            "total_claims": len(results),
            "avg_composite_score": round(
                sum(r["composite_score"] for r in results) / len(results), 1
            )
            if results
            else 0,
            "quality_distribution": {
                rating: sum(1 for r in results if r["quality_rating"] == rating)
                for rating in ["优秀", "良好", "一般", "需改进"]
            },
        },
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        print(f"证据质检报告已写入: {output_file}")
    else:
        print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
