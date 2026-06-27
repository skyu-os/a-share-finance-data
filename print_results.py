"""打印分析结果（解决终端编码问题）"""
import pandas as pd
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 读取板块数据
sector = pd.read_csv(r"E:\A股上市公司财务数据合集\crisis_during_sector.csv", encoding='utf-8-sig')
companies = pd.read_csv(r"E:\A股上市公司财务数据合集\crisis_during_companies.csv", encoding='utf-8-sig')

print("=" * 80)
print("A股金融危机期间逆势分析 — 结果汇总")
print("=" * 80)

# ============================================================
# 1. 板块层面：每场危机中逆势占比最高的板块
# ============================================================
CRISIS_NAMES = ['2008金融危机', '2015股灾', '2018去杠杆', '2020疫情']
SECTOR_NAMES = {
    'A': '农林牧渔', 'B': '采矿业', 'C': '制造业', 'D': '电力热力燃气水',
    'E': '建筑业', 'F': '批发零售', 'G': '交通运输仓储', 'H': '住宿餐饮',
    'I': '信息技术', 'J': '金融业', 'K': '房地产', 'L': '租赁商务',
    'M': '科研技术', 'N': '水利环境', 'O': '居民服务', 'P': '教育',
    'Q': '卫生社会', 'R': '文体娱乐', 'S': '综合'
}

print("\n" + "=" * 80)
print("一、板块层面：每场危机中逆势占比最高的板块（Top 10）")
print("=" * 80)

for crisis_name in CRISIS_NAMES:
    print(f"\n{'─' * 60}")
    print(f"【{crisis_name}】")
    print(f"{'─' * 60}")
    sub = sector[sector['crisis'] == crisis_name].sort_values('positive_ratio', ascending=False).head(10)
    print(f"{'板块':<8}{'板块名称':<12}{'公司数':>6}{'逆势占比':>10}{'平均营收增长':>12}{'中位营收增长':>12}{'平均净利增长':>12}")
    for _, row in sub.iterrows():
        sn = SECTOR_NAMES.get(row['sector'], row['sector'])
        print(f"{row['sector']:<8}{sn:<12}{int(row['company_count']):>6}"
              f"{row['positive_ratio']:>9.1%}"
              f"{row['avg_rev_growth']:>11.1%}"
              f"{row['median_rev_growth']:>11.1%}"
              f"{row['avg_np_growth']:>11.1%}")

# ============================================================
# 2. 板块逆势次数汇总
# ============================================================
print("\n" + "=" * 80)
print("二、板块逆势次数汇总（4场危机中有几场板块整体收入正增长）")
print("=" * 80)

sector_sum = sector.groupby('sector').agg(
    avg_positive_ratio=('positive_ratio', 'mean'),
    crisis_positive_count=('crisis_positive_count', 'first'),
).reset_index().sort_values('crisis_positive_count', ascending=False)

print(f"{'板块':<8}{'板块名称':<12}{'逆势场次':>8}{'平均逆势占比':>12}")
for _, row in sector_sum.iterrows():
    sn = SECTOR_NAMES.get(row['sector'], row['sector'])
    print(f"{row['sector']:<8}{sn:<12}{int(row['crisis_positive_count']):>8}"
          f"{row['avg_positive_ratio']:>11.1%}")

# ============================================================
# 3. 公司层面统计
# ============================================================
print("\n" + "=" * 80)
print("三、公司层面统计")
print("=" * 80)

all_resist = companies[companies['resist_count'] == 4]
three_resist = companies[companies['resist_count'] == 3]
all_quality = all_resist[all_resist['quality_filtered'] == True]
three_quality = three_resist[three_resist['quality_filtered'] == True]

print(f"4次全逆势公司: {len(all_resist)} 家")
print(f"3次逆势公司: {len(three_resist)} 家")
print(f"4次全逆势 + 2024年ROE>10% + 负债率<60%: {len(all_quality)} 家")
print(f"3次逆势 + 2024年ROE>10% + 负债率<60%: {len(three_quality)} 家")

# ============================================================
# 4. 4次全逆势公司清单
# ============================================================
print("\n" + "=" * 80)
print("四、4次全逆势公司清单（在全部4场危机中收入均正增长）")
print("=" * 80)

display_all = all_resist.sort_values('avg_rev_growth', ascending=False)
print(f"\n{'代码':<8}{'名称':<12}{'行业':<20}{'08增长':>10}{'15增长':>10}{'18增长':>10}{'20增长':>10}{'平均增长':>10}{'24ROE':>8}")
for _, row in display_all.iterrows():
    indnme = str(row.get('Indnme', ''))[:18]
    roe_str = f"{row['roe_2024']:.1%}" if pd.notna(row.get('roe_2024')) else 'N/A'
    r08 = f"{row.get('rev_growth_2008金融危机', 0):.1%}" if pd.notna(row.get('rev_growth_2008金融危机')) else 'N/A'
    r15 = f"{row.get('rev_growth_2015股灾', 0):.1%}" if pd.notna(row.get('rev_growth_2015股灾')) else 'N/A'
    r18 = f"{row.get('rev_growth_2018去杠杆', 0):.1%}" if pd.notna(row.get('rev_growth_2018去杠杆')) else 'N/A'
    r20 = f"{row.get('rev_growth_2020疫情', 0):.1%}" if pd.notna(row.get('rev_growth_2020疫情')) else 'N/A'
    avg = f"{row['avg_rev_growth']:.1%}" if pd.notna(row.get('avg_rev_growth')) else 'N/A'
    print(f"{row['Stkcd']:<8}{str(row.get('ShortName','')):<12}{indnme:<20}"
          f"{r08:>10}{r15:>10}{r18:>10}{r20:>10}{avg:>10}{roe_str:>8}")

# 优质公司
print(f"\n--- 其中2024年ROE>10%且负债率<60%的优质公司 ({len(all_quality)} 家) ---")
display_q = all_quality.sort_values('avg_rev_growth', ascending=False)
print(f"{'代码':<8}{'名称':<12}{'行业':<20}{'08增长':>10}{'15增长':>10}{'18增长':>10}{'20增长':>10}{'平均增长':>10}{'24ROE':>8}")
for _, row in display_q.iterrows():
    indnme = str(row.get('Indnme', ''))[:18]
    roe_str = f"{row['roe_2024']:.1%}" if pd.notna(row.get('roe_2024')) else 'N/A'
    r08 = f"{row.get('rev_growth_2008金融危机', 0):.1%}" if pd.notna(row.get('rev_growth_2008金融危机')) else 'N/A'
    r15 = f"{row.get('rev_growth_2015股灾', 0):.1%}" if pd.notna(row.get('rev_growth_2015股灾')) else 'N/A'
    r18 = f"{row.get('rev_growth_2018去杠杆', 0):.1%}" if pd.notna(row.get('rev_growth_2018去杠杆')) else 'N/A'
    r20 = f"{row.get('rev_growth_2020疫情', 0):.1%}" if pd.notna(row.get('rev_growth_2020疫情')) else 'N/A'
    avg = f"{row['avg_rev_growth']:.1%}" if pd.notna(row.get('avg_rev_growth')) else 'N/A'
    print(f"{row['Stkcd']:<8}{str(row.get('ShortName','')):<12}{indnme:<20}"
          f"{r08:>10}{r15:>10}{r18:>10}{r20:>10}{avg:>10}{roe_str:>8}")

# ============================================================
# 5. 3次逆势公司Top 30
# ============================================================
print("\n" + "=" * 80)
print("五、3次逆势公司Top 30（按平均营收增长率排序）")
print("=" * 80)

top30 = three_resist.sort_values('avg_rev_growth', ascending=False).head(30)
print(f"\n{'代码':<8}{'名称':<12}{'行业':<18}{'逆势危机':<30}{'平均增长':>10}{'24ROE':>8}{'24负债率':>8}")
for _, row in top30.iterrows():
    indnme = str(row.get('Indnme', ''))[:16]
    crises = str(row.get('resist_crises', ''))[:28]
    roe_str = f"{row['roe_2024']:.1%}" if pd.notna(row.get('roe_2024')) else 'N/A'
    lev_str = f"{row['leverage_2024']:.1%}" if pd.notna(row.get('leverage_2024')) else 'N/A'
    avg = f"{row['avg_rev_growth']:.1%}" if pd.notna(row.get('avg_rev_growth')) else 'N/A'
    print(f"{row['Stkcd']:<8}{str(row.get('ShortName','')):<12}{indnme:<18}{crises:<30}{avg:>10}{roe_str:>8}{lev_str:>8}")

# 3次逆势优质公司
print(f"\n--- 其中2024年ROE>10%且负债率<60%的优质公司 ({len(three_quality)} 家, 显示前30) ---")
top30q = three_quality.sort_values('avg_rev_growth', ascending=False).head(30)
print(f"{'代码':<8}{'名称':<12}{'行业':<18}{'逆势危机':<30}{'平均增长':>10}{'24ROE':>8}{'24负债率':>8}")
for _, row in top30q.iterrows():
    indnme = str(row.get('Indnme', ''))[:16]
    crises = str(row.get('resist_crises', ''))[:28]
    roe_str = f"{row['roe_2024']:.1%}" if pd.notna(row.get('roe_2024')) else 'N/A'
    lev_str = f"{row['leverage_2024']:.1%}" if pd.notna(row.get('leverage_2024')) else 'N/A'
    avg = f"{row['avg_rev_growth']:.1%}" if pd.notna(row.get('avg_rev_growth')) else 'N/A'
    print(f"{row['Stkcd']:<8}{str(row.get('ShortName','')):<12}{indnme:<18}{crises:<30}{avg:>10}{roe_str:>8}{lev_str:>8}")

print("\n" + "=" * 80)
print("分析完成！")
print("=" * 80)
