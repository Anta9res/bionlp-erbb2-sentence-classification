"""Replicate the v1.1 split and emit masked annotation inputs."""
import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
RUN = HERE / "实验记录"
SOURCE = HERE.parents[1] / "CancerAlterome-query-download.tsv"
SEED = 42
PARTS = ("train", "validation", "test")


def write_csv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    assert len(rows) == 315 and all(all(row.values()) for row in rows)
    parents = list(range(len(rows)))

    def root(index):
        while parents[index] != index:
            index = parents[index]
        return index

    seen = {}
    sentence_ids = {}
    for index, row in enumerate(rows):
        sentence_ids.setdefault(row["Sentence"], len(sentence_ids) + 1)
        for field in ("PMID", "Sentence"):
            earlier = seen.setdefault((field, row[field]), index)
            parents[root(index)] = root(earlier)

    groups = defaultdict(list)
    for index in range(len(rows)):
        groups[root(index)].append(index)
    ordered = sorted(groups.values(), key=min)
    size = len(ordered)
    order = np.random.default_rng(SEED).permutation(size)
    train_end = size * 6 // 10
    validation_end = train_end + size * 2 // 10
    slices = np.split(order, [train_end, validation_end])

    mapped = []
    subsets = {}
    stats = {}
    seen_pmids, seen_sentences = set(), set()
    for name, group_indices in zip(PARTS, slices):
        subset = []
        for group_index in group_indices:
            for index in ordered[group_index]:
                row = rows[index]
                record = dict(row_id=index + 1, group_id=int(group_index + 1),
                              sentence_id=sentence_ids[row["Sentence"]], split=name, **row)
                mapped.append(record)
                subset.append(record)
        sentences = {row["sentence_id"]: row["Sentence"] for row in subset}
        pmids = {row["PMID"] for row in subset}
        assert seen_pmids.isdisjoint(pmids) and seen_sentences.isdisjoint(sentences)
        seen_pmids.update(pmids)
        seen_sentences.update(sentences)
        subsets[name] = sentences
        stats[name] = dict(groups=len(group_indices), rows=len(subset),
                           sentences=len(sentences), pmids=len(pmids))

    assert (len(seen_sentences), len(seen_pmids)) == (303, 266)
    pilot_ids = sorted(np.random.default_rng(SEED).choice(
        sorted(subsets["train"]), size=30, replace=False).tolist())
    RUN.mkdir(exist_ok=True)
    mapped.sort(key=lambda row: row["row_id"])
    write_csv(RUN / "row_mapping.csv", mapped[0].keys(), mapped)
    write_json(RUN / "split_summary.json", dict(seed=SEED, parts=stats,
               pilot_ids=pilot_ids, sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
               python=sys.version.split()[0], numpy=np.__version__))
    masked = RUN / "masked"
    masked.mkdir(exist_ok=True)
    for pass_index, seed in [(1, 101), (2, 202)]:
        # Annotation order does not depend on split membership. IDs remain stable.
        items = sorted(sentence_ids.items(), key=lambda pair: pair[1])
        order = np.random.default_rng(seed).permutation(len(items))
        for batch_index, start in enumerate(range(0, len(items), 15), start=1):
            batch = [items[index] for index in order[start:start + 15]]
            write_json(masked / f"p{pass_index}-{batch_index:02d}.json",
                       [dict(id=identifier, text=text) for text, identifier in batch])


if __name__ == "__main__":
    main()

