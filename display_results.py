# -*- coding: utf-8 -*-
import pandas as pd
import sys
sys.stdout.reconfigure(encoding='utf-8')

SECTOR_MAP = {
    'A': '农林牧渔', 'B': '采矿业', 'C': '制造业', 'D': '电力热力燃气水',
    'E': '建筑业', 'F': '批发零售', 'G': '交运仓储', 'H': '住宿餐饮',
    'I': '信息软件', 'J': '金融业', 'K': '房地产业', 'L': '租赁商务',
    'M': '科研技术', 'N': '水利环境', 'O': '居民服务', 'P': '教育',
    'Q': '卫生', 'R': '文体娱乐', 'S': '综合'
}

df = pd.read_csv(r'E:\A股上市公司财务数据合集\crisis_resilience_ranking.csv', encoding='utf-8-sig')
df_detail = pd.read_csv(r'E:\A股上市公司财务数据合集\crisis_sector_analysis.csv', encoding='utf-8-sig')

print('=' * 90)
print('A股行业板块危机韧性排名')
print('=' * 90)
header = '{:>4}  {:>4}  {:<12}  {:>5}  {:>8}  {:>7}  {:>10}  {:>8}  {:>6}'.format(
    '排名', '代码', '板块', '穿越', '逆势占比%', '修复年', '营收变动%', 'ROE变动', '得分')
print(header)
print('-' * 90)
for _, row in df.iterrows():
    line = '{:>4}  {:>4}  {:<12}  {:>5}  {:>8.1f}  {:>7.1f}  {:>10.1f}  {:>8.1f}  {:>6.1f}'.format(
        int(row['rank']), row['sector_code'], SECTOR_MAP[row['sector_code']],
        int(row['cross_crisis_count']), row['avg_resistance_ratio_pct'],
        row['avg_recovery_years'], row['avg_revenue_growth_pct'],
        row['avg_roe_change_pp'], row['total_score'])
    print(line)

print()
print('=' * 90)
print('关键发现')
print('=' * 90)

print()
print('[韧性最强 TOP 3]')
for _, row in df.head(3).iterrows():
    print('  {}. {} (得分{}): 穿越{}/4次危机, 逆势占比{:.0f}%, 修复{:.1f}年, 平均营收变动{:+.1f}%'.format(
        int(row['rank']), SECTOR_MAP[row['sector_code']], row['total_score'],
        int(row['cross_crisis_count']), row['avg_resistance_ratio_pct'],
        row['avg_recovery_years'], row['avg_revenue_growth_pct']))

print()
print('[韧性最弱 BOTTOM 3]')
for _, row in df.tail(3).iterrows():
    print('  {}. {} (得分{}): 穿越{}/4次危机, 逆势占比{:.0f}%, 修复{:.1f}年, 平均营收变动{:+.1f}%'.format(
        int(row['rank']), SECTOR_MAP[row['sector_code']], row['total_score'],
        int(row['cross_crisis_count']), row['avg_resistance_ratio_pct'],
        row['avg_recovery_years'], row['avg_revenue_growth_pct']))

print()
print('[各危机中最抗跌/最受伤板块]')
crises = ['2008金融危机', '2015股灾', '2018去杠杆', '2020疫情']
for crisis_name in crises:
    cdf = df_detail[df_detail['crisis'] == crisis_name]
    best_idx = cdf['revenue_growth_pct'].idxmax()
    worst_idx = cdf['revenue_growth_pct'].idxmin()
    best = cdf.loc[best_idx]
    worst = cdf.loc[worst_idx]
    print('  {}:'.format(crisis_name))
    print('    最抗跌: {} (营收{:+.1f}%, ROE变动{:+.1f}pp)'.format(
        SECTOR_MAP[best['sector_code']], best['revenue_growth_pct'], best['roe_change_pp']))
    print('    最受伤: {} (营收{:+.1f}%, ROE变动{:+.1f}pp)'.format(
        SECTOR_MAP[worst['sector_code']], worst['revenue_growth_pct'], worst['roe_change_pp']))

print()
print('[各危机逆势公司占比最高的板块]')
for crisis_name in crises:
    cdf = df_detail[df_detail['crisis'] == crisis_name]
    best_idx = cdf['resistance_ratio_pct'].idxmax()
    best = cdf.loc[best_idx]
    print('  {}: {} ({:.1f}%公司收入正增长)'.format(
        crisis_name, SECTOR_MAP[best['sector_code']], best['resistance_ratio_pct']))

print()
print('=' * 90)
print('分析说明')
print('=' * 90)
print('综合评分 = 穿越次数(35%) + 逆势公司占比(25%) + 修复速度(20%) + 营收韧性(20%)')
print('穿越次数: 四次危机中板块整体营收正增长的次数')
print('逆势占比: 谷底年份中收入正增长的公司占板块公司总数的比例')
print('修复年数: 从谷底恢复到前高营收水平所需年数(越少越好)')
print()
print('输出文件:')
print('  E:/A股上市公司财务数据合集/crisis_sector_analysis.csv (76条记录: 19板块 x 4危机)')
print('  E:/A股上市公司财务数据合集/crisis_resilience_ranking.csv (19板块韧性排名)')
