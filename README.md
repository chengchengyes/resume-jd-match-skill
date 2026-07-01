# resume-jd-match

一个 Comate / Claude 技能（Skill）：输入一份 JD（岗位描述）和一份简历文件，产出**求职三件套**——岗位匹配分析报告 + 优化后的简历源文件 + 优化简历 PDF。

## 能做什么

- **JD 解析**：清洗噪声，把职责/要求凝练成核心能力标签（合并同类项）
- **多维匹配评分**：整体匹配度 + 逐项目匹配矩阵 + 关键词命中矩阵，每个分数附依据
- **项目分类与重组**：按能力主线把项目归为 2–3 大类，类内按匹配度排序
- **叙事升级**：把项目描述向 JD 关键能力词靠拢改写
- **格式保真改写**：在原 .docx 上原地改写，保留字体/加粗/排版
- **PDF 渲染**：简历和分析报告都可导出 PDF

## 核心原则

- 不虚构：只基于原文做客观延伸，不造项目/客户/数字
- 先问后改：原文不明确处先向用户提问再写入
- 可解释：所有评分给依据
- 标注来源：每处改写在报告里标注出处

## 目录结构

```
resume-jd-match/
├── SKILL.md              # 主编排：5 阶段流程 + 核心约束
├── references/           # 各阶段方法（按需加载）
│   ├── jd-analyzer.md
│   ├── resume-matcher.md
│   ├── resume-advisor.md
│   ├── resume-rewriter.md
│   └── report-template.md
└── scripts/              # 可执行脚本
    ├── docx_rewrite.py       # 原地改写 docx 段落，保留样式
    ├── docx_reorder.py       # 项目分类重排 + 插入分类小标题
    ├── render_pdf.py         # docx → PDF（LibreOffice）
    └── render_report_pdf.py  # 报告 md → PDF（pandoc + LibreOffice）
```

## 依赖

- Python 3 + `python-docx`（`pip install python-docx`）
- LibreOffice（docx→PDF 渲染）：`brew install --cask libreoffice`
- pandoc（报告 md→PDF）：`brew install pandoc`

## 安装为个人技能

把整个文件夹放到 `~/.comate/skills/resume-jd-match/` 即可。

## 使用

在 Comate 中粘贴一段 JD 并说「帮我匹配这个岗位」「帮我优化简历投这个」等，技能会自动跑完整流程。产出物按 `公司-部门-岗位-序号` 文件夹保存。

## 隐私提醒

本仓库**不包含任何真实简历**。`sample/` 下只有一份脱敏的占位示例，说明输入格式。请勿把含个人隐私的简历提交到公开仓库。
