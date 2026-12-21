"""Render the numeric LaTeX results tables from saved experiment output."""
import json

from prepare import HERE, PARTS, RUN

NAME = {"train": "训练", "validation": "验证", "test": "测试"}
TASKS = {"a": "改变归属", "b": "敏感/有效", "r": "耐药/无效"}
METHODS = {"majority": "多数类", "rule": "关键词", "lr": "逻辑回归"}
END = r" \\"


def read(name):
    return json.loads((RUN / (name + ".json")).read_text(encoding="utf-8"))


def table(caption, label, columns, headings, rows):
    return "\n".join([
        r"\begin{table}[t]", rf"\caption{{{caption}}}\label{{{label}}}",
        r"\centering\footnotesize\setlength{\tabcolsep}{2.8pt}",
        rf"\begin{{tabular}}{{{columns}}}", r"\toprule",
        " & ".join(headings) + END, r"\midrule",
        *(" & ".join(map(str, row)) + END for row in rows),
        r"\bottomrule", r"\end{tabular}", r"\end{table}",
    ])


def triplet(counts):
    return "/".join(str(counts[key]) for key in ("1", "0", "U"))


def decimal(value):
    return "--" if value is None else f"{value:.3f}"


def main():
    split = read("split_summary")["parts"]
    metrics = read("metrics")["tasks"]
    cross = read("cross_pass_counts")
    spl = table(
        "实际划分规模", "tab:split", "lrrrrr",
        ["集合", "组", "记录", "句", "PMID", "句比例"],
        [[NAME[part], entry["groups"], entry["rows"], entry["sentences"], entry["pmids"],
          f'{100 * entry["sentences"] / 303:.1f}' + r"\%"] for part, entry in split.items()],
    )
    dist = table(
        "参考标签分布（1 / 0 / U）", "tab:distribution", "lccccc",
        ["任务", "训练", "验证", "测试", "全体", "可判定率"],
        [[TASKS[task], *(triplet(data["distribution"][part]) for part in PARTS),
          triplet(data["total"]), f'{data["coverage"] * 100:.1f}' + r"\%"]
         for task, data in metrics.items()],
    )
    agreement = table(
        "两遍AI判读标签交叉计数", "tab:agreement", "lcrrr",
        ["任务", "首遍", "次遍0", "次遍1", "次遍U"],
        [[TASKS[task] if initial == "0" else "", initial,
          *(matrix[initial][second] for second in ("0", "1", "U"))]
         for task, matrix in cross.items() for initial in ("0", "1", "U")],
    )
    performance = []
    for task, data in metrics.items():
        if not data["eligible"]:
            continue
        rows = []
        for method, result in data["test"].items():
            for label in ("1", "0"):
                scores = result["classes"][label]
                matrix = "/".join(str(item) for row in result["confusion"] for item in row)
                rows.append([METHODS[method] if label == "1" else "", label, scores["support"],
                             *(decimal(scores[key]) for key in ("precision", "recall", "f1")),
                             matrix if label == "1" else ""])
        performance.append(table(
            f'{TASKS[task]}测试结果', f"tab:perf-{task}", "lcrrrrr",
            ["方法", "类", "支持数", "P", "R", "$F_1$", "混淆矩阵"], rows,
        ))
    for name, content in (("split-table", spl), ("distribution-table", dist),
                          ("agreement-table", agreement),
                          ("performance-tables", "\n\n".join(performance))):
        (HERE / "源文件" / f"{name}.tex").write_text(content + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

