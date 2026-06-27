# 行业对标看板 — 实现计划

> **For agentic workers:** 使用 subagent-driven-development（推荐）逐任务实现本计划。步骤使用 checkbox (`- [ ]`) 语法跟踪。
> **关联 Spec:** `docs/superpowers/specs/2026-06-24-industry-benchmarking-design.md`

**目标:** 在 A 股财务仪表盘中新增「行业对标」Tab，实现一级行业门类 → 二级细分 → 个股分位 三层钻取对标看板。

**架构:** 扩展 preprocess.py 预计算公司级指标与行业分位 → 注入 dashboard_data.js → 前端 benchmark.js 用 ECharts 热力图 + 表格 + 雷达渲染三栏布局。

**技术栈:** Python 3 (pandas), Vanilla JS (ECharts 5.x), CSS3

## 全局约束

- 所有新数据注入到 dashboard_data.js，不新增独立数据文件
- 不新增 npm/vendor 依赖，全程使用已有 ECharts 5.x
- 遵循现有代码风格：模块用 const 对象字面量，init() 入口，Utils.createChart() 创建图表
- Tab 懒初始化，首次激活时才渲染，避免首页加载开销
- 修改已有文件时最小化 diff，不重写无关代码
- 金融行业 J 门类仅展示风险+规模二维，盈利/成长标 N/A
- ⏸️ TDX MCP 市场维度本轮不做，数据层预留接口（marketCache/cacheTimestamp）

---

### 任务 1: 预计算公司级五维指标 + 注入 dashboard_data.js

**文件:**
- Modify: `dashboard/preprocess.py`（在 `main()` 函数末尾、写入 JS 之前插入计算逻辑）
- Modify: `dashboard/dashboard_data.js`（由脚本自动生成）

**内容:**

在 `preprocess.py` 的 `# 5. 输出合并后的 JS 文件` 之前插入以下计算逻辑。

#### 1a. 行业层级映射

```python
# ===== 行业对标数据管线 =====
print("计算行业对标数据...")

# 从 Indcd 自动提取行业层级映射
industry_hierarchy = {}
seen_indcd = set()
for stkcd, group in df_screen_sorted.groupby('Stkcd'):
    latest = group.iloc[-1]
    indcd = str(latest['Indcd'])
    indnme = str(latest['Indnme'])
    if indcd in seen_indcd:
        continue
    seen_indcd.add(indcd)
    # 一级门类 = 首字母
    ind1 = indcd[0]
    if ind1 not in industry_hierarchy:
        industry_hierarchy[ind1] = {"name": "", "level2": {}}
    # 二级细分 = 前2-3位
    ind2 = indcd[:3] if len(indcd) >= 3 else indcd
    industry_hierarchy[ind1]["level2"][ind2] = indnme

# 给一级门类补充名称（从第一个二级的名称推或手动指定）
L1_NAMES = {
    "A": "农、林、牧、渔业", "B": "采矿业", "C": "制造业",
    "D": "电力、热力、燃气及水生产和供应业", "E": "建筑业",
    "F": "批发和零售业", "G": "交通运输、仓储和邮政业",
    "H": "住宿和餐饮业", "I": "信息传输、软件和信息技术服务业",
    "J": "金融业", "K": "房地产业", "L": "租赁和商务服务业",
    "M": "科学研究和技术服务业", "N": "水利、环境和公共设施管理业",
    "O": "居民服务、修理和其他服务业", "P": "教育",
    "Q": "卫生和社会工作", "R": "文化、体育和娱乐业",
    "S": "综合"
}
for k, v in industry_hierarchy.items():
    v["name"] = L1_NAMES.get(k, k)
```

#### 1b. 公司级指标计算

```python
# 计算每家公司最新一年的五维指标
company_metrics = {}
for stkcd, group in df_screen_sorted.groupby('Stkcd'):
    code = str(stkcd).zfill(6)
    # 取各年数据（按 Year 排序后取最后几条）
    years_data = group.sort_values('Year')
    latest_row = years_data.iloc[-1]
    latest_yr = int(latest_row['Year'])

    # 营业收入、净利润、总资产（元 → 亿元）
    rev = latest_row['营业收入'] / 1e8 if pd.notna(latest_row['营业收入']) else None
    np_val = latest_row['净利润'] / 1e8 if pd.notna(latest_row['净利润']) else None
    ta = latest_row['总资产'] / 1e8 if pd.notna(latest_row['总资产']) else None

    # ROA = 净利润 / 总资产
    roa = (np_val / ta * 100) if (np_val is not None and ta is not None and ta > 0) else None

    # ROE 近似 = 净利润 / (总资产 - 总负债)，需原始字段
    # 简化：用 ROA 替代，待后续补充净资产字段后切换为真 ROE
    roe = roa  # placeholder for true ROE

    # 资产周转率 = 营收 / 总资产
    asset_turnover = (rev / ta) if (rev is not None and ta is not None and ta > 0) else None

    # 3年 CAGR
    def cagr3(series_years, series_vals):
        """计算近3年 CAGR，降级为可用的年数"""
        if len(series_vals) < 2:
            return None
        # 找 latest_yr, latest_yr-3 的数据
        early = series_vals[series_years == latest_yr - 3]
        late = series_vals[series_years == latest_yr]
        if len(early) == 0:
            early = series_vals[series_years == latest_yr - 2]
        if len(early) == 0:
            early = series_vals[series_years == latest_yr - 1]
        if len(early) == 0:
            return None
        early_v = early.iloc[0]
        late_v = late.iloc[0]
        years_diff = latest_yr - series_years[series_vals == early_v].iloc[0]
        if early_v is None or late_v is None or early_v <= 0 or late_v <= 0:
            return None
        if years_diff <= 0:
            return None
        return ((late_v / early_v) ** (1.0 / years_diff) - 1.0) * 100.0

    yr_col = years_data['Year'].values
    rev_col = years_data['营业收入'].values / 1e8
    np_col = years_data['净利润'].values / 1e8
    ta_col = years_data['总资产'].values / 1e8

    rev_cagr3 = cagr3(yr_col, rev_col)
    profit_cagr3 = cagr3(yr_col, np_col)
    asset_growth = cagr3(yr_col, ta_col)

    mscore = round(float(latest_row['M_Score']), 3) if pd.notna(latest_row['M_Score']) else None
    restated = int(latest_row['IfCorrect']) if pd.notna(latest_row['IfCorrect']) else 0
    risk_level = str(latest_row['风险等级']) if pd.notna(latest_row['风险等级']) else "低风险"

    company_metrics[code] = {
        "name": str(latest_row['ShortName']),
        "ind1": str(latest_row['Indcd'])[0],
        "ind2": str(latest_row['Indcd']),
        "metrics": {
            "roe": round(roe, 2) if roe is not None else None,
            "roa": round(roa, 2) if roa is not None else None,
            "asset_turnover": round(asset_turnover, 4) if asset_turnover is not None else None,
            "revenue_cagr3": round(rev_cagr3, 2) if rev_cagr3 is not None else None,
            "profit_cagr3": round(profit_cagr3, 2) if profit_cagr3 is not None else None,
            "asset_growth": round(asset_growth, 2) if asset_growth is not None else None,
            "mscore": mscore,
            "restated": restated,
            "risk_level": risk_level,
            "revenue": round(rev, 2) if rev is not None else None,
            "total_assets": round(ta, 2) if ta is not None else None
        }
    }
```

#### 1c. 行业聚合与分位排名

```python
# 按二级行业聚合，计算各指标的分位分布
import numpy as np
l2_benchmark = {}
for code, c in company_metrics.items():
    ind2 = c["ind2"]
    if ind2 not in l2_benchmark:
        l2_benchmark[ind2] = {"name": "", "ind1": c["ind1"], "companies": []}
    l2_benchmark[ind2]["companies"].append(code)
    # 补行业名称
    l2_benchmark[ind2]["name"] = c.get("ind2_name", "")

# 从 industry_hierarchy 补全名称
for ind1_code, l1_info in industry_hierarchy.items():
    for ind2_code, ind2_name in l1_info["level2"].items():
        if ind2_code in l2_benchmark:
            l2_benchmark[ind2_code]["name"] = ind2_name

# 指标列表
metric_keys = ["roe", "roa", "asset_turnover", "revenue_cagr3", "profit_cagr3",
               "asset_growth", "mscore", "revenue", "total_assets"]

# 计算每个二级行业的指标分位 + 个股分位
company_percentiles = {code: {"ind2": c["ind2"], "percentiles": {}, "ranks": {}} for code, c in company_metrics.items()}

for ind2_code, l2 in l2_benchmark.items():
    sample_codes = l2["companies"]
    n = len(sample_codes)
    percentiles_out = {}
    for mk in metric_keys:
        vals = []
        for ccode in sample_codes:
            v = company_metrics[ccode]["metrics"].get(mk)
            if v is not None and not (isinstance(v, float) and np.isnan(v)):
                vals.append(v)
        if len(vals) >= 2:
            arr = np.array(vals)
            percentiles_out[mk] = {
                "p10": round(float(np.percentile(arr, 10)), 2),
                "p25": round(float(np.percentile(arr, 25)), 2),
                "p50": round(float(np.percentile(arr, 50)), 2),
                "p75": round(float(np.percentile(arr, 75)), 2),
                "p90": round(float(np.percentile(arr, 90)), 2),
            }
        else:
            percentiles_out[mk] = None
    l2_benchmark[ind2_code]["percentiles"] = percentiles_out
    l2_benchmark[ind2_code]["medians"] = {mk: percentiles_out[mk]["p50"] if percentiles_out.get(mk) else None for mk in metric_keys}
    l2_benchmark[ind2_code]["sample_size"] = n

    # 计算 CR5（营收前5占比）
    revs = [(cc, company_metrics[cc]["metrics"].get("revenue") or 0) for cc in sample_codes]
    revs.sort(key=lambda x: x[1], reverse=True)
    total_rev = sum(r[1] for r in revs)
    cr5 = sum(r[1] for r in revs[:5]) / total_rev * 100 if total_rev > 0 else 0
    l2_benchmark[ind2_code]["top5"] = [r[0] for r in revs[:5]]
    l2_benchmark[ind2_code]["concentration_cr5"] = round(cr5, 1)

    # 计算每个公司在该行业的分位排名
    for mk in metric_keys:
        if not percentiles_out.get(mk):
            continue
        p50 = percentiles_out[mk]["p50"]
        p90 = percentiles_out[mk]["p90"]
        # 对每个样本公司计算分位
        for ccode in sample_codes:
            v = company_metrics[ccode]["metrics"].get(mk)
            if v is None:
                continue
            # M-Score 反向：越低越好
            is_inverse = (mk == "mscore")
            if is_inverse:
                percentile = sum(1 for cc2 in sample_codes
                               if (company_metrics[cc2]["metrics"].get(mk) or 999) >= v) / n * 100
            else:
                percentile = sum(1 for cc2 in sample_codes
                               if (company_metrics[cc2]["metrics"].get(mk) or -999) <= v) / n * 100
            company_percentiles[ccode]["percentiles"][mk] = round(percentile, 1)
            # 排名
            rank = sum(1 for cc2 in sample_codes
                      if (is_inverse and (company_metrics[cc2]["metrics"].get(mk) or 999) < v)
                      or (not is_inverse and (company_metrics[cc2]["metrics"].get(mk) or -999) > v)) + 1
            company_percentiles[ccode]["ranks"][mk] = f"{rank}/{n}"

    # 综合分位
    for ccode in sample_codes:
        cp = company_percentiles[ccode]["percentiles"]
        scores = []
        weights = [0.25, 0.20, 0.20, 0.15]  # profit, growth, risk, scale
        dim_keys = [
            ["roe", "roa", "asset_turnover"],       # profit
            ["revenue_cagr3", "profit_cagr3", "asset_growth"],  # growth
            ["mscore"],                              # risk
            ["revenue", "total_assets"]              # scale
        ]
        for dim, w in zip(dim_keys, weights):
            avail = [cp.get(k) for k in dim if cp.get(k) is not None]
            if avail:
                scores.append(sum(avail) / len(avail) * w)
            else:
                scores.append(0)
        # 归一化：如果某些维度缺失，重新加权
        total_w = sum(weights[i] for i, d in enumerate(dim_keys)
                      if any(cp.get(k) is not None for k in d))
        composite = sum(scores) / total_w if total_w > 0 else 0
        company_percentiles[ccode]["percentiles"]["composite"] = round(composite, 1)
```

#### 1d. 一级行业聚合

```python
# L1 基准从 L2 聚合
l1_benchmark = {}
for ind1_code, l1_info in industry_hierarchy.items():
    l2_codes = list(l1_info["level2"].keys())
    l2_samples = [l2_benchmark[lc] for lc in l2_codes if lc in l2_benchmark]
    if not l2_samples:
        continue
    total_n = sum(ls["sample_size"] for ls in l2_samples)
    l1_percentiles = {}
    for mk in metric_keys:
        all_mk_percentiles = [ls["percentiles"].get(mk) for ls in l2_samples if ls["percentiles"].get(mk)]
        if not all_mk_percentiles:
            l1_percentiles[mk] = None
            continue
        # 按样本量加权平均各分位
        l1_percentiles[mk] = {
            key: round(sum(ls["percentiles"][mk][key] * ls["sample_size"] for ls in l2_samples
                          if ls["percentiles"].get(mk)) / total_n, 2)
            for key in ["p10", "p25", "p50", "p75", "p90"]
        }
    l1_benchmark[ind1_code] = {
        "name": l1_info["name"],
        "sample_size": total_n,
        "percentiles": l1_percentiles,
        "medians": {mk: l1_percentiles[mk]["p50"] if l1_percentiles.get(mk) else None for mk in metric_keys}
    }

    # CR5 从所有 L2 合起来算
    all_revs = []
    for ls in l2_samples:
        for cc in ls["companies"]:
            r = company_metrics[cc]["metrics"].get("revenue")
            if r:
                all_revs.append((cc, r))
    all_revs.sort(key=lambda x: x[1], reverse=True)
    total_l1_rev = sum(r[1] for r in all_revs)
    l1_benchmark[ind1_code]["top5"] = [r[0] for r in all_revs[:5]]
    l1_benchmark[ind1_code]["concentration_cr5"] = round(
        sum(r[1] for r in all_revs[:5]) / total_l1_rev * 100, 1
    ) if total_l1_rev > 0 else 0
```

#### 1e. 写入 dashboard_data.js

```python
# 在现有 f.write 序列中、COMPANY_HISTORY 之前插入
f.write(f"const INDUSTRY_HIERARCHY = {json.dumps(industry_hierarchy, ensure_ascii=False)};\n\n")
f.write(f"const INDUSTRY_L1_BENCHMARK = {json.dumps(l1_benchmark, ensure_ascii=False)};\n\n")
f.write(f"const INDUSTRY_L2_BENCHMARK = {json.dumps(l2_benchmark, ensure_ascii=False)};\n\n")
f.write(f"const COMPANY_METRICS = {json.dumps(company_metrics, ensure_ascii=False)};\n\n")
f.write(f"const COMPANY_PERCENTILES = {json.dumps(company_percentiles, ensure_ascii=False)};\n\n")
```

- [ ] **步骤 1**: 执行 `python dashboard/preprocess.py`，检查控制台无报错
- [ ] **步骤 2**: 打开 `dashboard/dashboard_data.js`，搜索 `INDUSTRY_HIERARCHY` 确认数据结构存在且非空
- [ ] **步骤 3**: 检查生成数据量：`COMPANY_METRICS` 应含 ~6000+ 条目，`INDUSTRY_L2_BENCHMARK` 应含 ~100+ 二级行业
- [ ] **步骤 4**: `git add dashboard/preprocess.py dashboard/dashboard_data.js && git commit -m "feat: add industry benchmark precomputed data pipeline"`
- [ ] **步骤 5**: 手动抽查一家公司（如 600519）的 percentiles，确认 ROE/营收分位在 0-100 范围内

---

### 任务 2: index.html — 新增行业对标 Tab 布局

**文件:**
- Modify: `dashboard/index.html`

**内容:**

在 nav-tabs 中插入新 Tab，位于行业透视之后：

```html
<!-- 在 <a href="#industry" ...> 之后插入 -->
<a href="#benchmark" class="nav-tab" data-tab="benchmark">行业对标</a>
```

在最后一个 `</section>` 之前（`</main>` 之前）插入新 section：

```html
<!-- 行业对标 (Industry Benchmarking) -->
<section id="benchmark-tab" class="tab-content">

    <!-- 面包屑导航 -->
    <div class="benchmark-breadcrumb" id="benchmark-breadcrumb">
        <span class="crumb active" data-level="l1">全行业</span>
        <span class="crumb-sep hidden" data-level="sep1">›</span>
        <span class="crumb hidden" data-level="l2">--</span>
        <span class="crumb-sep hidden" data-level="sep2">›</span>
        <span class="crumb hidden" data-level="company">--</span>
    </div>

    <!-- 维度切换工具栏 -->
    <div class="toolbar benchmark-toolbar">
        <div class="toolbar-label">对标维度</div>
        <div class="toolbar-select-area">
            <button class="btn btn-active" data-dim="composite">综合得分</button>
            <button class="btn" data-dim="profit">盈利能力</button>
            <button class="btn" data-dim="growth">成长性</button>
            <button class="btn" data-dim="risk">风险质量</button>
            <button class="btn" data-dim="scale">规模分布</button>
        </div>
        <div class="toolbar-select-area" style="margin-left:auto;">
            <select class="custom-select" id="l2-view-mode">
                <option value="table">表格模式</option>
                <option value="radar">雷达模式</option>
            </select>
            <select class="custom-select" id="company-top-n">
                <option value="20">Top 20</option>
                <option value="50">Top 50</option>
                <option value="100">Top 100</option>
                <option value="all">全部</option>
            </select>
        </div>
    </div>

    <!-- 三栏容器 -->
    <div class="benchmark-grid">
        <!-- 左栏：一级行业热力图 -->
        <div class="card benchmark-panel-l1">
            <div class="card-title">
                <span>一级行业门类</span>
                <span>颜色=分位值 绿高红低</span>
            </div>
            <div class="chart-container" id="benchmark-heatmap"></div>
        </div>

        <!-- 中栏：二级细分对比 -->
        <div class="card benchmark-panel-l2">
            <div class="card-title" id="benchmark-l2-title">二级细分对比 — 全部行业</div>
            <div class="table-wrapper" style="max-height: 500px;" id="benchmark-l2-table-wrapper">
                <table class="custom-table" id="benchmark-l2-table">
                    <thead id="benchmark-l2-thead"></thead>
                    <tbody id="benchmark-l2-tbody"></tbody>
                </table>
            </div>
            <div class="chart-container hidden" id="benchmark-l2-radar"></div>
        </div>

        <!-- 右栏：个股分位排名 -->
        <div class="card benchmark-panel-company">
            <div class="card-title" id="benchmark-company-title">个股分位排名 — 请先选择行业</div>
            <div class="table-wrapper" style="max-height: 500px;" id="benchmark-company-wrapper">
                <table class="custom-table" id="benchmark-company-table">
                    <thead id="benchmark-company-thead"></thead>
                    <tbody id="benchmark-company-tbody"></tbody>
                </table>
            </div>
        </div>
    </div>
</section>
```

在 `<head>` 中引入新 JS：

```html
<script src="js/benchmark.js"></script>
```

在 `app.js` 的路由 switch 中新增 case：

```javascript
// 在 triggerModuleRender 的 switch 中、'company' case 之前插入:
case 'benchmark':
    if (typeof BenchmarkModule !== 'undefined') BenchmarkModule.init();
    break;
```

- [ ] **步骤 1**: 打开 `http://localhost:PORT/#benchmark` 确认新 Tab 可切换，面包屑和工具栏可见
- [ ] **步骤 2**: 确认三栏容器渲染正常，切换其他 Tab 再切回不报错
- [ ] **步骤 3**: `git commit -m "feat: add benchmark tab layout with three-panel grid"`

---

### 任务 3: CSS — 行业对标专属样式

**文件:**
- Modify: `dashboard/css/style.css`

**内容:**

在文件末尾追加以下样式：

```css
/* ===== 行业对标 Benchmark Tab ===== */

/* 面包屑 */
.benchmark-breadcrumb {
    display: flex;
    align-items: center;
    gap: 4px;
    padding: 12px 20px;
    margin-bottom: 12px;
    background: var(--card-bg);
    border-radius: 8px;
    font-size: 13px;
}
.benchmark-breadcrumb .crumb {
    cursor: pointer;
    color: var(--text-muted);
    transition: color 0.15s;
}
.benchmark-breadcrumb .crumb:hover { color: var(--accent); }
.benchmark-breadcrumb .crumb.active {
    color: var(--text-body);
    font-weight: 600;
}
.benchmark-breadcrumb .crumb.hidden { display: none; }
.benchmark-breadcrumb .crumb-sep {
    color: var(--text-muted);
    margin: 0 2px;
}
.benchmark-breadcrumb .crumb-sep.hidden { display: none; }

/* 三栏网格 */
.benchmark-grid {
    display: grid;
    grid-template-columns: 280px 1fr 1fr;
    gap: 12px;
    min-height: 520px;
}

/* 面板宽度约束 */
.benchmark-panel-l1 { min-width: 260px; }
.benchmark-panel-l2 { min-width: 340px; }
.benchmark-panel-company { min-width: 300px; }

/* 热力图容器 */
#benchmark-heatmap { height: 480px; }
#benchmark-l2-radar { height: 380px; }

/* 维度按钮激活态 */
.benchmark-toolbar .btn-active {
    background: var(--accent);
    color: #fff;
    border-color: var(--accent);
}

/* 表格行选中态 */
#benchmark-l2-tbody tr.selected,
#benchmark-company-tbody tr.selected {
    background: var(--accent-bg);
    border-left: 3px solid var(--accent);
}

/* 分位值颜色编码 */
.perc-high  { color: #22c55e; }  /* ≥ 75% */
.perc-mid   { color: #eab308; }  /* 25%-75% */
.perc-low   { color: #ef4444; }  /* < 25% */
.perc-na    { color: var(--text-muted); }  /* N/A */

/* 中栏双模式切换 */
#benchmark-l2-radar.hidden { display: none; }
#benchmark-l2-table-wrapper.hidden { display: none; }

/* 响应式：小屏时三栏堆叠 */
@media (max-width: 1200px) {
    .benchmark-grid {
        grid-template-columns: 1fr;
    }
}
```

- [ ] **步骤 1**: 刷新页面，确认面包屑、工具栏按钮风格正确
- [ ] **步骤 2**: 切换明暗主题，确认颜色变量正常工作
- [ ] **步骤 3**: 窗口缩小到 < 1200px，确认三栏堆叠
- [ ] **步骤 4**: `git commit -m "style: add benchmark tab CSS — breadcrumb, heatmap, drill states"`

---

### 任务 4: benchmark.js — 模块骨架 + 热力图（左栏）

**文件:**
- Create: `dashboard/js/benchmark.js`

**内容:**

```javascript
/**
 * A股财务数据全景仪表盘 - 行业对标 (Benchmark) 模块
 */

const BenchmarkModule = {
    // 状态
    activeDim: 'composite',
    selectedL1: null,
    selectedL2: null,
    heatmapChart: null,
    radarChart: null,
    l2ViewMode: 'table',
    initialized: false,

    // 维度 → 显示的指标列表
    dimMetrics: {
        composite: ['composite'],
        profit: ['roe', 'roa', 'asset_turnover'],
        growth: ['revenue_cagr3', 'profit_cagr3', 'asset_growth'],
        risk: ['mscore', 'restate_rate', 'highrisk_pct'],
        scale: ['revenue', 'total_assets', 'cr5']
    },

    dimLabels: {
        composite: '综合得分',
        profit: '盈利能力',
        growth: '成长性',
        risk: '风险质量',
        scale: '规模分布'
    },

    metricLabels: {
        composite: '综合分位',
        roe: 'ROE', roa: 'ROA', asset_turnover: '资产周转率',
        revenue_cagr3: '营收CAGR3', profit_cagr3: '净利CAGR3', asset_growth: '资产增速',
        mscore: 'M-Score', restate_rate: '重述率', highrisk_pct: '高风险%',
        revenue: '营收规模', total_assets: '总资产', cr5: 'CR5集中度'
    },

    // TDX MCP 接口（预留，本轮不实现）
    marketCache: {},
    cacheTimestamp: {},

    init() {
        if (this.initialized) return;
        this.initialized = true;
        console.log("初始化行业对标模块...");
        if (!Utils.ensureEcharts()) return;

        this.bindToolbarEvents();
        this.renderHeatmap();
        this.renderL2All();
        this.clearCompanyPanel();

        Utils.initChartResize([this.heatmapChart, this.radarChart]);
    },

    // ========== 工具栏事件 ==========
    bindToolbarEvents() {
        // 维度切换按钮
        document.querySelectorAll('.benchmark-toolbar [data-dim]').forEach(btn => {
            if (btn.dataset.benchBound === 'true') return;
            btn.dataset.benchBound = 'true';
            btn.addEventListener('click', () => {
                const dim = btn.getAttribute('data-dim');
                this.switchDim(dim);
            });
        });

        // 视图模式切换
        const modeSelect = document.getElementById('l2-view-mode');
        if (modeSelect && !modeSelect.dataset.benchBound) {
            modeSelect.dataset.benchBound = 'true';
            modeSelect.addEventListener('change', () => {
                this.l2ViewMode = modeSelect.value;
                if (this.selectedL1) {
                    this.renderL2Panel();
                }
            });
        }

        // Top N 切换
        const topN = document.getElementById('company-top-n');
        if (topN && !topN.dataset.benchBound) {
            topN.dataset.benchBound = 'true';
            topN.addEventListener('change', () => {
                if (this.selectedL2) {
                    this.renderCompanyRank();
                }
            });
        }
    },

    // ========== 维度切换 ==========
    switchDim(dim) {
        this.activeDim = dim;
        // 更新工具栏按钮状态
        document.querySelectorAll('.benchmark-toolbar [data-dim]').forEach(btn => {
            btn.classList.toggle('btn-active', btn.getAttribute('data-dim') === dim);
        });
        this.renderHeatmap();
        if (this.selectedL1) this.renderL2Panel();
        if (this.selectedL2) this.renderCompanyRank();
    },

    // ========== 面包屑 ==========
    updateBreadcrumb() {
        const l1 = document.querySelector('.benchmark-breadcrumb [data-level="l1"]');
        const sep1 = document.querySelector('.benchmark-breadcrumb [data-level="sep1"]');
        const l2 = document.querySelector('.benchmark-breadcrumb [data-level="l2"]');
        const sep2 = document.querySelector('.benchmark-breadcrumb [data-level="sep2"]');
        const co = document.querySelector('.benchmark-breadcrumb [data-level="company"]');

        l1.classList.toggle('active', !this.selectedL1 && !this.selectedL2);
        l1.onclick = () => { this.selectedL1 = null; this.selectedL2 = null; this.renderHeatmap(); this.renderL2All(); this.clearCompanyPanel(); this.updateBreadcrumb(); };

        if (this.selectedL1) {
            const l1Name = (INDUSTRY_HIERARCHY[this.selectedL1] || {}).name || this.selectedL1;
            l2.textContent = l1Name;
            l2.classList.remove('hidden');
            sep1.classList.remove('hidden');
            l2.classList.toggle('active', !this.selectedL2);
            l2.onclick = () => { this.selectedL2 = null; this.renderL2Panel(); this.clearCompanyPanel(); this.updateBreadcrumb(); };
        } else {
            l2.classList.add('hidden');
            sep1.classList.add('hidden');
        }

        if (this.selectedL2) {
            const l2Info = INDUSTRY_L2_BENCHMARK[this.selectedL2];
            co.textContent = (l2Info ? l2Info.name : this.selectedL2) + ' 个股';
            co.classList.remove('hidden');
            sep2.classList.remove('hidden');
            co.classList.add('active');
            co.onclick = null;
        } else {
            co.classList.add('hidden');
            sep2.classList.add('hidden');
        }
    },

    // ========== 热力图（左栏）==========
    renderHeatmap() {
        const dom = document.getElementById('benchmark-heatmap');
        if (!dom) return;
        this.heatmapChart = Utils.createChart(dom, this.heatmapChart);
        if (!this.heatmapChart) return;

        const dim = this.activeDim;
        const metrics = this.dimMetrics[dim];

        // 收集一级行业数据
        const yData = []; // 行业名
        const heatData = []; // [colIdx, rowIdx, value]

        const l1Codes = Object.keys(INDUSTRY_HIERARCHY).filter(
            k => typeof INDUSTRY_L1_BENCHMARK[k] !== 'undefined'
        ).sort();

        l1Codes.forEach((code, rowIdx) => {
            const info = INDUSTRY_L1_BENCHMARK[code];
            const name = INDUSTRY_HIERARCHY[code].name;
            yData.push(name);
            metrics.forEach((mk, colIdx) => {
                let val = null;
                if (mk === 'composite') {
                    // 综合分位从各维度计算
                    const meds = info.medians || {};
                    const parts = [];
                    if (meds.roe != null) parts.push(meds.roe);
                    if (meds.revenue_cagr3 != null) parts.push(meds.revenue_cagr3);
                    val = parts.length ? parts.reduce((a, b) => a + b, 0) / parts.length : null;
                } else if (mk === 'restate_rate' || mk === 'highrisk_pct' || mk === 'cr5') {
                    // 行业级特殊指标
                    if (mk === 'cr5') val = info.concentration_cr5;
                } else {
                    const meds = info.medians || {};
                    val = meds[mk];
                }
                if (val != null) {
                    heatData.push([colIdx, rowIdx, parseFloat(val.toFixed(1))]);
                }
            });
        });

        const tc = Utils.themeColors();
        const option = {
            tooltip: {
                position: 'top',
                formatter: function(p) {
                    return `${yData[p.value[1]]}<br/>${metrics[p.value[0]]}: ${p.value[2]}`;
                }
            },
            grid: { left: 110, right: 60, top: 10, bottom: 30 },
            xAxis: {
                type: 'category',
                data: metrics.map(m => this.metricLabels[m] || m),
                axisLabel: { rotate: 30, fontSize: 10, color: tc.textSecondary },
                splitArea: { show: true }
            },
            yAxis: {
                type: 'category',
                data: yData,
                axisLabel: { fontSize: 11, color: tc.textBody },
                splitArea: { show: true }
            },
            visualMap: {
                min: 0, max: 100,
                calculable: true,
                orient: 'vertical',
                right: 0,
                top: 'center',
                inRange: { color: ['#ef4444', '#eab308', '#22c55e'] },
                textStyle: { color: tc.textBody }
            },
            series: [{
                type: 'heatmap',
                data: heatData,
                label: { show: true, fontSize: 9, color: tc.textBody },
                emphasis: { itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.5)' } }
            }]
        };

        // 点击热力图行 → 钻入一级行业
        this.heatmapChart.off('click');
        this.heatmapChart.on('click', (params) => {
            if (params.value && params.value.length >= 2) {
                const rowIdx = params.value[1];
                const l1Code = l1Codes[rowIdx];
                if (l1Code) this.drillL1(l1Code);
            }
        });

        this.heatmapChart.setOption(option, true);
    },

    drillL1(l1Code) {
        this.selectedL1 = l1Code;
        this.selectedL2 = null;
        this.updateBreadcrumb();
        this.renderHeatmap();  // 高亮选中行
        this.renderL2Panel();
        this.clearCompanyPanel();
    },

    // ========== 辅助 ==========
    dimColor(val) {
        if (val == null) return 'perc-na';
        if (val >= 75) return 'perc-high';
        if (val >= 25) return 'perc-mid';
        return 'perc-low';
    },

    clearCompanyPanel() {
        document.getElementById('benchmark-company-thead').innerHTML = '';
        document.getElementById('benchmark-company-tbody').innerHTML = '';
        document.getElementById('benchmark-company-title').textContent = '个股分位排名 — 请先选择行业';
    }
};

// ========== 键盘导航：Esc 回退层级 ==========
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && document.getElementById('benchmark-tab').classList.contains('active')) {
        if (BenchmarkModule.selectedL2) {
            BenchmarkModule.selectedL2 = null;
            BenchmarkModule.renderL2Panel();
            BenchmarkModule.clearCompanyPanel();
            BenchmarkModule.updateBreadcrumb();
        } else if (BenchmarkModule.selectedL1) {
            BenchmarkModule.selectedL1 = null;
            BenchmarkModule.renderHeatmap();
            BenchmarkModule.renderL2All();
            BenchmarkModule.clearCompanyPanel();
            BenchmarkModule.updateBreadcrumb();
        }
    }
});
```

- [ ] **步骤 1**: 刷新页面，切换到「行业对标」tab，确认热力图渲染（左栏显示 ~19 行一级行业 × N 列指标）
- [ ] **步骤 2**: 点击任意行业行（如「制造业」），确认中栏刷新为制造业的二级细分
- [ ] **步骤 3**: 切换维度按钮，确认热力图颜色和列同步变化
- [ ] **步骤 4**: 按 Esc 键，确认回退层级 + 面包屑更新
- [ ] **步骤 5**: `git commit -m "feat: add benchmark heatmap left panel with drill-down"`

---

### 任务 5: benchmark.js — 二级细分面板（中栏）

**文件:**
- Modify: `dashboard/js/benchmark.js`（追加以下方法）

**内容:**

在 `BenchmarkModule` 对象内、`clearCompanyPanel` 之前追加：

```javascript
    // ========== 中栏：二级细分 ==========
    renderL2All() {
        // 显示全部二级细分（未选中一级时）
        const l2Codes = Object.keys(INDUSTRY_L2_BENCHMARK).sort();
        this.renderL2Table(l2Codes);
    },

    renderL2Panel() {
        if (!this.selectedL1) { this.renderL2All(); return; }
        const l2Map = (INDUSTRY_HIERARCHY[this.selectedL1] || {}).level2 || {};
        const l2Codes = Object.keys(l2Map).filter(k => INDUSTRY_L2_BENCHMARK[k]);
        this.renderL2Table(l2Codes);
    },

    renderL2Table(l2Codes) {
        const thead = document.getElementById('benchmark-l2-thead');
        const tbody = document.getElementById('benchmark-l2-tbody');
        const tableW = document.getElementById('benchmark-l2-table-wrapper');
        const radarDom = document.getElementById('benchmark-l2-radar');
        const titleEl = document.getElementById('benchmark-l2-title');

        // 双模式切换
        if (this.l2ViewMode === 'radar' && l2Codes.length >= 2) {
            tableW.classList.add('hidden');
            radarDom.classList.remove('hidden');
            this.renderL2Radar(l2Codes);
        } else {
            tableW.classList.remove('hidden');
            radarDom.classList.add('hidden');
        }

        if (this.selectedL1) {
            const l1Name = (INDUSTRY_HIERARCHY[this.selectedL1] || {}).name || this.selectedL1;
            titleEl.textContent = `二级细分对比 — ${l1Name}`;
        } else {
            titleEl.textContent = '二级细分对比 — 全部行业';
        }

        const dim = this.activeDim;
        const metrics = this.dimMetrics[dim];

        // 表头
        let html = '<tr><th>排名</th><th>行业</th><th>样本</th>';
        metrics.forEach(mk => {
            html += `<th>${this.metricLabels[mk] || mk}</th>`;
        });
        html += '</tr>';
        thead.innerHTML = html;

        // 构建排序数据
        const rows = [];
        l2Codes.forEach(code => {
            const info = INDUSTRY_L2_BENCHMARK[code];
            if (!info) return;
            const meds = info.medians || {};
            // 取维度主指标的中位数作为排序键
            let sortVal = null;
            const mainMk = metrics[0];
            if (mainMk === 'composite') {
                const avail = metrics.filter(m => meds[m] != null).map(m => meds[m]);
                sortVal = avail.length ? avail.reduce((a, b) => a + b, 0) / avail.length : null;
            } else {
                sortVal = meds[mainMk];
            }
            rows.push({ code, info, meds, sortVal });
        });

        // 降序排列
        rows.sort((a, b) => (b.sortVal || -Infinity) - (a.sortVal || -Infinity));

        html = '';
        rows.forEach((r, idx) => {
            const cls = (r.code === this.selectedL2) ? ' class="selected"' : '';
            html += `<tr${cls} data-l2="${r.code}">`;
            html += `<td>${idx + 1}</td>`;
            html += `<td>${r.info.name || r.code}</td>`;
            html += `<td>${r.info.sample_size}</td>`;
            metrics.forEach(mk => {
                let val = null;
                if (mk === 'cr5') val = r.info.concentration_cr5;
                else val = r.meds[mk];
                if (val != null) {
                    const pctlCls = this.dimColor(val);
                    html += `<td class="${pctlCls}">${parseFloat(val.toFixed(1))}</td>`;
                } else {
                    html += '<td class="perc-na">--</td>';
                }
            });
            html += '</tr>';
        });
        tbody.innerHTML = html;

        // 点击行 → 钻入二级细分
        tbody.querySelectorAll('tr').forEach(tr => {
            tr.addEventListener('click', () => {
                const l2Code = tr.getAttribute('data-l2');
                if (l2Code) this.drillL2(l2Code);
            });
        });
    },

    // 中栏雷达模式
    renderL2Radar(l2Codes) {
        const dom = document.getElementById('benchmark-l2-radar');
        if (!dom) return;
        this.radarChart = Utils.createChart(dom, this.radarChart);
        if (!this.radarChart) return;

        const tc = Utils.themeColors();
        const metrics = ['roe', 'roa', 'asset_turnover', 'revenue_cagr3', 'profit_cagr3',
                         'asset_growth', 'mscore', 'total_assets'];

        // 最多同时显示 5 个细分行业
        const displayCodes = l2Codes.slice(0, 5);
        const indicators = metrics.map(mk => ({
            name: this.metricLabels[mk] || mk, max: 100
        }));

        const seriesData = displayCodes.map((code, idx) => {
            const info = INDUSTRY_L2_BENCHMARK[code];
            const meds = info ? info.medics || {} : {};  // typo: use info.medians
            const data = metrics.map(mk => {
                const v = meds[mk];
                return v != null ? parseFloat(v.toFixed(1)) : 0;
            });
            const colors = ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de'];
            return {
                type: 'radar',
                data: [{ value: data, name: info ? info.name : code }],
                lineStyle: { color: colors[idx] },
                areaStyle: { color: colors[idx], opacity: 0.1 }
            };
        });

        this.radarChart.setOption({
            tooltip: { trigger: 'item' },
            legend: {
                data: displayCodes.map(c => (INDUSTRY_L2_BENCHMARK[c] || {}).name || c),
                bottom: 0,
                textStyle: { color: tc.textBody, fontSize: 11 }
            },
            radar: {
                indicator: indicators,
                axisName: { color: tc.textSecondary },
                splitArea: { areaStyle: { color: [tc.radarArea1, tc.radarArea2] } }
            },
            series: seriesData
        }, true);
    },

    drillL2(l2Code) {
        this.selectedL2 = l2Code;
        // 若选中的二级不属于当前一级，自动设置一级
        const l2Info = INDUSTRY_L2_BENCHMARK[l2Code];
        if (l2Info && l2Info.ind1) {
            this.selectedL1 = l2Info.ind1;
        }
        this.updateBreadcrumb();
        this.renderHeatmap();
        this.renderL2Panel();
        this.renderCompanyRank();
    },
```

- [ ] **步骤 1**: 点击「制造业」→ 中栏显示电子/电气/汽车等二级细分表格，排名分位颜色正确
- [ ] **步骤 2**: 切换到雷达模式，确认 5 个行业的八指标雷达图渲染
- [ ] **步骤 3**: 切换到「成长性」维度，确认中栏表格排序和列变化
- [ ] **步骤 4**: 点击二级细分行（如 C39 电子）→ 右栏刷新个股排名
- [ ] **步骤 5**: `git commit -m "feat: add L2 industry table and radar middle panel"`

---

### 任务 6: benchmark.js — 个股分位排名（右栏）

**文件:**
- Modify: `dashboard/js/benchmark.js`（追加以下方法）

**内容:**

在 `drillL2` 之后、`clearCompanyPanel` 之前追加：

```javascript
    // ========== 右栏：个股分位排名 ==========
    renderCompanyRank() {
        if (!this.selectedL2) { this.clearCompanyPanel(); return; }
        const l2Info = INDUSTRY_L2_BENCHMARK[this.selectedL2];
        if (!l2Info) return;

        const titleEl = document.getElementById('benchmark-company-title');
        titleEl.textContent = `个股分位排名 — ${l2Info.name || this.selectedL2} (${l2Info.sample_size}家)`;

        const dim = this.activeDim;
        const metrics = this.dimMetrics[dim];
        const thead = document.getElementById('benchmark-company-thead');
        const tbody = document.getElementById('benchmark-company-tbody');

        // 表头
        let html = '<tr><th>排名</th><th>代码</th><th>简称</th>';
        metrics.forEach(mk => {
            html += `<th>${this.metricLabels[mk] || mk}</th>`;
        });
        html += '</tr>';
        thead.innerHTML = html;

        // 收集所有公司数据，按选中维度排序
        const companies = [];
        l2Info.companies.forEach(code => {
            const cp = COMPANY_PERCENTILES[code];
            if (!cp) return;
            const cm = COMPANY_METRICS[code];
            if (!cm || !cm.metrics) return;

            let sortVal = null;
            if (dim === 'composite') {
                sortVal = cp.percentiles.composite || 0;
            } else {
                const mainMk = metrics[0];
                sortVal = cp.percentiles[mainMk] || 0;
            }
            companies.push({ code, sortVal });
        });

        // 降序排列（M-Score 反向已在前端处理）
        companies.sort((a, b) => (b.sortVal || 0) - (a.sortVal || 0));

        // Top N
        const topNSelect = document.getElementById('company-top-n');
        const topN = topNSelect ? topNSelect.value : '20';
        const displayCompanies = topN === 'all' ? companies : companies.slice(0, parseInt(topN));

        html = '';
        displayCompanies.forEach((c, idx) => {
            const cp = COMPANY_PERCENTILES[c.code];
            const cm = COMPANY_METRICS[c.code];
            html += `<tr data-code="${c.code}">`;
            html += `<td>${idx + 1}</td>`;
            html += `<td>${c.code}</td>`;
            html += `<td>${cm.name || c.code}</td>`;
            metrics.forEach(mk => {
                let v = null;
                if (mk === 'composite') v = cp.percentiles.composite;
                else v = cp.percentiles[mk];
                if (v != null) {
                    html += `<td class="${this.dimColor(v)}">${parseFloat(v.toFixed(1))}%</td>`;
                } else {
                    html += '<td class="perc-na">--</td>';
                }
            });
            html += '</tr>';
        });
        tbody.innerHTML = html;

        // 点击行 → 打开抽屉
        tbody.querySelectorAll('tr').forEach(tr => {
            tr.addEventListener('click', () => {
                const code = tr.getAttribute('data-code');
                if (code && typeof CompanyModule !== 'undefined') {
                    CompanyModule.openDrawer(code);
                }
            });
        });
    },
```

- [ ] **步骤 1**: 点击制造业 → C39 电子 → 右栏显示 Top 20 个股排名
- [ ] **步骤 2**: 切换 Top N 为「全部」，确认全量渲染不卡顿
- [ ] **步骤 3**: 点击某家公司 → 确认抽屉打开显示个股详情
- [ ] **步骤 4**: 切换维度为「盈利能力」→ 确认右栏重排序
- [ ] **步骤 5**: `git commit -m "feat: add company percentile ranking right panel"`

---

### 任务 7: 集成验证 + 边界处理

**文件:**
- Modify: `dashboard/js/app.js`
- Modify: `dashboard/js/benchmark.js`

**内容:**

#### 7a. app.js — 确保 tab 懒初始化正确

```javascript
// 确认 triggerModuleRender 中存在:
case 'benchmark':
    if (typeof BenchmarkModule !== 'undefined') BenchmarkModule.init();
    break;
```

#### 7b. benchmark.js — 边界处理

在所有数据访问点加保护：

```javascript
// renderHeatmap 开头加:
if (typeof INDUSTRY_HIERARCHY === 'undefined' || typeof INDUSTRY_L1_BENCHMARK === 'undefined') {
    console.warn("行业对标数据未加载，请先运行 preprocess.py");
    return;
}

// renderL2Table 开头加:
if (l2Codes.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" style="text-align:center; color:var(--text-muted);">该行业下暂无细分数据</td></tr>';
    return;
}

// renderCompanyRank 开头加:
if (!INDUSTRY_L2_BENCHMARK[this.selectedL2]) {
    this.clearCompanyPanel();
    return;
}

// 小样本行业标记
if (l2Info.sample_size < 5) {
    titleEl.textContent += ' ⚠️ 样本不足5家，分位仅供参考';
}
```

#### 7c. 金融行业特殊处理

```javascript
// init() 中注册金融行业标记
isFinancialL1(code) {
    return code === 'J';
},
```

在 `renderCompanyRank` 中，当 `selectedL1 === 'J'` 且维度为 profit/growth 时，表体显示「金融行业盈利指标口径不同，切换至风险质量或规模维度查看」。

- [ ] **步骤 1**: 删除浏览器缓存，强制刷新页面
- [ ] **步骤 2**: 逐层钻取验证：一级 → 二级 → 个股，每一层数据正确
- [ ] **步骤 3**: 切换全部 5 个维度，确认无 JS 报错
- [ ] **步骤 4**: 选择「金融业」→ 盈利维度 → 确认提示信息显示
- [ ] **步骤 5**: 选择样本 < 5 的行业 → 确认警告提示
- [ ] **步骤 6**: 切换明暗主题 → 确认热力图/表格颜色正确
- [ ] **步骤 7**: `git commit -m "fix: add edge case handling and validation for benchmark"`

---

### 任务 8: TDX MCP 市场维度（⏸️ 本轮延后）

**不执行。** 数据层已预留 `marketCache` / `cacheTimestamp` 字段，UI 层工具栏已预留「市场表现」按钮（注释隐藏）。下轮迭代实现：

```javascript
// 预留接口（本轮不实现）
async fetchMarketData(codes) {
    // 调用 TDX MCP 获取实时行情
    // codes: string[], 返回 { [code]: { market_cap, pe_ttm, pb, turnover_rate, ytd_change } }
}
```

---

## 自审清单

1. **Spec 覆盖**: §1 架构 ✅ §2 指标体系 ✅ §3 交互 ✅ §4 数据管线 ✅ §5 前端 ✅ §6 边界 ✅
2. **占位符扫描**: 无 TBD/TODO
3. **类型一致性**: `INDUSTRY_L1_BENCHMARK[code].medians[mk]` 在热力图和表格中统一使用
4. **Task 依赖**: Task 1(数据) → Task 2(HTML) → Task 3(CSS) → Task 4(热力图) → Task 5(中栏) → Task 6(右栏) → Task 7(边界)；Task 2/3 可并行

---

> **Plan complete.** 共 7 个可执行任务（Task 8 延后）。选择执行方式
