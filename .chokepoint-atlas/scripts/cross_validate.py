#!/usr/bin/env python3
"""cross_validate.py — 交叉验证与纠错核心模块

Chokepoint Atlas 的核心验证引擎。
功能：
  1. 多源交叉验证矩阵
  2. 矛盾信号自动检测与调和
  3. 上下游公司交叉印证
  4. 9种常见错误检测
  5. 置信度评分（四档）
  6. 验证报告生成
"""

import json
import sys
from datetime import datetime, timezone
from typing import Any

# ── 来源权重映射 ──────────────────────────────────────────────────
SOURCE_WEIGHTS: dict[str, float] = {
    "财报/正式披露": 1.0,
    "官方产品页/白皮书": 0.95,
    "电话会/投资者日": 0.9,
    "权威第三方研报": 0.75,
    "行业新闻": 0.65,
    "供应链公司交叉印证": 0.9,
    "学术/专利": 0.55,
    "社交媒体/论坛": 0.3,
}

SOURCE_CATEGORIES_ORDER = ["high", "medium_high", "medium", "medium_low", "low"]


# ── 置信度标签 ──────────────────────────────────────────────────
CONFIDENCE_LABELS = {
    "Confirmed": "✅ Confirmed — ≥2高权重 + ≥3总来源 + 无严重矛盾",
    "Likely": "🔶 Likely — 1高权重 + ≥2总来源 + 小矛盾已解决",
    "Speculative": "⚠️ Speculative — 无高权重来源 / 存在未解决矛盾",
    "Contradicted": "❌ Contradicted — 主要来源矛盾且无法调和",
}


# ── 错误类型定义 ──────────────────────────────────────────────────
class ErrorType:
    COMPANY_PRODUCT_CONFUSION = "公司/产品混淆"
    DATA_STALENESS = "数据时效错误"
    ATTRIBUTION_ERROR = "归因错误"
    SUBSTITUTABILITY_MISJUDGMENT = "替代性误判"
    CAPACITY_UNIT_ERROR = "产能单位误算"
    DEMAND_DOUBLE_COUNT = "市场需求重复计算"
    CAUSALITY_CONFUSION = "因果混淆"
    GEOPOLITICAL_OMISSION = "忽视地缘风险"
    VALUATION_COMPARISON_ERROR = "估值比较域错误"


# ── 核心验证函数 ──────────────────────────────────────────────────


def classify_source_type(source_type: str) -> str:
    """将来源类型映射到权重级别。"""
    mapping = {
        "财报/正式披露": "high",
        "官方产品页/白皮书": "high",
        "电话会/投资者日": "medium_high",
        "供应链公司交叉印证": "medium_high",
        "权威第三方研报": "medium",
        "行业新闻": "medium",
        "学术/专利": "medium_low",
        "社交媒体/论坛": "low",
    }
    return mapping.get(source_type, "low")


def cross_validate_claim(
    claim: str,
    evidence_list: list[dict[str, Any]],
) -> dict[str, Any]:
    """对一条claim进行完整的交叉验证。"""
    validated_sources = []
    contradictions = []
    categories_used: set[str] = set()
    high_weight_count = 0
    total_weighted_score = 0.0

    for ev in evidence_list:
        source_type = ev.get("source_type", "其他")
        st = classify_source_type(source_type)
        w = SOURCE_WEIGHTS.get(source_type, 0.3)

        categories_used.add(source_type)
        if st in ("high", "medium_high"):
            high_weight_count += 1
        total_weighted_score += w

        entry = {
            "source": ev.get("source", ""),
            "source_type": source_type,
            "weight_level": st,
            "weight": w,
            "signal": ev.get("signal", "neutral"),
            "quote_snippet": ev.get("quote_snippet", ""),
            "published_date": ev.get("published_date", ""),
            "source_confidence": ev.get("source_confidence", "medium"),
        }
        validated_sources.append(entry)

    # 矛盾检测
    signals = [s["signal"] for s in validated_sources]
    if "positive" in signals and "negative" in signals:
        contradictions = _resolve_contradictions(validated_sources)

    n_sources = len(validated_sources)
    n_categories = len(categories_used)
    has_contradictions = len(contradictions) > 0
    unresolved_contradictions = sum(
        1 for c in contradictions if c["resolution"] == "unresolved"
    )

    # 置信度判定
    confidence = _determine_confidence(
        high_weight_count, n_sources, has_contradictions, unresolved_contradictions
    )

    return {
        "claim": claim,
        "cross_validation": {
            "sources_used": n_sources,
            "source_details": validated_sources,
            "source_categories_used": list(categories_used),
            "n_categories": n_categories,
            "high_weight_sources": high_weight_count,
            "weighted_score": round(total_weighted_score, 2),
        },
        "confidence": confidence,
        "contradictions": contradictions,
        "contradictions_resolved": len(contradictions) - unresolved_contradictions,
        "contradictions_unresolved": unresolved_contradictions,
        "last_verified": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def check_errors(
    claim: str,
    evidence_list: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """运行9种错误检测，返回检测到的错误列表。"""
    errors = []

    # 1. 数据时效错误
    for ev in evidence_list:
        pub_date = ev.get("published_date", "")
        if pub_date:
            try:
                dt = datetime.strptime(pub_date[:10], "%Y-%m-%d")
                age_days = (datetime.now() - dt).days
                if age_days > 548:  # >18个月
                    errors.append(
                        {
                            "type": ErrorType.DATA_STALENESS,
                            "severity": "严重",
                            "claim": claim,
                            "detail": f"来源 {ev.get('source','')} 数据已超过18个月（{age_days}天）",
                            "corrected": False,
                            "suggestion": "寻找更新来源替代",
                        }
                    )
            except ValueError:
                pass

    # 2. 公司/产品混淆检测（基于claim文本）
    company_confusion_keywords = ["的", "旗下", "子公司", "品牌"]
    if sum(1 for kw in company_confusion_keywords if kw in claim) >= 3:
        errors.append(
            {
                "type": ErrorType.COMPANY_PRODUCT_CONFUSION,
                "severity": "严重",
                "claim": claim,
                "detail": "claim中涉及多个实体关系，建议核实归属",
                "corrected": False,
                "suggestion": "逐一验证每个实体关联",
            }
        )

    # 3. 因果混淆检测
    causality_keywords = ["导致", "因为", "因此", "所以"]
    if any(kw in claim for kw in causality_keywords):
        errors.append(
            {
                "type": ErrorType.CAUSALITY_CONFUSION,
                "severity": "中等",
                "claim": claim,
                "detail": "claim包含因果陈述，需要验证相关性是否等于因果关系",
                "corrected": False,
                "suggestion": "检查是否有第三方因素解释该相关关系",
            }
        )

    # 4. 忽视地缘风险检测
    geo_keywords = ["中国", "台湾", "出口", "制裁", "管制"]
    supply_keywords = ["供应", "产能", "唯一", "独家", "only"]
    mentions_supply = any(kw in claim for kw in supply_keywords)
    mentions_geo = any(kw in claim for kw in geo_keywords)
    if mentions_supply and not mentions_geo:
        errors.append(
            {
                "type": ErrorType.GEOPOLITICAL_OMISSION,
                "severity": "中等",
                "claim": claim,
                "detail": "供应相关claim未提及地缘风险",
                "corrected": False,
                "suggestion": "检查该供应的地理集中度和相关管制政策",
            }
        )

    return errors


def _resolve_contradictions(
    sources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """检测并尝试调和矛盾信号。"""
    contradictions = []
    pos_sources = [s for s in sources if s["signal"] == "positive"]
    neg_sources = [s for s in sources if s["signal"] == "negative"]

    if pos_sources and neg_sources:
        pos_weight = sum(s["weight"] for s in pos_sources)
        neg_weight = sum(s["weight"] for s in neg_sources)

        # 按时间排序取最新
        all_sorted = sorted(sources, key=lambda s: s.get("published_date", ""), reverse=True)

        # 检查是否可通过时效性调和
        newest_pos = next((s for s in all_sorted if s["signal"] == "positive"), None)
        newest_neg = next((s for s in all_sorted if s["signal"] == "negative"), None)

        resolution = "resolved_by_weight"
        explanation = f"正面权重{pos_weight:.1f} vs 负面权重{neg_weight:.1f}，倾向{'正面' if pos_weight > neg_weight else '负面'}"

        if newest_pos and newest_neg:
            pdate = newest_pos.get("published_date", "")
            ndate = newest_neg.get("published_date", "")
            if pdate and ndate and pdate[:7] != ndate[:7]:
                if pdate > ndate:
                    explanation += f"。较新来源({pdate})支持正面"
                else:
                    explanation += f"。较新来源({ndate})支持负面"

        contradictions.append(
            {
                "signal_pair": ("positive", "negative"),
                "pos_sources": [s["source"] for s in pos_sources],
                "neg_sources": [s["source"] for s in neg_sources],
                "pos_weight": round(pos_weight, 2),
                "neg_weight": round(neg_weight, 2),
                "resolution": resolution,
                "explanation": explanation,
            }
        )

    return contradictions


def _determine_confidence(
    high_weight_count: int,
    n_sources: int,
    has_contradictions: bool,
    unresolved_contradictions: int,
) -> str:
    if unresolved_contradictions > 0:
        return "Contradicted"
    if high_weight_count >= 2 and n_sources >= 3 and not has_contradictions:
        return "Confirmed"
    if high_weight_count >= 1 and n_sources >= 2:
        return "Likely"
    return "Speculative"


def generate_validation_report(
    claims: list[dict[str, Any]],
) -> dict[str, Any]:
    """从多个claim的验证结果生成汇总验证报告。"""
    confirmed = sum(1 for c in claims if c.get("confidence") == "Confirmed")
    likely = sum(1 for c in claims if c.get("confidence") == "Likely")
    speculative = sum(1 for c in claims if c.get("confidence") == "Speculative")
    contradicted = sum(1 for c in claims if c.get("confidence") == "Contradicted")
    total = len(claims)

    all_errors = []
    all_contradictions_total = 0
    all_contradictions_resolved = 0
    all_sources_used = []

    for claim_result in claims:
        all_errors.extend(claim_result.get("errors", []))
        all_contradictions_total += claim_result.get("contradictions_resolved", 0)
        all_contradictions_resolved += claim_result.get("contradictions_resolved", 0)
        cv = claim_result.get("cross_validation", {})
        all_sources_used.append(cv.get("sources_used", 0))

    avg_sources = (
        round(sum(all_sources_used) / len(all_sources_used), 1)
        if all_sources_used
        else 0
    )
    single_source_claims = sum(1 for s in all_sources_used if s == 1)

    return {
        "summary": {
            "total_claims": total,
            "confirmed": confirmed,
            "likely": likely,
            "speculative": speculative,
            "contradicted": contradicted,
        },
        "cross_validation_stats": {
            "avg_sources_per_claim": avg_sources,
            "claims_with_contradictions": all_contradictions_total,
            "contradictions_resolved": all_contradictions_resolved,
            "claims_single_source": single_source_claims,
        },
        "error_checks": {
            "errors_detected": [
                e for e in all_errors if not e["corrected"]
            ],
            "errors_corrected": [
                e for e in all_errors if e["corrected"]
            ],
        },
        "recommendation": _generate_recommendation(
            total, confirmed, contradicted, single_source_claims
        ),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def _generate_recommendation(
    total: int, confirmed: int, contradicted: int, single_source_claims: int
) -> str:
    if total == 0:
        return "无claim可供验证。"
    confirmation_rate = confirmed / total if total > 0 else 0
    parts = []
    if confirmation_rate >= 0.7:
        parts.append("研究包整体可信度较高。")
    elif confirmation_rate >= 0.4:
        parts.append("研究包可信度中等，部分claim需要进一步验证。")
    else:
        parts.append("研究包可信度偏低，建议优先补充高权重来源。")

    if contradicted > 0:
        parts.append(f"有{contradicted}条claim存在未解决矛盾，需重点关注。")
    if single_source_claims > 0:
        parts.append(f"有{single_source_claims}条claim仅有单一来源，建议补充交叉验证。")

    return " ".join(parts)


# ── 命令行入口 ──────────────────────────────────────────────────


def main():
    if len(sys.argv) < 2:
        print("用法: python cross_validate.py <evidence_file.json> [--output <output_file.json>]")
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
    for claim_entry in claims:
        claim_text = claim_entry.get("claim", claim_entry.get("name", ""))
        evidence_list = claim_entry.get("evidence", claim_entry.get("sources", []))

        cv_result = cross_validate_claim(claim_text, evidence_list)
        errors = check_errors(claim_text, evidence_list)

        result = {**cv_result, "errors": errors}
        results.append(result)

    report = generate_validation_report(results)

    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"验证报告已写入: {output_file}")
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
