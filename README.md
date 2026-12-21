# BioNLP 课程项目：基于 Cancer-Alterome 的 ERBB2 跨癌种证据句分类

生物医学 NLP 课程项目（BIBM 双栏格式论文）。研究问题：**单独给出一条文献检索证据句，基础文本分类方法能否判断该遗传改变是否归于 ERBB2，以及句子是否明确描述了 ERBB2 相关对象的治疗敏感/耐药反应。**

## 摘要式介绍

- **数据**：通过 Cancer-Alterome 平台按 ERBB2 检索并下载原始证据（315 条记录 → 去重后 303 个分类样本、266 个 PMID、23 个癌种），原始查询结果见 [`CancerAlterome-query-download.tsv`](CancerAlterome-query-download.tsv)；
- **标签体系**：定义改变归属（attributed / not-attributed / uncertain）与治疗反应（sensitive / resistant / uncertain）两类句子级标签，保留不确定标签 U；
- **银标准构建**：用大语言模型（LLM）按标注指南生成银标准标签，标注提示词见 [`课程论文/2026-11-24实验结果/annotation_prompt.txt`](课程论文/2026-11-24实验结果/annotation_prompt.txt)；
- **对照方法**：多数类基线、关键词规则（`rules.json`）与 TF-IDF + 逻辑回归；
- **可溯源性**：每个样本可回查对应 PMID、癌种与原始行号，跨癌种统计描述检索证据覆盖。

## 论文版本演进

| 版本 | 说明 | 入口 |
|---|---|---|
| 2026-09-24 | 中文研究设想 | [main.pdf](课程论文/2026-09-24研究设想/main.pdf) |
| 2026-10-21 | 实验设计（含标注指南、实施说明） | [main.pdf](课程论文/2026-10-21实验设计/main.pdf) |
| 2026-11-24 | 实验结果版（附完整实验代码与复现说明） | [main.pdf](课程论文/2026-11-24实验结果/main.pdf) |
| 2026-12-10 | 提交定稿 | [main.pdf](课程论文/2026-12-10提交定稿/main.pdf) |

## 实验代码

在 [`课程论文/2026-11-24实验结果/`](课程论文/2026-11-24实验结果/) 下：

```text
prepare.py            # 数据准备：解析 TSV、去重、构造分类样本
evaluate.py           # 分类评估
freeze.py             # 结果固化
make_tables.py        # 生成论文表格
export_evidence.py    # 导出证据明细
rules.json            # 关键词规则基线配置
annotation_prompt.txt # LLM 银标准标注提示词
运行与复核.md          # 复现说明
```

每个论文版本文件夹内的 `build.ps1` 为本机 LaTeX 编译入口，`源文件/` 内含完整 LaTeX 源码，编译成功后更新同目录 `main.pdf`。

## 仓库范围说明

课程课件、老师批注、Brown 语料等原始数据与内部材料不随仓库分发；本仓库收录论文源文件、实验代码与可公开的项目文档。

## 环境

- LaTeX（IEEEtran 模板）编译论文；
- 实验代码：Python 3.x（`pandas`、`scikit-learn` 等）。
