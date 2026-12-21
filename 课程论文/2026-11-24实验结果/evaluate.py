"""Run the frozen rule and supervised baselines and export all scored cases."""
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.pipeline import make_pipeline
import warnings

from freeze import TASKS
from prepare import HERE, PARTS, RUN, write_csv, write_json

ALIASES = re.compile(r"(?<!\w)(?:c-erbB-2|ERBB-2|HER-2|HER2)(?!\w)", re.I)
SEGMENTS = re.compile(r"[.;?!]+")
WORDS = re.compile(r"\b\w+\b")
RULE_KEYS = {"a": "alteration", "b": "benefit", "r": "resistance"}
LABELS = [0, 1]
THRESHOLDS = {"train": 5, "validation": 2, "test": 2}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def complete_terms(terms):
    escaped = [re.escape(term.lower()).replace(r"\ ", r"\s+")
               for term in sorted(set(terms), key=lambda word: (-len(word), word))]
    return re.compile(r"(?<!\w)(?:" + "|".join(escaped) + r")(?!\w)")


def rule_predict(task, sentence, pattern, therapy, negation, window):
    for segment in SEGMENTS.split(sentence.lower()):
        if re.search(r"\berbb2\b", segment) is None:
            continue
        if task != "a" and therapy.search(segment) is None:
            continue
        for found in pattern.finditer(segment):
            previous = WORDS.findall(segment[:found.start()])[-window:]
            if not negation.intersection(previous):
                return 1
    return 0


def estimator():
    return make_pipeline(
        TfidfVectorizer(lowercase=True, analyzer="word", token_pattern=r"(?u)\b\w\w+\b",
                        ngram_range=(1, 2), stop_words=None, min_df=1, max_df=1.0,
                        max_features=None, norm="l2", use_idf=True, smooth_idf=True,
                        sublinear_tf=False),
        LogisticRegression(C=1, class_weight="balanced", max_iter=1000, solver="lbfgs",
                           penalty="l2", tol=1e-4, fit_intercept=True, random_state=42),
    )


def metrics(truth, predictions):
    precision, recall, f1, support = precision_recall_fscore_support(
        truth, predictions, labels=LABELS, zero_division=np.nan)
    classes = {}
    for index, label in enumerate(LABELS):
        classes[str(label)] = dict(
            precision=None if np.isnan(precision[index]) else float(precision[index]),
            recall=None if np.isnan(recall[index]) else float(recall[index]),
            f1=None if np.isnan(f1[index]) else float(f1[index]), support=int(support[index]),
        )
    return dict(classes=classes, confusion=confusion_matrix(truth, predictions, labels=LABELS).tolist())


def main():
    manifest = read_json(RUN / "freeze_manifest.json")
    for filename, expected in manifest.items():
        path = HERE / filename
        if not path.exists():
            path = RUN / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, filename
    with (RUN / "row_mapping.csv").open(encoding="utf-8-sig", newline="") as stream:
        mapping = list(csv.DictReader(stream))
    records = {int(row["sentence_id"]): row for row in mapping}
    texts = {identifier: ALIASES.sub("ERBB2", row["Sentence"])
             for identifier, row in records.items()}
    labeled = {row["id"]: row["tasks"] for row in read_json(RUN / "frozen_labels.json")}
    assert labeled.keys() == records.keys()
    rules = read_json(HERE / "rules.json")
    therapy = complete_terms(rules["treatment"])
    negation = set(rules["negation"])
    summary = {}
    output = []
    warnings.simplefilter("error", ConvergenceWarning)
    for task in TASKS:
        labels = {identifier: row[task]["label"] for identifier, row in labeled.items()}
        partitions = {part: [sid for sid in sorted(records) if records[sid]["split"] == part]
                      for part in PARTS}
        distribution = {part: Counter(str(labels[sid]) for sid in identifiers)
                        for part, identifiers in partitions.items()}
        eligible = all(distribution[part][str(label)] >= THRESHOLDS[part]
                       for part in PARTS for label in LABELS)
        total = Counter(map(str, labels.values()))
        stats = dict(distribution={part: {key: distribution[part][key] for key in ("0", "1", "U")}
                                   for part in PARTS},
                     total={key: total[key] for key in ("0", "1", "U")},
                     coverage=(total["0"] + total["1"]) / len(records),
                     eligible=eligible)
        summary[task] = stats
        if not eligible:
            continue
        train = [sid for sid in partitions["train"] if labels[sid] != "U"]
        test = [sid for sid in partitions["test"] if labels[sid] != "U"]
        majority = int(distribution["train"]["1"] > distribution["train"]["0"])
        pattern = complete_terms(rules[RULE_KEYS[task]])
        model = estimator().fit([texts[sid] for sid in train], [labels[sid] for sid in train])
        ordered_ids = sorted(records)
        lr = dict(zip(ordered_ids, model.predict([texts[sid] for sid in ordered_ids]).tolist()))
        rule = {sid: rule_predict(task, texts[sid], pattern, therapy, negation, rules["window"])
                for sid in ordered_ids}
        predicted = dict(majority=dict.fromkeys(ordered_ids, majority), rule=rule, lr=lr)
        stats["test"] = {name: metrics([labels[sid] for sid in test],
                                       [predictions[sid] for sid in test])
                         for name, predictions in predicted.items()}
        for sid in ordered_ids:
            output.append(dict(id=sid, split=records[sid]["split"], task=task,
                               reference=labels[sid], scored=int(sid in test),
                               **{name: values[sid] for name, values in predicted.items()}))
    write_json(RUN / "metrics.json", dict(sklearn=sklearn.__version__, tasks=summary))
    write_csv(RUN / "predictions.csv", ["id", "split", "task", "reference", "scored",
                                       "majority", "rule", "lr"], output)
    for task, stats in summary.items():
        print(task, stats)


if __name__ == "__main__":
    main()

