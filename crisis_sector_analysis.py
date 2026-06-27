# -*- coding: utf-8 -*-
"""
A股各行业板块在历次金融危机中的表现分析
"""

import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

DATA_PATH = r"E:\A股上市公司财务数据合集\上市公司财务年度数据合并（90-24）.dta"
OUT_DETAIL = r"E:\A股上市公司财务数据合集\crisis_sector_analysis.csv"
OUT_RANKING = r"E:\A股上市公司财务数据合集\crisis_resilience_ranking.csv"

# 关键列
KEY_COLS = ['Stkcd', 'Indcd', 'Accper', 'B001101000', 'B002000000',
            'A003000000', 'C001000000', 'A001000000', 'A002000000']

SECTOR_MAP = {
    'A': '农林牧渔', 'B': '采矿业', 'C': '制造业', 'D': '电力热力燃气水',
    'E': '建筑业', 'F': '批发零售', 'G': '交运仓储', 'H': '住宿餐饮',
    'I': '信息软件', 'J': '金融业', 'K': '房地产业', 'L': '租赁商务',
    'M': '科研技术', 'N': '水利环境', 'O': '居民服务', 'P': '教育',
    'Q': '卫生', 'R': '文体娱乐', 'S': '综合'
}

# 四次危机定义: (前高年份, 谷底年份, 修复结束年份)
CRISES = {
    '2008金融危机': (2007, 2008, 2010),
    '2015股灾':     (2014, 2015, 2017),
    '2018去杠杆':   (2017, 2018, 2020),
    '2020疫情':     (2019, 2020, 2022),
}

# -------------------------------------------------------
# Step 1: 分块读取数据，汇总到 板块×年份 层面
# -------------------------------------------------------
print("=" * 70)
print("Step 1: 分块读取 .dta 文件并汇总 ...")
print("=" * 70)

# 我们需要收集: 板块×年份 的 营收总和、净利润总和、权益总和、经营现金流总和、公司数、
# 以及板块内各公司数据用于计算逆势公司占比
# 为节省内存，先收集 板块×年份 汇总 + 板块×公司×年份 的营收用于逆势判断

sector_year_agg = {}   # (sector, year) -> {revenue, net_profit, equity, cashflow, n_firms}
sector_firm_rev = {}   # (sector, firm, year) -> revenue (for resistance calc)

reader = pd.read_stata(DATA_PATH, iterator=True, chunksize=50000)
chunk_idx = 0
for chunk in reader:
    chunk_idx += 1
    if chunk_idx % 10 == 0:
        print(f"  已处理 {chunk_idx} 个分块 ...")

    # 只保留需要的列 (有些列可能不存在于某些分块)
    available_cols = [c for c in KEY_COLS if c in chunk.columns]
    chunk = chunk[available_cols].copy()

    # 过滤合并报表
    if 'Typrep' in chunk.columns:
        chunk = chunk[chunk['Typrep'] == 'A']

    # 提取年份
    chunk['year'] = chunk['Accper'].astype(str).str[:4].astype(int)

    # 提取门类代码
    chunk['sector'] = chunk['Indcd'].astype(str).str[0]

    # 过滤有效门类
    chunk = chunk[chunk['sector'].isin(SECTOR_MAP.keys())]

    # 数值列
    for col in ['B001101000', 'B002000000', 'A003000000', 'C001000000']:
        if col in chunk.columns:
            chunk[col] = pd.to_numeric(chunk[col], errors='coerce')
        else:
            chunk[col] = np.nan

    # 板块×年份 汇总
    grouped = chunk.groupby(['sector', 'year']).agg(
        revenue=('B001101000', 'sum'),
        net_profit=('B002000000', 'sum'),
        equity=('A003000000', 'sum'),
        cashflow=('C001000000', 'sum'),
        n_firms=('Stkcd', 'nunique'),
    ).reset_index()

    for _, row in grouped.iterrows():
        key = (row['sector'], int(row['year']))
        if key not in sector_year_agg:
            sector_year_agg[key] = {'revenue': 0, 'net_profit': 0, 'equity': 0, 'cashflow': 0, 'n_firms': 0}
        sector_year_agg[key]['revenue'] += row['revenue']
        sector_year_agg[key]['net_profit'] += row['net_profit']
        sector_year_agg[key]['equity'] += row['equity']
        sector_year_agg[key]['cashflow'] += row['cashflow']
        sector_year_agg[key]['n_firms'] = max(sector_year_agg[key]['n_firms'], row['n_firms'])

    # 公司级别营收用于逆势判断
    firm_rev = chunk.groupby(['sector', 'Stkcd', 'year'])['B001101000'].sum().reset_index()
    for _, row in firm_rev.iterrows():
        key = (row['sector'], row['Stkcd'], int(row['year']))
        sector_firm_rev[key] = row['B001101000']

print(f"  共处理 {chunk_idx} 个分块")
print(f"  板块×年份记录数: {len(sector_year_agg)}")
print(f"  公司×年份记录数: {len(sector_firm_rev)}")

# -------------------------------------------------------
# Step 2: 转为DataFrame方便计算
# -------------------------------------------------------
print("\n" + "=" * 70)
print("Step 2: 构建分析数据 ...")
print("=" * 70)

# 板块×年份 DataFrame
rows = []
for (sector, year), vals in sector_year_agg.items():
    rows.append({
        'sector': sector, 'year': year,
        'revenue': vals['revenue'], 'net_profit': vals['net_profit'],
        'equity': vals['equity'], 'cashflow': vals['cashflow'],
        'n_firms': vals['n_firms']
    })
df_sy = pd.DataFrame(rows)

# 计算ROE
df_sy['roe'] = df_sy['net_profit'] / df_sy['equity'].replace(0, np.nan)

# 公司×年份 DataFrame (仅需要的年份)
needed_years = set()
for (_, trough, end) in CRISES.values():
    needed_years.update([trough - 1, trough, trough + 1, end])

firm_rows = []
for (sector, firm, year), rev in sector_firm_rev.items():
    if year in needed_years:
        firm_rows.append({'sector': sector, 'firm': firm, 'year': year, 'revenue': rev})
df_firm = pd.DataFrame(firm_rows)

# -------------------------------------------------------
# Step 3: 逐次危机分析
# -------------------------------------------------------
print("\n" + "=" * 70)
print("Step 3: 逐次危机分析 ...")
print("=" * 70)

detail_records = []

for crisis_name, (pre_year, trough_year, recovery_year) in CRISES.items():
    print(f"\n--- {crisis_name}: 前高={pre_year}, 谷底={trough_year}, 修复至={recovery_year} ---")

    for sector in sorted(SECTOR_MAP.keys()):
        sector_name = SECTOR_MAP[sector]

        def get_val(year, field):
            key = (sector, year)
            if key in sector_year_agg:
                return sector_year_agg[key].get(field, np.nan)
            return np.nan

        # 前高和谷底数据
        rev_pre = get_val(pre_year, 'revenue')
        rev_trough = get_val(trough_year, 'revenue')
        np_pre = get_val(pre_year, 'net_profit')
        np_trough = get_val(trough_year, 'net_profit')
        eq_pre = get_val(pre_year, 'equity')
        eq_trough = get_val(trough_year, 'equity')
        cf_pre = get_val(pre_year, 'cashflow')
        cf_trough = get_val(trough_year, 'cashflow')

        # 危机期间增长率
        rev_growth = (rev_trough - rev_pre) / abs(rev_pre) if rev_pre and abs(rev_pre) > 0 else np.nan
        np_growth = (np_trough - np_pre) / abs(np_pre) if np_pre and abs(np_pre) > 0 else np.nan
        roe_pre = np_pre / eq_pre if eq_pre and abs(eq_pre) > 0 else np.nan
        roe_trough = np_trough / eq_trough if eq_trough and abs(eq_trough) > 0 else np.nan
        roe_change = roe_trough - roe_pre if not (np.isnan(roe_pre) or np.isnan(roe_trough)) else np.nan
        cf_change = cf_trough - cf_pre if not (np.isnan(cf_pre) or np.isnan(cf_trough)) else np.nan

        # 逆势指标: 谷底年份中收入正增长的公司占比
        firms_pre = df_firm[(df_firm['sector'] == sector) & (df_firm['year'] == pre_year)][['firm', 'revenue']].rename(columns={'revenue': 'rev_pre'})
        firms_trough = df_firm[(df_firm['sector'] == sector) & (df_firm['year'] == trough_year)][['firm', 'revenue']].rename(columns={'revenue': 'rev_trough'})
        merged = firms_pre.merge(firms_trough, on='firm', how='inner')
        if len(merged) > 0:
            merged['growth'] = (merged['rev_trough'] - merged['rev_pre']) / merged['rev_pre'].abs().replace(0, np.nan)
            resistance_ratio = (merged['growth'] > 0).sum() / len(merged)
        else:
            resistance_ratio = np.nan

        # 修复年数: 从谷底恢复到前高水平所需年数
        recovery_years = np.nan
        if rev_pre and rev_pre > 0:
            for offset in range(1, (recovery_year - trough_year) + 1):
                rev_check = get_val(trough_year + offset, 'revenue')
                if rev_check and rev_check >= rev_pre:
                    recovery_years = offset
                    break
            else:
                # 如果到修复结束年还没恢复
                rev_end = get_val(recovery_year, 'revenue')
                if rev_end and rev_end >= rev_pre:
                    recovery_years = recovery_year - trough_year
                else:
                    recovery_years = recovery_year - trough_year + 1  # 未完全恢复，标记为 >max

        detail_records.append({
            'crisis': crisis_name,
            'sector_code': sector,
            'sector_name': sector_name,
            'pre_year': pre_year,
            'trough_year': trough_year,
            'revenue_pre': rev_pre,
            'revenue_trough': rev_trough,
            'revenue_growth_pct': round(rev_growth * 100, 2) if not np.isnan(rev_growth) else np.nan,
            'net_profit_pre': np_pre,
            'net_profit_trough': np_trough,
            'np_growth_pct': round(np_growth * 100, 2) if not np.isnan(np_growth) else np.nan,
            'roe_pre': round(roe_pre * 100, 2) if not np.isnan(roe_pre) else np.nan,
            'roe_trough': round(roe_trough * 100, 2) if not np.isnan(roe_trough) else np.nan,
            'roe_change_pp': round(roe_change * 100, 2) if not np.isnan(roe_change) else np.nan,
            'cashflow_pre': cf_pre,
            'cashflow_trough': cf_trough,
            'cashflow_change': cf_change,
            'resistance_ratio_pct': round(resistance_ratio * 100, 2) if not np.isnan(resistance_ratio) else np.nan,
            'recovery_years': recovery_years,
        })

df_detail = pd.DataFrame(detail_records)

# -------------------------------------------------------
# Step 4: 综合韧性评分
# -------------------------------------------------------
print("\n" + "=" * 70)
print("Step 4: 综合韧性评分 ...")
print("=" * 70)

ranking_rows = []
for sector in sorted(SECTOR_MAP.keys()):
    sector_name = SECTOR_MAP[sector]
    sdf = df_detail[df_detail['sector_code'] == sector]

    # 穿越能力: 四次危机中有几次收入正增长
    positive_crises = (sdf['revenue_growth_pct'] > 0).sum()
    total_crises = len(sdf)

    # 平均逆势公司占比
    avg_resistance = sdf['resistance_ratio_pct'].mean()

    # 平均修复年数 (越少越好)
    avg_recovery = sdf['recovery_years'].mean()

    # 平均营收降幅 (越小越好)
    avg_rev_growth = sdf['revenue_growth_pct'].mean()

    # 平均ROE变动 (越小说明受冲击越小)
    avg_roe_change = sdf['roe_change_pp'].mean()

    ranking_rows.append({
        'sector_code': sector,
        'sector_name': sector_name,
        'cross_crisis_count': positive_crises,
        'avg_resistance_ratio_pct': round(avg_resistance, 2) if not np.isnan(avg_resistance) else np.nan,
        'avg_recovery_years': round(avg_recovery, 1) if not np.isnan(avg_recovery) else np.nan,
        'avg_revenue_growth_pct': round(avg_rev_growth, 2) if not np.isnan(avg_rev_growth) else np.nan,
        'avg_roe_change_pp': round(avg_roe_change, 2) if not np.isnan(avg_roe_change) else np.nan,
    })

df_rank = pd.DataFrame(ranking_rows)

# 综合评分: 穿越次数(权重35%) + 逆势占比(权重25%) + 修复速度(权重20%) + 营收韧性(权重20%)
def normalize_series(s, higher_better=True):
    """归一化到0-100"""
    s = s.fillna(s.median())
    mn, mx = s.min(), s.max()
    if mx == mn:
        return pd.Series(50, index=s.index)
    norm = (s - mn) / (mx - mn) * 100
    if not higher_better:
        norm = 100 - norm
    return norm

df_rank['score_cross'] = normalize_series(df_rank['cross_crisis_count'], higher_better=True) * 0.35
df_rank['score_resist'] = normalize_series(df_rank['avg_resistance_ratio_pct'], higher_better=True) * 0.25
df_rank['score_recover'] = normalize_series(df_rank['avg_recovery_years'], higher_better=False) * 0.20
df_rank['score_rev'] = normalize_series(df_rank['avg_revenue_growth_pct'], higher_better=True) * 0.20

df_rank['total_score'] = (
    df_rank['score_cross'] + df_rank['score_resist'] +
    df_rank['score_recover'] + df_rank['score_rev']
).round(1)

df_rank = df_rank.sort_values('total_score', ascending=False).reset_index(drop=True)
df_rank.index = df_rank.index + 1  # 排名从1开始
df_rank.index.name = 'rank'

# -------------------------------------------------------
# Step 5: 输出
# -------------------------------------------------------
print("\n" + "=" * 70)
print("Step 5: 输出CSV ...")
print("=" * 70)

df_detail.to_csv(OUT_DETAIL, index=False, encoding='utf-8-sig')
print(f"  详细数据已保存: {OUT_DETAIL}")
print(f"  记录数: {len(df_detail)}")

df_rank_out = df_rank.drop(columns=['score_cross', 'score_resist', 'score_recover', 'score_rev'])
df_rank_out.to_csv(OUT_RANKING, encoding='utf-8-sig')
print(f"  韧性排名已保存: {OUT_RANKING}")

# -------------------------------------------------------
# Step 6: 打印结果
# -------------------------------------------------------
print("\n")
print("=" * 80)
print("A股行业板块危机韧性排名")
print("=" * 80)
print(f"{'排名':>4}  {'板块':<10}  {'穿越次数':>8}  {'逆势占比%':>10}  "
      f"{'平均修复年':>10}  {'平均营收变动%':>12}  {'平均ROE变动pp':>12}  {'综合得分':>8}")
print("-" * 90)

for idx, row in df_rank.iterrows():
    print(f"{idx:>4}  {row['sector_name']:<10}  {row['cross_crisis_count']:>8}  "
          f"{row['avg_resistance_ratio_pct']:>10.1f}  {row['avg_recovery_years']:>10.1f}  "
          f"{row['avg_revenue_growth_pct']:>12.1f}  {row['avg_roe_change_pp']:>12.1f}  "
          f"{row['total_score']:>8.1f}")

# 关键发现
print("\n")
print("=" * 80)
print("关键发现")
print("=" * 80)

top3 = df_rank.head(3)
bottom3 = df_rank.tail(3)

print(f"\n[韧性最强 TOP 3]")
for idx, row in top3.iterrows():
    print(f"  {idx}. {row['sector_name']} - 穿越{int(row['cross_crisis_count'])}次危机, "
          f"逆势占比{row['avg_resistance_ratio_pct']:.1f}%, "
          f"修复{row['avg_recovery_years']:.1f}年, 得分{row['total_score']}")

print(f"\n[韧性最弱 BOTTOM 3]")
for idx, row in bottom3.iterrows():
    print(f"  {idx}. {row['sector_name']} - 穿越{int(row['cross_crisis_count'])}次危机, "
          f"逆势占比{row['avg_resistance_ratio_pct']:.1f}%, "
          f"修复{row['avg_recovery_years']:.1f}年, 得分{row['total_score']}")

# 各危机中最抗跌板块
print(f"\n[各危机中最抗跌板块]")
for crisis_name in CRISES.keys():
    cdf = df_detail[df_detail['crisis'] == crisis_name]
    best = cdf.loc[cdf['revenue_growth_pct'].idxmax()]
    worst = cdf.loc[cdf['revenue_growth_pct'].idxmin()]
    print(f"  {crisis_name}:")
    print(f"    最抗跌: {best['sector_name']} (营收变动{best['revenue_growth_pct']:+.1f}%)")
    print(f"    最受伤: {worst['sector_name']} (营收变动{worst['revenue_growth_pct']:+.1f}%)")

print("\n分析完成!")
