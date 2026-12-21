"""Export test disagreements and the linked evidence catalogue."""
import csv
import json
from collections import defaultdict

from prepare import RUN, write_csv, write_json


def read_rows(name):
    with (RUN / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    mapping = read_rows("row_mapping.csv")
    by_id = {int(row["sentence_id"]): row for row in mapping}
    frozen = {item["id"]: item["tasks"] for item in
              json.loads((RUN / "frozen_labels.json").read_text(encoding="utf-8"))}
    predictions = {(int(row["id"]), row["task"]): row for row in read_rows("predictions.csv")}
    cases = []
    for (identifier, task), prediction in predictions.items():
        if prediction["scored"] != "1":
            continue
        methods = [name for name in ("rule", "lr") if prediction[name] != prediction["reference"]]
        if methods:
            row = by_id[identifier]
            cases.append(dict(id=identifier, task=task, methods=methods,
                              reference=prediction["reference"], rule=prediction["rule"],
                              lr=prediction["lr"], pmid=row["PMID"], text=row["Sentence"],
                              reason=frozen[identifier][task]["reason"]))
    write_json(RUN / "test_disagreements.json", sorted(cases, key=lambda x: (x["id"], x["task"])))

    links = defaultdict(lambda: dict(rows=set(), pmids=set()))
    for row in mapping:
        link = links[(row["Cancer"], int(row["sentence_id"]))]
        link["rows"].add(int(row["row_id"]))
        link["pmids"].add(row["PMID"])
    catalogue = []
    cancers = defaultdict(lambda: dict(ids=set(), pmids=set()))
    for (cancer, identifier), link in sorted(links.items()):
        text = by_id[identifier]["Sentence"]
        entry = dict(cancer=cancer, id=identifier, split=by_id[identifier]["split"],
                     pmids="|".join(sorted(link["pmids"])),
                     original_rows="|".join(map(str, sorted(link["rows"]))), sentence=text)
        for task, label in frozen[identifier].items():
            entry[f"{task}_ref"] = label["label"]
            entry[f"{task}_context"] = "|".join(label["metadata"])
            entry[f"{task}_evidence"] = " | ".join(item["text"] for item in label["evidence"])
            entry[f"{task}_rule"] = predictions.get((identifier, task), {}).get("rule", "")
            entry[f"{task}_lr"] = predictions.get((identifier, task), {}).get("lr", "")
        catalogue.append(entry)
        cancers[cancer]["ids"].add(identifier)
        cancers[cancer]["pmids"].update(link["pmids"])
    write_csv(RUN / "cancer_evidence.csv", catalogue[0].keys(), catalogue)
    distribution = []
    for cancer, units in cancers.items():
        row = dict(cancer=cancer, sentences=len(units["ids"]), pmids=len(units["pmids"]))
        row.update({task + "_positive": sum(frozen[sid][task]["label"] == 1 for sid in units["ids"])
                    for task in ("a", "b", "r")})
        distribution.append(row)
    distribution.sort(key=lambda item: (-item["sentences"], item["cancer"]))
    write_csv(RUN / "cancer_counts.csv", distribution[0].keys(), distribution)


if __name__ == "__main__":
    main()

