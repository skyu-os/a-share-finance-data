"""
A股金融危机期间逆势分析
分析2008、2015、2018、2020四次危机期间哪些板块和公司逆势上涨
"""

import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# 1. 定义危机年份和基准年份
# ============================================================
CRISIS_PAIRS = {
    '2008金融危机': {'crisis': 2008, 'base': 2007},
    '2015股灾':     {'crisis': 2015, 'base': 2014},
    '2018去杠杆':   {'crisis': 2018, 'base': 2017},
    '2020疫情':     {'crisis': 2020, 'base': 2019},
}

# 需要的列
NEEDED_COLS = [
    'Stkcd', 'ShortName', 'Indcd', 'Indnme', 'Accper',
    'B001101000',  # 营业收入
    'B002000000',  # 净利润
    'B002000101',  # 归母净利润
    'C001000000',  # 经营现金流
    'A001000000',  # 总资产
    'A003000000',  # 所有者权益
    'A002000000',  # 负债合计
    'B001201000',  # 营业成本
]

# ============================================================
# 2. 分块读取数据，只保留需要的年份
# ============================================================
print("=" * 70)
print("A股金融危机期间逆势分析")
print("=" * 70)

# 需要的年份
needed_years = set()
for pair in CRISIS_PAIRS.values():
    needed_years.add(pair['crisis'])
    needed_years.add(pair['base'])
# 额外保留2024用于最新ROE筛选
needed_years.add(2024)
print(f"需要的年份: {sorted(needed_years)}")

print("\n正在分块读取数据...")
chunks = []
reader = pd.read_stata(
    r"E:\A股上市公司财务数据合集\上市公司财务年度数据合并（90-24）.dta",
    columns=NEEDED_COLS,
    chunksize=30000,
    convert_categoricals=False
)

chunk_count = 0
for chunk in reader:
    chunk_count += 1
    # 提取年份
    chunk['year'] = chunk['Accper'].astype(str).str[:4].astype(int)
    # 只保留需要的年份
    chunk = chunk[chunk['year'].isin(needed_years)]
    if len(chunk) > 0:
        chunks.append(chunk)
    if chunk_count % 100 == 0:
        print(f"  已处理 {chunk_count * 30000:,} 行...")

print(f"读取完成，共 {chunk_count} 个chunk")
df = pd.concat(chunks, ignore_index=True)
del chunks
print(f"筛选后数据量: {len(df):,} 行")
print(f"年份分布:\n{df['year'].value_counts().sort_index()}")

# ============================================================
# 3. 数据清洗
# ============================================================
print("\n正在清洗数据...")

# 只保留年报数据（12月31日）
df = df[df['Accper'].astype(str).str.endswith('12-31')].copy()
print(f"仅保留年报后: {len(df):,} 行")

# 转换数值列
num_cols = ['B001101000', 'B002000000', 'B002000101', 'C001000000',
            'A001000000', 'A003000000', 'A002000000', 'B001201000']
for col in num_cols:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# Indcd首字母作为门类
df['sector'] = df['Indcd'].astype(str).str[0].str.upper()
# 过滤无效门类
df = df[df['sector'].apply(lambda x: x.isalpha() if pd.notna(x) else False)].copy()
print(f"有效门类: {sorted(df['sector'].unique())}")
print(f"门类数量: {df['sector'].nunique()}")

# ============================================================
# 4. 构建每家公司每年的指标面板
# ============================================================
print("\n正在构建公司-年度面板...")

# 对同一公司同年取最新记录（去重）
panel = df.sort_values('Accper').drop_duplicates(
    subset=['Stkcd', 'year'], keep='last'
)
panel = panel.set_index(['Stkcd', 'year'])

# 计算毛利率
panel['gross_margin'] = np.where(
    panel['B001101000'] != 0,
    (panel['B001101000'] - panel['B001201000']) / panel['B001101000'].abs(),
    np.nan
)
# ROE
panel['roe'] = np.where(
    panel['A003000000'] != 0,
    panel['B002000000'] / panel['A003000000'],
    np.nan
)
# 资产负债率
panel['leverage'] = np.where(
    panel['A001000000'] != 0,
    panel['A002000000'] / panel['A001000000'],
    np.nan
)

panel = panel.reset_index()
print(f"面板数据: {len(panel):,} 行, {panel['Stkcd'].nunique():,} 家公司")

# ============================================================
# 5. 构建危机分析表
# ============================================================
print("\n正在计算各危机期间指标...")

crisis_records = []

for crisis_name, years in CRISIS_PAIRS.items():
    crisis_year = years['crisis']
    base_year = years['base']

    base = panel[panel['year'] == base_year].set_index('Stkcd')
    crisis = panel[panel['year'] == crisis_year].set_index('Stkcd')

    # 找到两年都有数据的公司
    common = base.index.intersection(crisis.index)
    print(f"  {crisis_name}: {base_year}年{len(base)}家, {crisis_year}年{len(crisis)}家, 交集{len(common)}家")

    for stkcd in common:
        b = base.loc[stkcd]
        c = crisis.loc[stkcd]

        # 可能有重复行（多个证券），取第一行
        if isinstance(b, pd.DataFrame):
            b = b.iloc[0]
        if isinstance(c, pd.DataFrame):
            c = c.iloc[0]

        # 营收增长率
        rev_base = b['B001101000']
        rev_crisis = c['B001101000']
        if pd.notna(rev_base) and pd.notna(rev_crisis) and abs(rev_base) > 0:
            rev_growth = (rev_crisis - rev_base) / abs(rev_base)
        else:
            rev_growth = np.nan

        # 净利润增长率
        np_base = b['B002000000']
        np_crisis = c['B002000000']
        if pd.notna(np_base) and pd.notna(np_crisis) and abs(np_base) > 0:
            np_growth = (np_crisis - np_base) / abs(np_base)
        else:
            np_growth = np.nan

        # 经营现金流变动
        cf_base = b['C001000000']
        cf_crisis = c['C001000000']
        if pd.notna(cf_base) and pd.notna(cf_crisis):
            cf_change = cf_crisis - cf_base
        else:
            cf_change = np.nan

        # ROE变动
        roe_base = b['roe']
        roe_crisis = c['roe']
        if pd.notna(roe_base) and pd.notna(roe_crisis):
            roe_change = roe_crisis - roe_base
        else:
            roe_change = np.nan

        # 毛利率变动
        gm_base = b['gross_margin']
        gm_crisis = c['gross_margin']
        if pd.notna(gm_base) and pd.notna(gm_crisis):
            gm_change = gm_crisis - gm_base
        else:
            gm_change = np.nan

        # 资产负债率变动
        lev_base = b['leverage']
        lev_crisis = c['leverage']
        if pd.notna(lev_base) and pd.notna(lev_crisis):
            lev_change = lev_crisis - lev_base
        else:
            lev_change = np.nan

        crisis_records.append({
            'crisis': crisis_name,
            'crisis_year': crisis_year,
            'Stkcd': stkcd,
            'ShortName': c['ShortName'] if pd.notna(c.get('ShortName')) else b.get('ShortName', ''),
            'Indcd': c['Indcd'] if pd.notna(c.get('Indcd')) else b.get('Indcd', ''),
            'Indnme': c['Indnme'] if pd.notna(c.get('Indnme')) else b.get('Indnme', ''),
            'sector': str(c['Indcd'])[0].upper() if pd.notna(c.get('Indcd')) else str(b.get('Indcd', ''))[0].upper(),
            'rev_growth': rev_growth,
            'np_growth': np_growth,
            'cf_change': cf_change,
            'roe_change': roe_change,
            'gm_change': gm_change,
            'lev_change': lev_change,
            'rev_positive': 1 if (pd.notna(rev_growth) and rev_growth > 0) else 0,
        })

crisis_df = pd.DataFrame(crisis_records)
print(f"\n危机分析记录总计: {len(crisis_df):,} 条")

# ============================================================
# 6. 板块层面分析
# ============================================================
print("\n" + "=" * 70)
print("板块层面分析")
print("=" * 70)

sector_agg = crisis_df.groupby(['crisis', 'sector']).agg(
    company_count=('Stkcd', 'nunique'),
    avg_rev_growth=('rev_growth', 'mean'),
    median_rev_growth=('rev_growth', 'median'),
    avg_np_growth=('np_growth', 'mean'),
    median_np_growth=('np_growth', 'median'),
    avg_cf_change=('cf_change', 'mean'),
    avg_roe_change=('roe_change', 'mean'),
    avg_gm_change=('gm_change', 'mean'),
    avg_lev_change=('lev_change', 'mean'),
    positive_count=('rev_positive', 'sum'),
).reset_index()
sector_agg['positive_ratio'] = sector_agg['positive_count'] / sector_agg['company_count']

# 统计每个门类在4场危机中有几场逆势（板块整体营收正增长）
sector_crisis_agg = crisis_df.groupby(['crisis', 'sector']).agg(
    sector_rev_growth=('rev_growth', 'mean'),
).reset_index()
sector_crisis_agg['sector_positive'] = (sector_crisis_agg['sector_rev_growth'] > 0).astype(int)
sector_resist_count = sector_crisis_agg.groupby('sector')['sector_positive'].sum().reset_index()
sector_resist_count.columns = ['sector', 'crisis_positive_count']

# 合并
sector_agg = sector_agg.merge(sector_resist_count, on='sector', how='left')

# 保存
sector_agg.to_csv(
    r"E:\A股上市公司财务数据合集\crisis_during_sector.csv",
    index=False, encoding='utf-8-sig'
)
print(f"\n板块层面结果已保存: crisis_during_sector.csv ({len(sector_agg)} 行)")

# ============================================================
# 7. 终端打印：每场危机中逆势占比最高的板块
# ============================================================
print("\n" + "=" * 70)
print("每场危机中逆势占比最高的板块（收入正增长公司占比）")
print("=" * 70)

for crisis_name in CRISIS_PAIRS.keys():
    print(f"\n--- {crisis_name} ---")
    sub = sector_agg[sector_agg['crisis'] == crisis_name].sort_values(
        'positive_ratio', ascending=False
    )
    display_cols = ['sector', 'company_count', 'positive_ratio',
                    'avg_rev_growth', 'median_rev_growth', 'avg_np_growth']
    print(sub[display_cols].head(10).to_string(index=False, float_format='{:.2%}'.format))

# ============================================================
# 8. 公司层面分析：找出逆势公司
# ============================================================
print("\n" + "=" * 70)
print("公司层面分析")
print("=" * 70)

# 每家公司在每场危机中的表现
company_crisis = crisis_df[crisis_df['rev_positive'] == 1].groupby('Stkcd').agg(
    resist_count=('crisis', 'count'),
    resist_crises=('crisis', lambda x: '; '.join(sorted(x))),
    ShortName=('ShortName', 'last'),
    Indcd=('Indcd', 'last'),
    Indnme=('Indnme', 'last'),
    sector=('sector', 'last'),
    avg_rev_growth=('rev_growth', 'mean'),
    avg_np_growth=('np_growth', 'mean'),
    avg_cf_change=('cf_change', 'mean'),
    avg_roe_change=('roe_change', 'mean'),
    avg_gm_change=('gm_change', 'mean'),
    avg_lev_change=('lev_change', 'mean'),
).reset_index()

# 获取各危机年份的具体增长率
crisis_detail = crisis_df.pivot_table(
    index='Stkcd', columns='crisis',
    values=['rev_growth', 'np_growth'],
    aggfunc='first'
)
# 扁平化列名
crisis_detail.columns = [f"{col[0]}_{col[1]}" for col in crisis_detail.columns]
crisis_detail = crisis_detail.reset_index()

company_crisis = company_crisis.merge(crisis_detail, on='Stkcd', how='left')

# ============================================================
# 9. 获取2024年数据用于ROE和资产负债率筛选
# ============================================================
print("\n获取2024年最新数据...")
panel_2024 = panel[panel['year'] == 2024].set_index('Stkcd')
# 去重
panel_2024 = panel_2024[~panel_2024.index.duplicated(keep='first')]
company_crisis = company_crisis.merge(
    panel_2024[['roe', 'leverage']].rename(columns={'roe': 'roe_2024', 'leverage': 'leverage_2024'}),
    left_on='Stkcd', right_index=True, how='left'
)

# ============================================================
# 10. 筛选4次全逆势和3次逆势公司
# ============================================================
all_resist = company_crisis[company_crisis['resist_count'] == 4].copy()
three_resist = company_crisis[company_crisis['resist_count'] == 3].copy()

print(f"\n4次全逆势公司: {len(all_resist)} 家")
print(f"3次逆势公司: {len(three_resist)} 家")

# 进一步筛选：2024年ROE>10%、资产负债率<60%
all_resist_quality = all_resist[
    (all_resist['roe_2024'] > 0.10) &
    (all_resist['leverage_2024'] < 0.60)
].copy()
three_resist_quality = three_resist[
    (three_resist['roe_2024'] > 0.10) &
    (three_resist['leverage_2024'] < 0.60)
].copy()

print(f"4次全逆势 + 2024年ROE>10% + 负债率<60%: {len(all_resist_quality)} 家")
print(f"3次逆势 + 2024年ROE>10% + 负债率<60%: {len(three_resist_quality)} 家")

# ============================================================
# 11. 合并保存公司层面CSV
# ============================================================
# 标记质量筛选
all_resist['quality_filtered'] = all_resist['Stkcd'].isin(all_resist_quality['Stkcd'])
three_resist['quality_filtered'] = three_resist['Stkcd'].isin(three_resist_quality['Stkcd'])

company_output = pd.concat([all_resist, three_resist], ignore_index=True)
# 按逆势次数降序、平均营收增长率降序排列
company_output = company_output.sort_values(
    ['resist_count', 'avg_rev_growth'], ascending=[False, False]
)

# 选择输出列
output_cols = [
    'Stkcd', 'ShortName', 'Indcd', 'Indnme', 'sector',
    'resist_count', 'resist_crises',
    'rev_growth_2008金融危机', 'rev_growth_2015股灾',
    'rev_growth_2018去杠杆', 'rev_growth_2020疫情',
    'np_growth_2008金融危机', 'np_growth_2015股灾',
    'np_growth_2018去杠杆', 'np_growth_2020疫情',
    'avg_rev_growth', 'avg_np_growth', 'avg_cf_change',
    'avg_roe_change', 'avg_gm_change', 'avg_lev_change',
    'roe_2024', 'leverage_2024', 'quality_filtered'
]
# 只选择存在的列
output_cols = [c for c in output_cols if c in company_output.columns]
company_output = company_output[output_cols]

company_output.to_csv(
    r"E:\A股上市公司财务数据合集\crisis_during_companies.csv",
    index=False, encoding='utf-8-sig'
)
print(f"\n公司层面结果已保存: crisis_during_companies.csv ({len(company_output)} 行)")

# ============================================================
# 12. 终端打印：4次全逆势公司清单
# ============================================================
print("\n" + "=" * 70)
print("4次全逆势公司清单（在全部4场危机中收入均正增长）")
print("=" * 70)

if len(all_resist) > 0:
    display_all = all_resist.sort_values('avg_rev_growth', ascending=False)
    display_cols = ['Stkcd', 'ShortName', 'Indnme',
                    'rev_growth_2008金融危机', 'rev_growth_2015股灾',
                    'rev_growth_2018去杠杆', 'rev_growth_2020疫情',
                    'avg_rev_growth', 'avg_np_growth', 'roe_2024']
    display_cols = [c for c in display_cols if c in display_all.columns]
    print(display_all[display_cols].to_string(index=False, float_format='{:.2%}'.format))

    print(f"\n--- 其中2024年ROE>10%且负债率<60%的优质公司 ({len(all_resist_quality)} 家) ---")
    if len(all_resist_quality) > 0:
        print(all_resist_quality[display_cols].to_string(index=False, float_format='{:.2%}'.format))
else:
    print("没有找到4次全逆势的公司")

# ============================================================
# 13. 终端打印：3次逆势公司Top 30
# ============================================================
print("\n" + "=" * 70)
print("3次逆势公司Top 30（按平均营收增长率排序）")
print("=" * 70)

if len(three_resist) > 0:
    top30 = three_resist.sort_values('avg_rev_growth', ascending=False).head(30)
    display_cols_3 = ['Stkcd', 'ShortName', 'Indnme', 'resist_crises',
                      'avg_rev_growth', 'avg_np_growth', 'roe_2024', 'leverage_2024']
    display_cols_3 = [c for c in display_cols_3 if c in top30.columns]
    print(top30[display_cols_3].to_string(index=False, float_format='{:.2%}'.format))

    print(f"\n--- 其中2024年ROE>10%且负债率<60%的优质公司 ({len(three_resist_quality)} 家) ---")
    if len(three_resist_quality) > 0:
        top30q = three_resist_quality.sort_values('avg_rev_growth', ascending=False).head(30)
        print(top30q[display_cols_3].to_string(index=False, float_format='{:.2%}'.format))
else:
    print("没有找到3次逆势的公司")

# ============================================================
# 14. 补充：板块层面4场危机汇总表
# ============================================================
print("\n" + "=" * 70)
print("板块逆势次数汇总（4场危机中有几场板块整体收入正增长）")
print("=" * 70)

sector_summary = sector_agg.groupby('sector').agg(
    total_companies=('company_count', 'mean'),
    crisis_positive_count=('crisis_positive_count', 'first'),
    avg_positive_ratio=('positive_ratio', 'mean'),
).reset_index().sort_values('crisis_positive_count', ascending=False)
print(sector_summary.to_string(index=False, float_format='{:.2%}'.format))

print("\n" + "=" * 70)
print("分析完成！")
print("=" * 70)
