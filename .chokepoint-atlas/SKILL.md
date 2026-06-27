# Chokepoint Atlas — 卡脖子美股战法

> 用供应链瓶颈思维研究AI美股，**信息交叉认证**与**自动纠错**贯穿全流程。

---

## 一、何时触发此 Skill

以下场景自动触发（满足任意一条即可）：

1. 用户明确提到 **「卡脖子美股战法」「Chokepoint Atlas」「美股研究」「供应链瓶颈研究」**
2. 用户要求 **研究AI/算力/半导体/光通信/先进封装/液冷/数据中心供电** 等方向的美股
3. 用户要求 **做美股供应链分析、证据链整理、研究包生成、多target横向比较**
4. 用户提及 **AI Factory、TPU Pod、先进封装链条、数据中心基础设施** 等具体系统
5. 用户要求 **交叉验证、纠错、证据质检、置信度评估**

如果不确定是否触发，优先使用本skill的方法论框架。

---

## 二、核心方法论

### 一句话原则

**先定系统 → 再拆栈 → 再找瓶颈 → 再拉证据 → 最后才给方向和公司。**

### 四步标准流程

#### Step 1: 定系统

不是空谈"AI会涨"，而是先指定一个**真实存在的物理系统**。

```
- NVIDIA DGX / DSX AI Factory
- Google TPU v4/v5 Pod
- 先进封装（CoWoS / InFO / 3DIC）全链条
- 数据中心供电与液冷系统
- 800G / 1.6T 光通信链路
- HBM 供应链
- 机器人执行器与传感系统
```

> 定系统的原则：这个系统必须是可画出来的——有框图、有物料清单、有已知瓶颈报告。

#### Step 2: 拆供应链栈

把系统拆成**标准5层栈**（参考 `references/supply_chain_stack.md`）：

| 层级 | 说明 | 例 |
|---|---|---|
| L5: 最终需求 | 谁在用、什么场景在拉动 | 大模型训练、推理部署 |
| L4: 系统集成 | 谁在组装整个系统 | NVDA, GOOG, AMZN |
| L3: 核心部件 | 最关键的计算/互联/存储单元 | GPU, TPU, HBM, SerDes |
| L2: 测试与封装 | 把die变成可用器件的环节 | OSAT, CoWoS, probe card |
| L1: 材料与上游 | 最底层的化学/材料/设备 | 硅片, 光刻胶, 特种气体 |

每层列出：
- 关键公司（代码 + 市值锚）
- 产能/良率/交期约束
- 可替代性评级

#### Step 3: 找卡点（瓶颈定位）

不是先问"哪只票会涨"，而是先问：

```
如果需求继续放大，哪一层会先「堵车」？
```

瓶颈评估维度：
1. **产能弹性** — 扩产周期（6个月 vs 3年）
2. **技术壁垒** — 是否有第二供应商
3. **客户集中度** — 是否过度依赖单一客户
4. **替代难度** — 切换成本与验证周期
5. **供需缺口** — 当前vs未来12个月匹配度

#### Step 4: 拉证据

对每个候选卡点，收集并结构化证据。**这是本skill的核心差异点——证据不是简单摘要，而是结构化、可追溯、可交叉验证的。**

---

## 三、信息交叉认证系统（Cross-Validation）

这是本skill最重要的差异化机制。**任何一条evidence在被写入最终研究包之前，必须经过交叉认证。**

### 3.1 多源交叉验证矩阵

每条主张（claim）必须被 **至少3个独立来源** 支撑，来源类型必须至少覆盖 **2种不同类别**：

| 来源类别 | 权重 | 说明 |
|---|---|---|
| 财报/正式披露 | 高 | 10-K, 10-Q, 8-K, earning call transcript |
| 官方产品页/白皮书 | 高 | 公司官网、产品datasheet |
| 电话会/投资者日 | 中高 | CEO/CFO原话 |
| 权威第三方研报 | 中 | Goldman, Morgan Stanley, Gartner, IDC |
| 行业新闻 | 中 | Reuters, Bloomberg, TechCrunch, Nikkei |
| 供应链公司交叉印证 | 高 | 上下游公司财报中提到的客户关系 |
| 学术/专利 | 中低 | 相关论文、专利引用 |
| 社交媒体/论坛 | 低 | 仅作为信号线索，不单独作为证据 |

**交叉认证规则**：
- 单条evidence必须有 ≥ 2 个来源类别
- 核心claim（如"XX公司是唯一供应商"）必须包含 ≥ 1 个高权重来源
- 所有低权重来源必须被至少1个中/高权重来源印证
- 交叉验证结果记录在 evidence 的 `cross_validation` 字段

### 3.2 矛盾信号处理机制

当不同来源给出矛盾信息时：

1. **标记矛盾** — 记录矛盾的正方/反方来源
2. **权重加权** — 按来源权重计算置信度倾向
3. **时效优先** — 较新来源优先（标注时间戳）
4. **上下文分析** — 区分"当前状态"与"未来规划"的陈述
5. **三态输出** — 每条矛盾最终归入：✅ 已解决 / ⚠️ 未解决（需跟踪）/ ❌ 矛盾不可调和

### 3.3 上下游公司交叉印证

这是最强大的验证手段之一：

```
场景示例：
- 台积电在法说会提到"CoWoS产能持续满载"
- 同时日月光（封装下游）提到"先进封装测试需求旺盛"
- 同时应用材料（设备上游）提到"先进封装设备订单爬坡"

→ 三条独立来源、三个不同层面，相互印证 → 置信度大幅提升
```

如果只有一条链路的证据，标记为"单链路证据"，并降低置信度评分。

---

## 四、自动纠错机制（Error Correction）

### 4.1 常见错误检测清单

在研究过程中，自动检测以下典型错误：

| 错误类型 | 检测规则 | 严重级别 |
|---|---|---|
| 公司/产品混淆 | 把A公司产品误归到B公司 | 严重 |
| 数据时效错误 | 引用过时财务数据（>1年） | 严重 |
| 归因错误 | 把供应商A的份额归到供应商B | 严重 |
| 替代性误判 | 高估/低估技术替代难度 | 中等 |
| 产能单位误算 | watt/unit/die混淆 | 中等 |
| 市场需求重复计算 | 同一需求被多个环节重复计入 | 中等 |
| 因果混淆 | 相关关系被当作因果关系 | 中等 |
| 忽视地缘风险 | 未考虑出口管制、制裁等 | 中等 |
| 估值比较域错误 | 跨行业PE直接比较 | 低 |

### 4.2 纠错流程

```
Claim提出
  ↓
证据检索（多源）
  ↓
交叉验证矩阵填写
  ↓
是否有矛盾？
  ├─ 否 → 进入置信度评分
  └─ 是 → 矛盾解决流程
           ↓
        能否调和？
          ├─ 可以 → 记录调和依据
          └─ 不可 → 标记为open question
  ↓
最终置信度标签：
  ✅ Confirmed（≥2高权重 + ≥3总来源 + 无严重矛盾）
  🔶 Likely（1高权重 + ≥2总来源 + 小矛盾已解决）
  ⚠️ Speculative（无高权重来源 / 存在未解决矛盾）
  ❌ Contradicted（主要来源矛盾且无法调和）
```

### 4.3 纠错记录格式

每条evidence的纠错记录包含：
```json
{
  "claim": "XX公司是YY的唯一供应商",
  "error_checks_passed": ["公司产品匹配", "数据时效", "归因正确"],
  "error_checks_failed": [],
  "cross_validation": {
    "sources_used": 4,
    "source_categories": ["财报", "行业新闻", "供应链交叉印证"],
    "confidence": "Confirmed",
    "contradictions_resolved": 0,
    "contradictions_unresolved": 0
  },
  "last_verified": "2025-12-01"
}
```

---

## 五、证据标准与结构

### 5.1 单条 evidence 结构

所有证据必须按此结构化存储：

```
- claim: 具体主张（一句话）
- signal: 正面/负面/中性/矛盾
- quote_snippet: 原文引用（如果有）
- source: 来源名称
- source_type: 财报/电话会/新闻/研报/其他
- source_url: 链接（如有）
- published_date: 发布时间
- source_confidence: high/medium/low
- link_reason: 这条证据和研究主线的关系
- extracted_at: 抽取时间戳
```

### 5.2 证据标注规范

- 必须保留 quote_snippet：不能只是转述，要有原文
- 如果来源无原始语言版本，标注"第二手引用"
- 对翻译内容标注"英文原文翻译"
- 对AI摘要标注"AI summary of [source]"

---

## 六、供应链栈标准模板

参考 `references/supply_chain_stack.md` 文件，但以下是通用模板：

```
L5 最终需求
  ├─ 大语言模型训练 / 推理
  ├─ 自动驾驶训练
  ├─ 科学计算（药物发现、气候模拟）
  └─ 边缘AI推理

L4 系统集成
  ├─ NVIDIA (DGX / HGX)
  ├─ Google (TPU Pod)
  ├─ AWS (Trainium / Inferentia)
  ├─ Microsoft (Maia)
  └─ Meta (MTIA / RSC)

L3 核心部件
  ├─ GPU (H100/B200/GB200)
  ├─ TPU (v5p / Trillium)
  ├─ HBM (HBM3 / HBM3e / HBM4)
  ├─ SerDes / DSP (800G/1.6T)
  └─ 高密度互联 (NVLink / CXL / UltraEthernet)

L2 测试与封装
  ├─ CoWoS / InFO / 3DIC
  ├─ OSAT (日月光 / Amkor / JCET)
  ├─ Probe Card / Socket
  └─ ATE (Advantest / Teradyne)

L1 材料与上游
  ├─ 硅片 (信越 / SUMCO / Siltronic)
  ├─ 光刻胶 (JSR / TOK / Shin-Etsu)
  ├─ 特种气体 (Air Liquide / Linde / SK Specialty)
  ├─ 先进设备 (ASML / AMAT / LAM / KLA)
  └─ 基板 / ABF (Unimicron / Ibiden / AT&S)
```

---

## 七、输出产物

### 7.1 单条 Thesis 研究包

| 文件 | 说明 |
|---|---|
| `research_pack.json` | 完整结构化数据 |
| `quick_scan.md` | 快速速览（1-2页） |
| `evidence_memo.md` | 证据备忘录 |
| `evidence_trace.json` | 证据链追踪数组 |
| `evidence_trace.md` | 证据链追踪（可读） |
| `graph.json` | 供应链图谱节点/边 |
| `graph.mmd` | Mermaid图定义 |
| `graph_mermaid.md` | 图谱说明文档 |
| `graph_card.md` | 图谱展示卡片 |
| `scorecard.json` | 综合评分卡 |
| `validation_report.json` | 交叉验证报告 |
| `catalyst_watch.md` | 催化剂事件跟踪 |

### 7.2 多条 Lane 横向比较

| 文件 | 说明 |
|---|---|
| `lane_ranking.json` | 各lane排名与优先级 |
| `lane_details.json` | 各lane详细数据 |
| `ranked_lane_table.md` | 排名表（可读） |
| `lane_compare_memo.md` | 比较备忘录 |

### 7.3 验证报告核心字段

`validation_report.json` 必须包含：
```json
{
  "summary": {
    "total_claims": 20,
    "confirmed": 12,
    "likely": 5,
    "speculative": 2,
    "contradicted": 1
  },
  "cross_validation_stats": {
    "avg_sources_per_claim": 3.4,
    "claims_with_contradictions": 3,
    "contradictions_resolved": 2,
    "claims_single_source": 1
  },
  "error_checks": {
    "errors_detected": [
      {"type": "数据时效错误", "claim": "...", "corrected": true}
    ],
    "errors_remaining": []
  },
  "recommendation": "研究包的总体可信度评估与下一步建议"
}
```

---

## 八、三种工作流

### 工作流A：单条 Thesis 研究包

```
适合：已经知道自己要研究哪条线
入口：scripts/build_research_pack.py
输入：examples/ai_factory_lane_input.json
输出：完整11件套研究包
```

执行步骤：
1. 读取输入JSON（指定系统+研究方向）
2. 定系统 + 拆栈（Step 1-2）
3. 定位瓶颈候选（Step 3）
4. 自动检索证据（使用搜索引擎/API）
5. 交叉验证每条evidence（Section III）
6. 纠错检查（Section IV）
7. 置信度评分
8. 生成全部输出文件

### 工作流B：多条 Lane 横向比较

```
适合：比较多个方向，决定优先级
入口：scripts/compare_lanes.py
输入：examples/lane_compare_input.json
输出：排名表+比较备忘录
```

执行步骤：
1. 读取输入JSON（包含多条lane）
2. 对每条lane单独执行研究包流程
3. 标准化评分维度
4. 输出排名+建议

### 工作流C：Source Bundle 一键流水线

```
适合：已有原始材料，想一键出包
入口：scripts/run_source_pipeline.py
输入：examples/source_bundle_input.json
输出：草稿→最终研究包两阶段
```

第一阶段（01_draft/）：
- 抽evidence、signal、quote snippet
- 打source confidence
- 补link reason
- 补初始评分

第二阶段（02_final_pack/）：
- 交叉验证
- 纠错检查
- 完整研究包输出

---

## 九、与外部工具集成

### 9.1 数据收集

优先使用以下渠道获取信息：

1. **搜索引擎** — 搜索最新产业链新闻
2. **公司财报数据库** — SEC EDGAR（10-K, 10-Q, 8-K）
3. **行业专业网站** — AnandTech, SemiAnalysis, ChipInsights
4. **Yahoo Finance / Google Finance** — 股价、市值、市盈率
5. **官方投资者关系页** — earning call transcript

### 9.2 验证辅助

- 对财务数据：优先使用SEC官方文件，其次才是第三方汇总
- 对产能数据：优先使用公司官方法说会PPT
- 对技术参数：优先使用产品datasheet
- 对订单/客户关系：优先使用供应链公司财报交叉印证

---

## 十、使用示例

### 快速启动

```
用户：帮我研究AI Factory这条线，看看谁卡脖子最厉害
Agent：好的，使用Chokepoint Atlas框架。
1. 定系统 → NVIDIA DGX AI Factory
2. 拆栈 → 5层标准栈
3. 找瓶颈 → CoWoS产能、HBM供应、1.6T光模块
4. 拉证据 → 从财报/电话会/新闻检索并交叉验证
5. 输出 → 研究包
```

### 证据交叉验证示例

```
用户：CoWoS产能真的紧缺吗？
Agent：让我用交叉验证矩阵确认一下。

| 来源 | 来源类别 | 核心陈述 | 权重 |
|---|---|---|---|
| 台积电2024Q2法说会 | 电话会 | "CoWoS产能2024年翻倍，但仍供不应求" | 中高 |
| 日月光2024Q2财报 | 财报 | "先进封装测试需求强劲" | 高 |
| 应用材料2024Q3指引 | 财报 | "先进封装设备订单连续3季增长" | 高 |
| SemiAnalysis报告 | 研报 | "CoWoS产能缺口约20-30%" | 中 |

→ 3个不同层面的来源交叉印证 → 置信度：Confirmed ✅
```

---

## 十一、输出文件格式标准

所有输出文件必须遵循以下规范：

### JSON 文件
- UTF-8 编码
- 2空格缩进
- 包含 `meta` 字段（generated_at, schema_version, skill_version）
- 包含 `cross_validation_summary` 字段（if applicable）

### Markdown 文件
- UTF-8 编码
- 使用 `---` 分隔段落
- 证据引用使用 `> ...` blockquote格式
- 交叉验证结果使用表格

---

## 十二、质量底线

1. **不可凭空捏造引用** — 每条quote必须可追溯到原始来源
2. **不可忽略矛盾证据** — 发现矛盾必须记录，不可只取有利方
3. **不可混淆分辨率** — 区分"公司级别"和"产品级别"的陈述
4. **不可跳过交叉验证** — 这是最低要求，不是可选项
5. **不可使用过期数据**（>18个月）而不标注"需更新"
