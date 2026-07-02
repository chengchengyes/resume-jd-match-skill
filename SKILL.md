---
name: resume-jd-match
description: >
  数据驱动的求职工具链：简历录入 → 结构化存储 → JD 多维评分 → 可视化 HTML 简历 + 匹配报告 + PDF。
  当用户粘贴一段 JD 并希望分析岗位匹配度、优化/润色简历、或做投递准备时触发。
  触发词："帮我匹配""匹配 JD""分析这个岗位""帮我改简历""润色简历""投这个岗位""录入简历""更新简历"等。
  不触发：纯 prompt 改写；与简历无关的 PPT/PDF 生成。
---

# Resume ↔ JD 匹配与优化（数据驱动版）

**核心转变**：简历不再是一份 docx 文件，而是一套结构化数据。所有产出（HTML 简历、PDF、匹配报告）都从数据生成，通过 git 管理版本。

> 脚本目录：`~/.config/opencode/skills/resume-jd-match/scripts/`
> 参考目录：`~/.config/opencode/skills/resume-jd-match/references/`

## 数据架构

```
{工作目录}/data/
  profiles/{人名}/
    profile.json          # 个人信息 + 技能 + 教育 + 工作经历
    projects.json         # 项目经历列表（每个项目有独立 ID）
    jd_scores/
      {jd_id}.json        # 单个 JD 的评分（含每个项目 0-100 分）
  .git/                   # 版本管理
```

## 核心原则（不变）

1. **不虚构**：只基于原文做客观延伸，绝不新增原文没有的项目/客户/数字
2. **先问后改**：不明确处用 `question` 工具确认后再写入
3. **可解释**：所有评分附依据（命中关键词、能力映射）
4. **格式保真**：HTML 简历保持专业排版，A4 友好，1-3 页

## 工作流程

### 阶段 0：简历录入（首次或更新）

用户提供 .docx 简历 → 用 `scripts/data_manager.py ingest` 录入：

```bash
python scripts/data_manager.py ingest --src <简历.docx> --name <人名> --data-dir ./data
```

脚本自动解析：个人信息、技能（含等级）、项目经历（STAR 结构 + 自动标签提取）、工作经历、教育经历。录入后数据持久化，后续所有阶段直接从数据取用。

用 `data_manager.py show <人名>` 验证录入结果。如需补充或修改项目，直接编辑 `projects.json`。

### 阶段 1：JD 解析 → 读 `references/jd-analyzer.md`

清洗 JD 噪声，提取结构化字段（岗位/公司/必备技能/加分项/关键词）。

### 阶段 2：多维匹配评分 → 读 `references/resume-matcher.md`

从 `projects.json` 读取项目，逐个与 JD 做匹配评分（0-100）。产出评分 JSON：

```json
{
  "jd_id": "<company-position-level slug>",
  "company": "...", "position": "...", "level": "...",
  "overall_score": 84,
  "dimensions": {
    "required_skills": {"score": 96, "weight": 0.4},
    "responsibilities": {"score": 97, "weight": 0.3},
    "bonus": {"score": 33, "weight": 0.2},
    "soft_skills": {"score": 95, "weight": 0.1}
  },
  "project_scores": {
    "p001": {"score": 95, "matched": ["AI Agent", "RAG"], "reason": "..."},
    "p002": {"score": 78, "matched": ["RAG"], "reason": "..."}
  },
  "keywords": {"hits": [...], "misses": [...]},
  "categories": [
    {"title": "一、AI Agent 与智能化落地", "project_ids": ["p001", "p002"]},
    {"title": "二、AI 应用与数据驱动交付", "project_ids": ["p003"]}
  ]
}
```

保存到数据层：`data_manager.py save-scores --name <人名> --jd <scores.json>`

### 阶段 3：重组 + 增强 → 读 `references/resume-advisor.md`

基于评分产出：JD 能力凝练、项目分类（2-3 大类）、重组方案、增强建议（每处 ≥3 条草稿）。不明确处用 `question` 集中提问。

### 阶段 4：生成产出物（简历 + 报告，职责分离）

**两条独立产线，从同一份数据生成，互不污染：**

#### A. 简历（给 HR 看）→ `html_resume_gen.py`

```bash
python scripts/html_resume_gen.py --name <人名> --data-dir ./data --jd <jd_id> --out output/resume.html
```

简历职责：**美观、专业、信息密集**。不含任何匹配度分析图表。
JD 优化是无形的：项目按匹配度重排 + 分类归拢 + 描述关键词增强。看起来就是一份精心排版的专业简历。

#### B. 匹配报告（给自己看）→ `html_report_gen.py`

```bash
python scripts/html_report_gen.py --name <人名> --data-dir ./data --jd <jd_id> --out output/report.html
```

报告职责：**数据可视化、匹配度分析**。这是你的求职决策仪表盘。
包含：整体匹配环形图、维度评分条、能力雷达图、项目评分卡片、关键词命中云图、差距与风险分析。

### 阶段 5：渲染 PDF

```bash
# 简历 HTML → PDF
python scripts/html_to_pdf.py output/resume.html --out output/resume.pdf
# 报告 HTML → PDF
python scripts/html_to_pdf.py output/report.html --out output/report.pdf
```

### 阶段 6：Git 版本管理

```bash
python scripts/data_manager.py git-init --data-dir ./data       # 首次初始化
python scripts/data_manager.py git-save "智链科技-AIAgent-P6 评分" --data-dir ./data
```

每次评分或简历更新后自动提交，便于追溯变更历史。

## 输出目录

```
output/{公司-部门-岗位-层级}/
  ├── optimized_resume.html    ← 专业简历 HTML（美观，给HR看）
  ├── optimized_resume.pdf     ← PDF 版
  ├── match_report.html        ← 可视化报告 HTML（图表，给自己看）
  └── match_report.pdf         ← 报告 PDF
```

## 验收自检

- [ ] 录入数据完整（profile.json + projects.json 可 `show` 验证）
- [ ] 每个项目有 0-100 评分且附依据
- [ ] HTML 简历 A4 排版正常，1-3 页
- [ ] JD 优化版含评分徽章 + 分类重排 + 匹配概览图
- [ ] 不明确内容已提问确认
- [ ] 数据已 git 提交
