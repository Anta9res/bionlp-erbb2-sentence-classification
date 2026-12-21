"""Verify both annotation passes and freeze an auditable silver standard."""
import csv
import hashlib
import json
from pathlib import Path

from prepare import HERE, RUN, write_json

TASKS = ("a", "b", "r")
TYPES = {"sequence", "copy_number", "fusion", "expression", "other", "unspecified"}
CONTEXTS = {"in_vitro", "animal", "patient", "other", "unspecified"}


def load_pass(number, text_by_id):
    annotations = {}
    for batch in range(1, 22):
        stem = f"p{number}-{batch:02d}"
        batch_data = json.loads((RUN / "masked" / f"{stem}.json").read_text(encoding="utf-8"))
        raw = (RUN / f"{stem}.jsonl").read_text(encoding="utf-8-sig")
        entries = [json.loads(line) for line in raw.splitlines() if line.strip()]
        assert {item["id"] for item in entries} == {item["id"] for item in batch_data}, stem
        for item in entries:
            identifier = item["id"]
            assert identifier not in annotations, (stem, identifier)
            for task in TASKS:
                label, reason, quotes = item[task]
                assert label in (0, 1, "U") and not isinstance(label, bool), (stem, identifier, task)
                assert isinstance(reason, str) and reason.strip(), (stem, identifier, task)
                assert isinstance(quotes, list) and (label != 1 or quotes), (stem, identifier, task)
                for quote in quotes:
                    assert isinstance(quote, str) and quote and quote in text_by_id[identifier], (
                        stem, identifier, task, quote)
            for field, allowed in (("types", TYPES), ("b_context", CONTEXTS), ("r_context", CONTEXTS)):
                assert isinstance(item[field], list) and set(item[field]) <= allowed, (stem, identifier, field)
            annotations[identifier] = item
    assert annotations.keys() == text_by_id.keys()
    return annotations


def load_annotations():
    with (RUN / "row_mapping.csv").open(encoding="utf-8-sig", newline="") as stream:
        mapping = list(csv.DictReader(stream))
    texts = {int(row["sentence_id"]): row["Sentence"] for row in mapping}
    first, second = (load_pass(number, texts) for number in (1, 2))
    return texts, first, second


def audit(texts, first, second):
    records = []
    cross = {task: {x: {y: 0 for y in ("0", "1", "U")} for x in ("0", "1", "U")}
             for task in TASKS}
    for identifier, source in sorted(texts.items()):
        for task in TASKS:
            left, right = first[identifier][task], second[identifier][task]
            cross[task][str(left[0])][str(right[0])] += 1
            if left[0] != right[0]:
                records.append(dict(id=identifier, task=task, text=source, p1=left, p2=right))
    write_json(RUN / "cross_pass_counts.json", cross)
    write_json(RUN / "disagreements.json", records)
    return records


def freeze(texts, first, second, disagreements):
    decisions = json.loads((RUN / "decisions.json").read_text(encoding="utf-8-sig"))
    decision_map = {(item["id"], item["task"]): item for item in decisions}
    expected = {(item["id"], item["task"]) for item in disagreements}
    assert len(decision_map) == len(decisions) and decision_map.keys() == expected
    frozen = []
    for identifier, source in sorted(texts.items()):
        result = dict(id=identifier, tasks={})
        for task in TASKS:
            p1, p2 = first[identifier], second[identifier]
            decision = decision_map.get((identifier, task))
            pick = 1 if decision is None else decision["pick"]
            chosen = {1: p1, 2: p2}.get(pick)
            left, right = p1[task], p2[task]
            if decision is not None:
                assert decision["reason"].strip() and pick in (1, 2, "U")
            if chosen is None:
                label, reason, quotes = "U", decision["reason"], list(dict.fromkeys(left[2] + right[2]))
                metadata = []
            else:
                label, reason, quotes = chosen[task]
                field = "types" if task == "a" else task + "_context"
                metadata = chosen[field] or ["unspecified"] if label == 1 else []
            result["tasks"][task] = dict(
                label=label, reason=reason, evidence=[
                    dict(text=quote, start=source.index(quote), end=source.index(quote) + len(quote))
                    for quote in quotes], metadata=metadata, p1=left[0], p2=right[0],
                adjudication=decision)
        frozen.append(result)
    target = RUN / "frozen_labels.json"
    write_json(target, frozen)
    write_json(RUN / "freeze_manifest.json", {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (target, HERE / "标注指南.md", HERE / "annotation_prompt.txt",
                     RUN / "decisions.json", RUN / "row_mapping.csv", HERE / "rules.json")
    })


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    data = load_annotations()
    disagreements = audit(*data)
    print("Disagreements:", len(disagreements))
    if args.freeze:
        freeze(*data, disagreements)

