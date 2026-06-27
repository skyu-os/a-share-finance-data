# -*- coding: utf-8 -*-
"""
A股上市公司财务造假 / 盈余质量检测系统
基于 Beneish M-Score + 多维度红旗指标
优化版: 向量化计算 + 分年处理
"""

import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

DTA_PATH = 'E:/A股上市公司财务数据合集/上市公司财务年度数据合并（90-24）.dta'
OUTPUT_PATH = 'E:/A股上市公司财务数据合集/screening_results.csv'
CHUNKSIZE = 30000
MIN_YEAR = 2010
LAG_YEAR = MIN_YEAR - 1  # 需要加载前一年数据做滞后

# 核心列 (只保留需要的列以节省内存)
NEED_COLS = [
    'Stkcd', 'ShortName', 'Accper', 'IfCorrect', 'DeclareDate', 'Indcd', 'Indnme',
    # 资产负债表
    'A001000000', 'A001100000', 'A001101000', 'A001107000', 'A001109000',
    'A001110000', 'A001111000', 'A001112000', 'A001121000', 'A001123000',
    'A001125000', 'A001124000', 'A001200000', 'A001212000', 'A001218000',
    'A001220000', 'A001222000', 'A001205000', 'A001211000', 'A001202000',
    'A001203000', 'A001230000',
    'A002000000', 'A002100000', 'A002101000', 'A002108000', 'A002113000',
    'A002200000', 'A002201000', 'A002203000',
    'A003000000', 'A003101000', 'A003105000',
    # 利润表
    'B001100000', 'B001101000', 'B001201000', 'B001207000',
    'B001209000', 'B001210000', 'B001211000', 'B001216000',
    'B001212000', 'B001307000', 'B001302000', 'B001301000',
    'B001300000', 'B001400000', 'B001500000', 'B001000000',
    'B002100000', 'B002000000', 'B002000101',
    # 现金流量表
    'C001000000', 'C002000000', 'C003000000', 'C005000000',
    # 间接法现金流量
    'D000100000', 'D000102000', 'D000103000', 'D000104000', 'D000105000',
    'D000101000',
]


def safe_div(a, b, default=np.nan):
    """安全除法, 数组级别"""
    with np.errstate(divide='ignore', invalid='ignore'):
        result = np.where((b != 0) & (~np.isnan(b)) & (~np.isnan(a)), a / b, default)
    return result


def load_and_prep_data():
    """加载数据并按年份切割, 只保留需要的列"""
    print("第1步: 加载数据 (分块读取, 按年分组)...")
    reader = pd.read_stata(DTA_PATH, iterator=True, chunksize=CHUNKSIZE)

    yearly_data = {}  # {year: DataFrame}
    stock_names = {}  # {stkcd: name}
    total_rows = 0

    for chunk in reader:
        # 筛选年份
        chunk['Year'] = chunk['Accper'].apply(lambda x: int(str(x)[:4]) if pd.notna(x) else 0)
        chunk = chunk[chunk['Year'] >= LAG_YEAR].copy()

        if len(chunk) == 0:
            continue

        total_rows += len(chunk)

        # 收集股票名称
        for _, row in chunk.iterrows():
            stock_names[row['Stkcd']] = row['ShortName']

        # 按年份分组
        for year, group in chunk.groupby('Year'):
            if year not in yearly_data:
                yearly_data[year] = []
            yearly_data[year].append(group)

    reader.close()

    # 合并每年数据
    for year in yearly_data:
        yearly_data[year] = pd.concat(yearly_data[year], ignore_index=True)
        print(f"  年份 {year}: {len(yearly_data[year])} 条记录")

    print(f"  总计: {total_rows} 条记录, {len(yearly_data)} 个年份")
    return yearly_data, stock_names


def compute_mscore_vars_vectorized(df_curr, df_prev):
    """
    向量化计算M-Score的8个成分
    df_curr, df_prev 按 Stkcd 对齐
    """
    n = len(df_curr)
    # 初始化所有变量为NaN
    dsri = np.full(n, np.nan)
    gmi = np.full(n, np.nan)
    aqi = np.full(n, np.nan)
    sgi = np.full(n, np.nan)
    depi = np.full(n, np.nan)
    sgai = np.full(n, np.nan)
    lvgi = np.full(n, np.nan)
    tata = np.full(n, np.nan)

    curr_stkcds = df_curr['Stkcd'].values
    prev_stkcds = df_prev['Stkcd'].values

    # 构建prev索引
    prev_idx = {s: i for i, s in enumerate(prev_stkcds)}

    for i in range(n):
        stkcd = curr_stkcds[i]
        if stkcd not in prev_idx:
            continue
        j = prev_idx[stkcd]

        # 提取当期值
        recv_c = _get(df_curr, i, 'A001111000')
        sales_c = _get(df_curr, i, 'B001101000')
        cogs_c = _get(df_curr, i, 'B001201000')
        ca_c = _get(df_curr, i, 'A001100000')
        ppe_c = _get(df_curr, i, 'A001212000')
        ta_c = _get(df_curr, i, 'A001000000')
        dep_c = _get(df_curr, i, 'D000103000')
        sga_c = (_get(df_curr, i, 'B001209000') or 0) + (_get(df_curr, i, 'B001210000') or 0)
        debt_c = _get(df_curr, i, 'A002000000')
        ni_c = _get(df_curr, i, 'B002000000')
        ocf_c = _get(df_curr, i, 'C001000000') or _get(df_curr, i, 'D000100000') or 0

        # 提取上期值
        recv_p = _get(df_prev, j, 'A001111000')
        sales_p = _get(df_prev, j, 'B001101000')
        cogs_p = _get(df_prev, j, 'B001201000')
        ca_p = _get(df_prev, j, 'A001100000')
        ppe_p = _get(df_prev, j, 'A001212000')
        ta_p = _get(df_prev, j, 'A001000000')
        dep_p = _get(df_prev, j, 'D000103000')
        sga_p = (_get(df_prev, j, 'B001209000') or 0) + (_get(df_prev, j, 'B001210000') or 0)
        debt_p = _get(df_prev, j, 'A002000000')

        # --- DSRI: 应收账款/收入比变动 ---
        if sales_c and sales_c != 0 and sales_p and sales_p != 0:
            r1 = recv_c / sales_c if recv_c else 0
            r0 = recv_p / sales_p if recv_p else 0
            if r0 != 0:
                dsri[i] = r1 / r0

        # --- GMI: 毛利率指数 ---
        if sales_c and sales_c != 0 and sales_p and sales_p != 0:
            gm_c = (sales_c - (cogs_c or 0)) / sales_c
            gm_p = (sales_p - (cogs_p or 0)) / sales_p
            if gm_c != 0:
                gmi[i] = gm_p / gm_c  # 反转: 毛利率恶化时GMI>1

        # --- AQI: 资产质量指数 ---
        if ta_c and ta_c != 0 and ta_p and ta_p != 0:
            cfa_c = (ca_c or 0) + (ppe_c or 0)
            cfa_p = (ca_p or 0) + (ppe_p or 0)
            non_cfa_c = 1 - cfa_c / ta_c
            non_cfa_p = 1 - cfa_p / ta_p
            if non_cfa_p != 0:
                aqi[i] = non_cfa_c / non_cfa_p

        # --- SGI: 收入增长率 ---
        if sales_p and sales_p != 0:
            sgi[i] = (sales_c or 0) / sales_p

        # --- DEPI: 折旧率指数 ---
        if ppe_c is not None and ppe_p is not None:
            dr_c = (dep_c or 0) / ((dep_c or 0) + ppe_c) if ((dep_c or 0) + ppe_c) != 0 else np.nan
            dr_p = (dep_p or 0) / ((dep_p or 0) + ppe_p) if ((dep_p or 0) + ppe_p) != 0 else np.nan
            if dr_c and dr_c != 0:
                depi[i] = dr_p / dr_c

        # --- SGAI: 销售管理费用指数 ---
        if sales_c and sales_c != 0 and sales_p and sales_p != 0:
            sr_c = sga_c / sales_c
            sr_p = sga_p / sales_p
            if sr_p != 0:
                sgai[i] = sr_c / sr_p

        # --- LVGI: 杠杆指数 ---
        if ta_c and ta_c != 0 and ta_p and ta_p != 0:
            lev_c = (debt_c or 0) / ta_c
            lev_p = (debt_p or 0) / ta_p
            if lev_p != 0:
                lvgi[i] = lev_c / lev_p

        # --- TATA: 应计/总资产 ---
        if ta_c and ta_c != 0:
            tata[i] = ((ni_c or 0) - ocf_c) / ta_c

    return dsri, gmi, aqi, sgi, depi, sgai, lvgi, tata


def _get(df, idx, col):
    """安全从DataFrame获取值"""
    if col not in df.columns:
        return None
    val = df[col].iloc[idx]
    if pd.isna(val):
        return None
    return val


def compute_mscore(dsri, gmi, aqi, sgi, depi, sgai, lvgi, tata):
    """计算Beneish 8变量 M-Score"""
    mscore = -4.84 + 0.920*dsri + 0.528*gmi + 0.404*aqi + 0.892*sgi \
             + 0.115*depi - 0.172*sgai + 4.679*tata - 0.327*lvgi
    return mscore


def compute_red_flags_vectorized(df_curr, df_prev):
    """向量化计算额外红旗指标"""
    n = len(df_curr)
    flags = {}

    prev_idx = {s: i for i, s in enumerate(df_prev['Stkcd'].values)}

    for key in ['应计异象_TA', 'OCF_NI比', '收入应收偏离度', '毛利率变动',
                '存货收入比变动', '商誉占比', '其他应收款占比',
                '投资收益利润占比', '杠杆变动']:
        flags[key] = np.full(n, np.nan)

    for i in range(n):
        stkcd = df_curr['Stkcd'].iloc[i]

        # Current values
        ni = _get(df_curr, i, 'B002000000') or 0
        ocf = _get(df_curr, i, 'C001000000') or _get(df_curr, i, 'D000100000') or 0
        ta = _get(df_curr, i, 'A001000000') or 1
        sales_c = _get(df_curr, i, 'B001101000') or 0
        cogs_c = _get(df_curr, i, 'B001201000') or 0
        recv_c = _get(df_curr, i, 'A001111000') or 0
        inv_c = _get(df_curr, i, 'A001123000') or 0
        gw_c = _get(df_curr, i, 'A001220000') or 0
        other_recv_c = _get(df_curr, i, 'A001121000') or 0
        invest_inc = _get(df_curr, i, 'B001302000') or 0
        profit_total = abs(_get(df_curr, i, 'B001000000') or 0)
        debt_c = _get(df_curr, i, 'A002000000') or 0

        # 应计异象
        flags['应计异象_TA'][i] = (ni - ocf) / ta if ta != 0 else np.nan

        # OCF/NI
        flags['OCF_NI比'][i] = ocf / ni if ni != 0 else np.nan

        # 商誉占比
        flags['商誉占比'][i] = gw_c / ta if ta != 0 else np.nan

        # 其他应收款占比
        flags['其他应收款占比'][i] = other_recv_c / ta if ta != 0 else np.nan

        # 投资收益/利润
        flags['投资收益利润占比'][i] = invest_inc / profit_total if profit_total != 0 else np.nan

        # 杠杆变动
        flags['杠杆变动'][i] = debt_c / ta if ta != 0 else np.nan

        if stkcd not in prev_idx:
            continue
        j = prev_idx[stkcd]

        sales_p = _get(df_prev, j, 'B001101000') or 0
        cogs_p = _get(df_prev, j, 'B001201000') or 0
        recv_p = _get(df_prev, j, 'A001111000') or 0
        inv_p = _get(df_prev, j, 'A001123000') or 0
        ta_p = _get(df_prev, j, 'A001000000') or 1
        debt_p = _get(df_prev, j, 'A002000000') or 0

        # 收入应收偏离度
        rev_g = (sales_c - sales_p) / abs(sales_p) if sales_p != 0 else 0
        recv_g = (recv_c - recv_p) / abs(recv_p) if recv_p != 0 else 0
        flags['收入应收偏离度'][i] = rev_g - recv_g

        # 毛利率变动
        if sales_c != 0 and sales_p != 0:
            gm_c = (sales_c - cogs_c) / sales_c
            gm_p = (sales_p - cogs_p) / sales_p
            flags['毛利率变动'][i] = gm_c - gm_p

        # 存货收入比变动
        if sales_c != 0 and sales_p != 0:
            isr_c = inv_c / sales_c
            isr_p = inv_p / sales_p
            flags['存货收入比变动'][i] = isr_c - isr_p

        # 杠杆变动 (完整)
        if ta != 0 and ta_p != 0:
            lev_c = debt_c / ta
            lev_p = debt_p / ta_p
            flags['杠杆变动'][i] = lev_c - lev_p

    return flags


def compute_composite_score(mscore_arr, flags, if_correct_arr):
    """计算综合评分"""
    n = len(mscore_arr)
    scores = np.zeros(n)

    # M-Score (0-30)
    for i in range(n):
        m = mscore_arr[i]
        if not np.isnan(m):
            if m > -1.78:
                scores[i] += min(30, max(0, (m + 4.84) / 6.62 * 30))

    # 各红旗指标
    red_flag_config = {
        '应计异象_TA': (0.10, 8, 'positive'),       # >0.10 危险
        'OCF_NI比': (0.5, 10, 'negative'),          # <0.5 危险
        '收入应收偏离度': (0.20, 8, 'positive'),
        '毛利率变动': (0.15, 6, 'positive'),        # 不寻常的毛利率跳升
        '存货收入比变动': (0.10, 6, 'positive'),
        '商誉占比': (0.15, 8, 'positive'),
        '其他应收款占比': (0.05, 6, 'positive'),
        '投资收益利润占比': (0.50, 6, 'positive'),
        '杠杆变动': (0.10, 4, 'positive'),
    }

    for key, (threshold, weight, direction) in red_flag_config.items():
        if key in flags:
            vals = flags[key]
            for i in range(n):
                val = vals[i]
                if np.isnan(val):
                    continue
                if direction == 'positive':
                    if val > threshold:
                        scores[i] += weight * min(1.0, (val - threshold) / max(abs(threshold), 0.01))
                else:  # negative
                    if val < threshold:
                        scores[i] += weight * min(1.0, (threshold - val) / max(abs(threshold), 0.01))

    # 历史重述加分
    for i in range(n):
        if not np.isnan(if_correct_arr[i]) and if_correct_arr[i] > 0:
            scores[i] += 10

    return np.clip(scores, 0, 100)


def classify_risk(scores):
    """分类"""
    result = np.full(len(scores), '未知', dtype=object)
    for i, s in enumerate(scores):
        if np.isnan(s):
            result[i] = '无数据'
        elif s >= 70:
            result[i] = '极高风险'
        elif s >= 55:
            result[i] = '高风险'
        elif s >= 40:
            result[i] = '中等风险'
        elif s >= 25:
            result[i] = '关注'
        else:
            result[i] = '低风险'
    return result


def main():
    print("=" * 70)
    print("    A股上市公司财务造假 / 盈余质量检测系统")
    print("    Beneish M-Score + 多维度红旗指标")
    print("=" * 70)

    # 加载数据
    yearly_data, stock_names = load_and_prep_data()
    years = sorted(yearly_data.keys())

    all_results = []

    # 逐年计算 (从 MIN_YEAR 开始, 需要上年数据)
    calc_years = [y for y in years if y >= MIN_YEAR]
    print(f"\n第2步: 逐年计算 M-Score 及红旗指标 ({calc_years[0]}-{calc_years[-1]})...")
    for i, year in enumerate(calc_years):
        df_curr = yearly_data[year]
        df_prev = yearly_data.get(year - 1, None)

        if df_prev is None:
            print(f"  {year}: 无上年数据, 跳过")
            continue

        # 计算M-Score成分
        dsri, gmi, aqi, sgi, depi, sgai, lvgi, tata = \
            compute_mscore_vars_vectorized(df_curr, df_prev)

        # 计算M-Score
        mscore = compute_mscore(dsri, gmi, aqi, sgi, depi, sgai, lvgi, tata)

        # 计算红旗指标
        flags = compute_red_flags_vectorized(df_curr, df_prev)

        # 计算综合评分
        if_correct = df_curr['IfCorrect'].fillna(0).values if 'IfCorrect' in df_curr.columns else np.zeros(len(df_curr))
        composite = compute_composite_score(mscore, flags, if_correct)
        risk_levels = classify_risk(composite)

        # 构建结果DataFrame
        result = pd.DataFrame({
            'Stkcd': df_curr['Stkcd'].values,
            'ShortName': df_curr['ShortName'].values if 'ShortName' in df_curr.columns else '',
            'Year': year,
            'Accper': df_curr['Accper'].values,
            'Indcd': df_curr['Indcd'].values if 'Indcd' in df_curr.columns else '',
            'Indnme': df_curr['Indnme'].values if 'Indnme' in df_curr.columns else '',
            'IfCorrect': if_correct,
            'M_Score': mscore,
            'DSRI': dsri, 'GMI': gmi, 'AQI': aqi, 'SGI': sgi,
            'DEPI': depi, 'SGAI': sgai, 'LVGI': lvgi, 'TATA': tata,
            '应计异象_TA': flags.get('应计异象_TA', np.nan),
            'OCF_NI比': flags.get('OCF_NI比', np.nan),
            '收入应收偏离度': flags.get('收入应收偏离度', np.nan),
            '毛利率变动': flags.get('毛利率变动', np.nan),
            '存货收入比变动': flags.get('存货收入比变动', np.nan),
            '商誉占比': flags.get('商誉占比', np.nan),
            '其他应收款占比': flags.get('其他应收款占比', np.nan),
            '投资收益利润占比': flags.get('投资收益利润占比', np.nan),
            '杠杆变动': flags.get('杠杆变动', np.nan),
            '营业收入': df_curr['B001101000'].values if 'B001101000' in df_curr.columns else np.nan,
            '净利润': df_curr['B002000000'].values if 'B002000000' in df_curr.columns else np.nan,
            '总资产': df_curr['A001000000'].values if 'A001000000' in df_curr.columns else np.nan,
            '综合风险评分': composite,
            '风险等级': risk_levels,
        })

        risky = result[result['风险等级'].isin(['极高风险', '高风险'])]
        print(f"  {year}: {len(result)} 条, 高风险 {len(risky)} 条, "
              f"M-Score>-1.78: {(mscore > -1.78).sum() if not np.all(np.isnan(mscore)) else 0}")

        all_results.append(result)

    # 合并
    print("\n第3步: 合并所有年份结果...")
    full_results = pd.concat(all_results, ignore_index=True)

    # 删除M_Score为NaN的行
    full_results = full_results[full_results['M_Score'].notna()].copy()
    print(f"有效记录: {len(full_results)} 条")

    # 保存
    print(f"\n第4步: 保存到 {OUTPUT_PATH}...")
    full_results.to_csv(OUTPUT_PATH, index=False, encoding='utf-8-sig')
    print("保存完成!")

    # === 概要分析 ===
    print("\n" + "=" * 70)
    print("风险等级分布:")
    print("=" * 70)
    risk_dist = full_results['风险等级'].value_counts()
    for level in ['极高风险', '高风险', '中等风险', '关注', '低风险']:
        count = risk_dist.get(level, 0)
        pct = count / len(full_results) * 100
        bar = '█' * int(pct / 2)
        print(f"  {level}: {count:5d} ({pct:5.1f}%) {bar}")

    print(f"\nM-Score 统计:")
    print(f"  均值: {full_results['M_Score'].mean():.3f}")
    print(f"  中位数: {full_results['M_Score'].median():.3f}")
    print(f"  标准差: {full_results['M_Score'].std():.3f}")
    print(f"  > -1.78 (Beneish阈值): {(full_results['M_Score'] > -1.78).sum()} ({(full_results['M_Score'] > -1.78).sum()/len(full_results)*100:.1f}%)")
    print(f"  > -2.22 (保守阈值): {(full_results['M_Score'] > -2.22).sum()} ({(full_results['M_Score'] > -2.22).sum()/len(full_results)*100:.1f}%)")

    print(f"\n历史财务重述统计:")
    restated = full_results[full_results['IfCorrect'] > 0]
    print(f"  发生重述的记录: {len(restated)} ({len(restated)/len(full_results)*100:.1f}%)")
    if len(restated) > 0:
        print(f"  重述记录中高风险占比: {(restated['风险等级'].isin(['极高风险','高风险'])).sum()}")

    # === Top 30 最高风险公司 ===
    print("\n" + "=" * 70)
    print("Top 30 高风险公司 (按综合风险评分排序):")
    print("=" * 70)
    top30 = full_results.nlargest(30, '综合风险评分')
    print(f"{'代码':<8s} {'简称':<12s} {'年份':<6s} {'行业':<20s} {'M-Score':<8s} {'评分':<5s} {'等级'}")
    print("-" * 70)
    for _, row in top30.iterrows():
        stkcd = str(row['Stkcd'])
        name = str(row.get('ShortName', ''))[:12]
        year = str(row['Year'])
        ind = str(row.get('Indnme', ''))[:20]
        ms = row['M_Score']
        score = row['综合风险评分']
        level = row['风险等级']
        print(f"{stkcd:<8s} {name:<12s} {year:<6s} {ind:<20s} {ms:<8.2f} {score:<5.0f} {level}")

    return full_results


if __name__ == '__main__':
    results = main()
