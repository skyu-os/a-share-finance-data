# -*- coding: utf-8 -*-
"""
行业层面的盈余质量研究分析
读取筛选结果，做行业维度的聚合分析和可视化
"""

import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

RESULTS_PATH = 'E:/A股上市公司财务数据合集/screening_results.csv'
OUTPUT_PATH = 'E:/A股上市公司财务数据合集/industry_analysis.csv'
SUMMARY_PATH = 'E:/A股上市公司财务数据合集/industry_summary_report.csv'

def load_and_clean():
    """加载并清洗筛选结果"""
    print("加载筛选结果...")
    df = pd.read_csv(RESULTS_PATH, encoding='utf-8-sig')
    print(f"原始记录: {len(df)}")

    # 删除NaN行业
    df = df[df['Indnme'].notna() & (df['Indnme'] != '')].copy()
    print(f"有效行业记录: {len(df)}")

    # Winsorize M-Score (1% 和 99% 分位数)
    low, high = df['M_Score'].quantile(0.01), df['M_Score'].quantile(0.99)
    df['M_Score_w'] = df['M_Score'].clip(low, high)
    print(f"M-Score Winsorize: [{low:.2f}, {high:.2f}], 原范围 [{df['M_Score'].min():.2f}, {df['M_Score'].max():.2f}]")

    # 标准化综合评分
    df['综合风险评分_w'] = df['综合风险评分'].clip(0, 100)

    return df


def industry_analysis(df):
    """行业维度分析"""
    print("\n" + "=" * 70)
    print("行业维度盈余质量分析")
    print("=" * 70)

    # 按行业聚合
    industry = df.groupby(['Indcd', 'Indnme']).agg(
        样本数=('Stkcd', 'count'),
        M_Score均值=('M_Score_w', 'mean'),
        M_Score中位数=('M_Score_w', 'median'),
        M_Score标准差=('M_Score_w', 'std'),
        综合评分均值=('综合风险评分_w', 'mean'),
        综合评分中位数=('综合风险评分', 'median'),
        M_Score超阈值比=('M_Score', lambda x: (x > -1.78).sum() / len(x) * 100),
        极高风险数=('风险等级', lambda x: (x == '极高风险').sum()),
        高风险数=('风险等级', lambda x: (x == '高风险').sum()),
        中等风险数=('风险等级', lambda x: (x == '中等风险').sum()),
        关注数=('风险等级', lambda x: (x == '关注').sum()),
        重述率=('IfCorrect', lambda x: (x > 0).sum() / len(x) * 100),
        平均营业收入_亿=('营业收入', lambda x: x.mean() / 1e8),
        平均总资产_亿=('总资产', lambda x: x.mean() / 1e8),
    ).reset_index()

    # 计算综合风险指数 (加权)
    industry['风险指数'] = (
        industry['M_Score超阈值比'] * 0.3
        + (industry['极高风险数'] + industry['高风险数']) / industry['样本数'] * 100 * 0.3
        + industry['综合评分均值'] / 100 * 0.25
        + industry['重述率'] * 0.15
    )
    industry = industry.sort_values('风险指数', ascending=False)

    print(f"\n行业数: {len(industry)}")

    # Top 20 高风险行业
    print("\n" + "-" * 70)
    print("Top 20 高风险行业 (按风险指数排序):")
    print("-" * 70)
    cols_show = ['Indnme', '样本数', 'M_Score均值', 'M_Score超阈值比',
                 '极高风险数', '高风险数', '重述率', '风险指数']
    print(industry[cols_show].head(20).to_string(index=False))

    # Bottom 10 低风险行业
    print("\n" + "-" * 70)
    print("Top 10 最低风险行业:")
    print("-" * 70)
    print(industry[cols_show].tail(10).to_string(index=False))

    return industry


def sector_analysis(df, industry):
    """更高层次的门类分析"""
    print("\n" + "=" * 70)
    print("证监会行业门类分析 (一级分类)")
    print("=" * 70)

    # 提取门类代码 (首位字母)
    df['门类代码'] = df['Indcd'].apply(lambda x: str(x)[0] if pd.notna(x) else '')
    df['门类名称'] = df['门类代码'].map({
        'A': '农、林、牧、渔业',
        'B': '采矿业',
        'C': '制造业',
        'D': '电力、热力、燃气及水生产和供应业',
        'E': '建筑业',
        'F': '批发和零售业',
        'G': '交通运输、仓储和邮政业',
        'H': '住宿和餐饮业',
        'I': '信息传输、软件和信息技术服务业',
        'J': '金融业',
        'K': '房地产业',
        'L': '租赁和商务服务业',
        'M': '科学研究和技术服务业',
        'N': '水利、环境和公共设施管理业',
        'O': '居民服务、修理和其他服务业',
        'P': '教育',
        'Q': '卫生和社会工作',
        'R': '文化、体育和娱乐业',
        'S': '综合',
    })

    sector = df.groupby(['门类代码', '门类名称']).agg(
        样本数=('Stkcd', 'count'),
        M_Score均值=('M_Score_w', 'mean'),
        综合评分均值=('综合风险评分_w', 'mean'),
        高风险比例=('风险等级', lambda x: ((x == '极高风险') | (x == '高风险')).sum() / len(x) * 100),
        重述率=('IfCorrect', lambda x: (x > 0).sum() / len(x) * 100),
    ).reset_index()
    sector = sector.sort_values('高风险比例', ascending=False)

    print(f"\n{'门类':<8s} {'名称':<25s} {'样本':<6s} {'M-Score均值':<12s} {'评分均值':<10s} {'高风险%':<10s} {'重述率%':<10s}")
    print("-" * 90)
    for _, row in sector.iterrows():
        code = row['门类代码'] if pd.notna(row['门类代码']) else '?'
        name = row['门类名称'] if pd.notna(row['门类名称']) else '未知'
        print(f"{code:<8s} {name:<25s} {int(row['样本数']):<6d} "
              f"{row['M_Score均值']:<12.2f} {row['综合评分均值']:<10.1f} "
              f"{row['高风险比例']:<10.2f} {row['重述率']:<10.1f}")

    return sector


def year_trend_analysis(df):
    """年份趋势分析"""
    print("\n" + "=" * 70)
    print("盈余质量年份趋势")
    print("=" * 70)

    yearly = df.groupby('Year').agg(
        样本数=('Stkcd', 'count'),
        M_Score均值=('M_Score_w', 'mean'),
        M_Score中位数=('M_Score_w', 'median'),
        综合评分均值=('综合风险评分', 'mean'),
        高风险比例=('风险等级', lambda x: ((x == '极高风险') | (x == '高风险')).sum() / len(x) * 100),
        重述率=('IfCorrect', lambda x: (x > 0).sum() / len(x) * 100),
    ).reset_index()

    print(f"\n{'年份':<8s} {'样本':<6s} {'M-Score均值':<12s} {'M-Score中位':<12s} {'评分均值':<10s} {'高风险%':<10s} {'重述率%':<10s}")
    print("-" * 80)
    for _, row in yearly.iterrows():
        print(f"{int(row['Year']):<8d} {int(row['样本数']):<6d} "
              f"{row['M_Score均值']:<12.2f} {row['M_Score中位数']:<12.2f} "
              f"{row['综合评分均值']:<10.1f} {row['高风险比例']:<10.2f} {row['重述率']:<10.1f}")

    return yearly


def high_risk_details(df):
    """高风险公司详细分析"""
    print("\n" + "=" * 70)
    print("高风险 + 极高风险公司详细清单")
    print("=" * 70)

    high_risk = df[df['风险等级'].isin(['极高风险', '高风险'])].copy()
    high_risk = high_risk.sort_values('综合风险评分', ascending=False)

    print(f"\n总计: {len(high_risk)} 家高风险公司")
    print(f"\n按年份分布:")
    for year in sorted(high_risk['Year'].unique()):
        count = len(high_risk[high_risk['Year'] == year])
        names = high_risk[high_risk['Year'] == year]['ShortName'].head(5).tolist()
        print(f"  {int(year)}: {count} 家, 例: {', '.join([str(n)[:10] for n in names])}")

    print(f"\n按行业分布 (Top 10):")
    ind_count = high_risk.groupby('Indnme').size().sort_values(ascending=False)
    for ind, count in ind_count.head(10).items():
        print(f"  {str(ind)[:30]}: {count} 家")

    # ST股票中的高风险
    st_high_risk = high_risk[high_risk['ShortName'].astype(str).str.contains('ST|\\*ST', na=False)]
    print(f"\n其中ST/*ST股票: {len(st_high_risk)} 家 (占高风险公司的 {len(st_high_risk)/len(high_risk)*100:.1f}%)")

    # 非ST高风险公司
    non_st = high_risk[~high_risk['ShortName'].astype(str).str.contains('ST|\\*ST', na=False)]
    print(f"非ST高风险公司: {len(non_st)} 家")
    print("\n需要重点关注的非ST高风险公司:")
    for _, row in non_st.head(20).iterrows():
        print(f"  {str(row['Stkcd']):>8s} {str(row['ShortName'])[:15]:<15s} "
              f"| {int(row['Year'])} | {str(row['Indnme'])[:20]:<20s} "
              f"| M-Score:{row['M_Score']:.2f} | 评分:{row['综合风险评分']:.0f}")

    return high_risk


def main():
    # 加载数据
    df = load_and_clean()

    # 行业分析
    industry = industry_analysis(df)

    # 门类分析
    sector = sector_analysis(df, industry)

    # 年份趋势
    yearly = year_trend_analysis(df)

    # 高风险详情
    high_risk = high_risk_details(df)

    # 保存结果
    print(f"\n保存行业分析结果到 {OUTPUT_PATH}...")
    industry.to_csv(OUTPUT_PATH, index=False, encoding='utf-8-sig')

    # 保存门类汇总
    print(f"保存门类汇总到 {SUMMARY_PATH}...")
    sector.to_csv(SUMMARY_PATH, index=False, encoding='utf-8-sig')

    print("\n分析完成!")
    return df, industry, sector, high_risk


if __name__ == '__main__':
    df, industry, sector, high_risk = main()
