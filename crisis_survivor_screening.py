# -*- coding: utf-8 -*-
"""
金融危机穿越者筛选脚本
筛选在2008/2015/2018/2020四次危机中表现稳健的公司
"""

import pandas as pd
import numpy as np
import time
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("金融危机穿越者公司筛选")
print("=" * 80)

# ============================================================
# 第一步: 分块读取dta文件, 提取所需字段
# ============================================================
print("\n[步骤1/6] 分块读取dta文件, 提取关键财务指标...")

DTA_PATH = 'E:/A股上市公司财务数据合集/上市公司财务年度数据合并（90-24）.dta'

# 需要提取的列
USE_COLS = [
    'Stkcd', 'ShortName', 'Accper', 'Typrep',
    'B001101000',  # 营业收入
    'B002000000',  # 净利润
    'B002000101',  # 归母净利润
    'C001000000',  # 经营现金流
    'A001000000',  # 总资产
    'A003000000',  # 所有者权益
    'A002000000',  # 负债合计
    'Indcd', 'Indnme',
]

chunks = []
total_rows = 0
chunk_count = 0

start_time = time.time()
reader = pd.read_stata(DTA_PATH, iterator=True, chunksize=50000)

for chunk in reader:
    chunk_count += 1
    # 只保留需要的列(有些列可能不存在,做容错)
    available_cols = [c for c in USE_COLS if c in chunk.columns]
    chunk = chunk[available_cols].copy()
    chunks.append(chunk)
    total_rows += len(chunk)
    if chunk_count % 5 == 0:
        elapsed = time.time() - start_time
        print(f"  已读取 {chunk_count} 块, 共 {total_rows:,} 行, 耗时 {elapsed:.1f}s")

# 合并所有块
print(f"  合并 {chunk_count} 个数据块...")
df = pd.concat(chunks, ignore_index=True)
del chunks  # 释放内存

elapsed = time.time() - start_time
print(f"  读取完成! 共 {len(df):,} 行, {len(df.columns)} 列, 耗时 {elapsed:.1f}s")

# ============================================================
# 第二步: 数据清洗和准备
# ============================================================
print("\n[步骤2/6] 数据清洗和准备...")

# 提取年份 (Accper格式: 2008-12-31)
df['Year'] = df['Accper'].str[:4].astype(int)

# 只保留合并报表 (Typrep == 'A')
if 'Typrep' in df.columns:
    df_consolidated = df[df['Typrep'] == 'A'].copy()
    print(f"  合并报表数据: {len(df_consolidated):,} 行 (总数据 {len(df):,} 行)")
else:
    df_consolidated = df.copy()
    print(f"  无报表类型列, 使用全部数据")

# 对同一公司同一年份, 只保留一条 (取第一条, 因为已经是合并报表)
df_consolidated = df_consolidated.drop_duplicates(subset=['Stkcd', 'Year'], keep='first')

# 重命名列方便处理
col_map = {
    'B001101000': 'Revenue',        # 营业收入
    'B002000000': 'NetProfit',      # 净利润
    'B002000101': 'ParentProfit',   # 归母净利润
    'C001000000': 'OCF',            # 经营现金流
    'A001000000': 'TotalAssets',    # 总资产
    'A003000000': 'Equity',         # 所有者权益
    'A002000000': 'TotalLiab',      # 负债合计
}
df_consolidated = df_consolidated.rename(columns=col_map)

# 保留Stkcd为字符串, 去除前后空格
df_consolidated['Stkcd'] = df_consolidated['Stkcd'].astype(str).str.strip()

# 数值列转为float
num_cols = ['Revenue', 'NetProfit', 'ParentProfit', 'OCF', 'TotalAssets', 'Equity', 'TotalLiab']
for c in num_cols:
    if c in df_consolidated.columns:
        df_consolidated[c] = pd.to_numeric(df_consolidated[c], errors='coerce')

print(f"  唯一公司数: {df_consolidated['Stkcd'].nunique()}")
print(f"  年份范围: {df_consolidated['Year'].min()} - {df_consolidated['Year'].max()}")

# ============================================================
# 第三步: 定义危机年份和计算穿越指标
# ============================================================
print("\n[步骤3/6] 计算危机期间表现...")

CRISIS_YEARS = [2008, 2015, 2018, 2020]
CRISIS_PREV_YEARS = [y - 1 for y in CRISIS_YEARS]  # [2007, 2014, 2017, 2019]

# 创建年份-公司面板, 按公司和年份排序
panel = df_consolidated[['Stkcd', 'ShortName', 'Year', 'Indcd', 'Indnme',
                          'Revenue', 'NetProfit', 'ParentProfit', 'OCF',
                          'TotalAssets', 'Equity', 'TotalLiab']].copy()
panel = panel.sort_values(['Stkcd', 'Year'])

# 计算营收同比增速
panel['Revenue_lag1'] = panel.groupby('Stkcd')['Revenue'].shift(1)
panel['Revenue_Growth'] = (panel['Revenue'] - panel['Revenue_lag1']) / panel['Revenue_lag1'].abs()

# 计算净利润同比增速
panel['NetProfit_lag1'] = panel.groupby('Stkcd')['NetProfit'].shift(1)
panel['NetProfit_Growth'] = (panel['NetProfit'] - panel['NetProfit_lag1']) / panel['NetProfit_lag1'].abs()

# 对每个危机年份, 判断三个条件是否同时满足
# 条件: 营收同比正增长 & 净利润>0 & 经营现金流>0
results = []

for crisis_year in CRISIS_YEARS:
    crisis_data = panel[panel['Year'] == crisis_year].copy()
    # 判断条件
    crisis_data['Revenue_Growth_Pos'] = crisis_data['Revenue_Growth'] > 0
    crisis_data['NetProfit_Pos'] = crisis_data['NetProfit'] > 0
    crisis_data['OCF_Pos'] = crisis_data['OCF'] > 0
    # 三个条件同时满足
    crisis_data[f'Pass_{crisis_year}'] = (
        crisis_data['Revenue_Growth_Pos'] &
        crisis_data['NetProfit_Pos'] &
        crisis_data['OCF_Pos']
    )
    crisis_data[f'Revenue_Growth_{crisis_year}'] = crisis_data['Revenue_Growth']
    crisis_data[f'NetProfit_Growth_{crisis_year}'] = crisis_data['NetProfit_Growth']

    results.append(crisis_data[['Stkcd', 'ShortName', 'Indcd', 'Indnme',
                                 f'Pass_{crisis_year}',
                                 f'Revenue_Growth_{crisis_year}',
                                 f'NetProfit_Growth_{crisis_year}']].copy())

# 合并四次危机结果
from functools import reduce
merged = reduce(lambda left, right: pd.merge(left, right, on=['Stkcd', 'ShortName', 'Indcd', 'Indnme'], how='outer'), results)

# 计算穿越次数
pass_cols = [f'Pass_{y}' for y in CRISIS_YEARS]
merged['穿越次数'] = merged[pass_cols].sum(axis=1)

# 计算危机期间平均营收增长率
growth_cols = [f'Revenue_Growth_{y}' for y in CRISIS_YEARS]
merged['平均营收增长率_危机期'] = merged[growth_cols].mean(axis=1)

# 计算危机期间平均净利润增长率
np_growth_cols = [f'NetProfit_Growth_{y}' for y in CRISIS_YEARS]
merged['平均净利润增长率_危机期'] = merged[np_growth_cols].mean(axis=1)

print(f"  通过至少3次危机的公司数: {(merged['穿越次数'] >= 3).sum()}")

# ============================================================
# 第四步: 计算最新年份财务健康指标
# ============================================================
print("\n[步骤4/6] 计算最新年份(2024/2023)财务健康指标...")

# 优先取2024, 没有则取2023
for latest_year in [2024, 2023]:
    latest = panel[panel['Year'] == latest_year].copy()
    if len(latest) > 0:
        print(f"  使用 {latest_year} 年数据, 共 {len(latest):,} 家公司")
        break

# 计算财务指标
latest['ROE'] = latest['ParentProfit'] / latest['Equity']  # 归母净利润/所有者权益
latest['AssetLiabRatio'] = latest['TotalLiab'] / latest['TotalAssets']  # 资产负债率
latest['OCF_NI_Ratio'] = latest['OCF'] / latest['NetProfit']  # 经营现金流/净利润

latest_fin = latest[['Stkcd', 'ROE', 'AssetLiabRatio', 'OCF_NI_Ratio']].copy()
latest_fin = latest_fin.rename(columns={
    'ROE': '最新ROE',
    'AssetLiabRatio': '最新资产负债率',
    'OCF_NI_Ratio': '最新经营现金流比',
})

# ============================================================
# 第五步: 合并并筛选
# ============================================================
print("\n[步骤5/6] 合并盈余质量数据并筛选...")

# 筛选条件A: 穿越次数 >= 3
candidates = merged[merged['穿越次数'] >= 3].copy()
print(f"  条件A (穿越次数>=3): {len(candidates)} 家")

# 合并最新财务数据
candidates = candidates.merge(latest_fin, on='Stkcd', how='left')

# 筛选条件B: 最新ROE>10%, 资产负债率<60%, 经营现金流/净利润>0.5
mask_b = (
    (candidates['最新ROE'] > 0.10) &
    (candidates['最新资产负债率'] < 0.60) &
    (candidates['最新经营现金流比'] > 0.5)
)
candidates = candidates[mask_b].copy()
print(f"  条件B (ROE>10%, 负债率<60%, OCF/NI>0.5): {len(candidates)} 家")

# 读取盈余质量数据
SCREENING_PATH = 'E:/A股上市公司财务数据合集/screening_results.csv'
screening = pd.read_csv(SCREENING_PATH, encoding='utf-8-sig')
screening['Stkcd'] = screening['Stkcd'].astype(str).str.strip()

# 取每个公司最新年份的综合风险评分
screening_latest = screening.sort_values('Year', ascending=False).drop_duplicates(subset='Stkcd', keep='first')
screening_latest = screening_latest[['Stkcd', '综合风险评分', '风险等级']].copy()

# 合并风险评分
candidates = candidates.merge(screening_latest, on='Stkcd', how='left')

# 筛选条件C: 综合风险评分 < 40
mask_c = candidates['综合风险评分'] < 40
final = candidates[mask_c].copy()
print(f"  条件C (综合风险评分<40): {len(final)} 家")

# ============================================================
# 第六步: 整理输出
# ============================================================
print("\n[步骤6/6] 整理输出...")

# 按穿越次数和最新ROE排序
final = final.sort_values(['穿越次数', '最新ROE'], ascending=[False, False])

# 选择输出列
output_cols = [
    'Stkcd', 'ShortName', 'Indcd', 'Indnme',
    '穿越次数', '平均营收增长率_危机期', '平均净利润增长率_危机期',
    '最新ROE', '最新资产负债率', '最新经营现金流比',
    '综合风险评分', '风险等级',
]
output = final[output_cols].copy()

# 格式化百分比
output['平均营收增长率_危机期'] = output['平均营收增长率_危机期'].apply(lambda x: f"{x*100:.2f}%" if pd.notna(x) else "")
output['平均净利润增长率_危机期'] = output['平均净利润增长率_危机期'].apply(lambda x: f"{x*100:.2f}%" if pd.notna(x) else "")
output['最新ROE'] = output['最新ROE'].apply(lambda x: f"{x*100:.2f}%" if pd.notna(x) else "")
output['最新资产负债率'] = output['最新资产负债率'].apply(lambda x: f"{x*100:.2f}%" if pd.notna(x) else "")
output['最新经营现金流比'] = output['最新经营现金流比'].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "")

# 保存
OUTPUT_PATH = 'E:/A股上市公司财务数据合集/crisis_survivors.csv'
output.to_csv(OUTPUT_PATH, index=False, encoding='utf-8-sig')
print("  结果已保存至: {}".format(OUTPUT_PATH))
print("  共筛选出 {} 家危机穿越者公司".format(len(output)))

# ============================================================
# 终端打印Top 50
# ============================================================
print("\n" + "=" * 120)
print("TOP 50 金融危机穿越者公司")
print("=" * 120)

top50 = output.head(50).reset_index(drop=True)
top50.index = top50.index + 1
top50.index.name = '排名'

# 设置pandas显示选项
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)
pd.set_option('display.max_colwidth', 20)

print(top50.to_string())

print("\n" + "=" * 120)
print(f"筛选完成! 共 {len(output)} 家公司入选, 详见: {OUTPUT_PATH}")
print("=" * 120)

# 统计摘要
print("\n[统计摘要]")
print(f"  穿越次数分布:")
for n in range(4, 1, -1):
    count = (output['穿越次数'] == n).sum() if '穿越次数' in output.columns else 0
    # 重新读取原始数值版
    pass

# 用未格式化的数据做统计
final_stats = final.copy()
print(f"  4次全穿越: {(final_stats['穿越次数'] == 4).sum()} 家")
print(f"  3次穿越:   {(final_stats['穿越次数'] == 3).sum()} 家")
print(f"  平均ROE:   {final_stats['最新ROE'].mean()*100:.2f}%")
print(f"  平均资产负债率: {final_stats['最新资产负债率'].mean()*100:.2f}%")
print(f"  平均综合风险评分: {final_stats['综合风险评分'].mean():.2f}")

# 行业分布
if 'Indnme' in final_stats.columns:
    print(f"\n  行业分布 (Top 10):")
    ind_dist = final_stats['Indnme'].value_counts().head(10)
    for name, cnt in ind_dist.items():
        print(f"    {name}: {cnt} 家")
