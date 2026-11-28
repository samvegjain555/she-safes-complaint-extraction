"""Score the local API against the held-out, human-reviewed gold JSONL."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import time

import requests


def norm(value: object) -> str:
    return " ".join(str(value or "").casefold().split())


def counts_for(items: list[tuple]) -> Counter:
    return Counter(items)


def score(tp: int, predicted: int, gold: int) -> dict[str, float | int]:
    precision = tp / predicted if predicted else 0.0
    recall = tp / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "gold": gold,
        "predicted": predicted,
        "exact_matches": tp,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--gold", default="SheSafes/data/gold_review_250.jsonl")
    parser.add_argument(
        "--predictions", default="reports/gold_eval_post_filter_predictions.jsonl"
    )
    parser.add_argument("--report", default="reports/gold_evaluation_post_filter.json")
    args = parser.parse_args()

    gold_path = Path(args.gold)
    predictions_path = Path(args.predictions)
    gold_rows = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line]
    saved: dict[str, dict] = {}
    if predictions_path.exists():
        for line in predictions_path.read_text(encoding="utf-8").splitlines():
            if line:
                item = json.loads(line)
                saved[item["id"]] = item["prediction"]

    session = requests.Session()
    health = session.get(f"{args.url}/health", timeout=30)
    health.raise_for_status()
    if not health.json().get("model_ready"):
        raise SystemExit("API health check says the models are not ready.")

    missing = [row for row in gold_rows if row["id"] not in saved]
    predictions_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    with predictions_path.open("a", encoding="utf-8") as output:
        for index, row in enumerate(missing, start=1):
            payload = {
                "complaint_date": row.get("complaint_date") or date.today().isoformat(),
                "description": row["description"],
            }
            response = session.post(
                f"{args.url}/api/v1/extract-complaint",
                json=payload,
                timeout=120,
            )
            response.raise_for_status()
            prediction = response.json()
            output.write(json.dumps({"id": row["id"], "prediction": prediction}, ensure_ascii=False) + "\n")
            output.flush()
            saved[row["id"]] = prediction
            if index % 10 == 0 or index == len(missing):
                print(f"Processed {len(saved)}/{len(gold_rows)} gold cases", flush=True)

    symptom_tp = symptom_predicted = symptom_gold = 0
    body_tp = body_predicted = body_gold = 0
    severity_correct = severity_matched = 0
    other_person_extra_matches = 0

    for row in gold_rows:
        prediction = saved[row["id"]]
        gold_symptoms = counts_for(
            (norm(item["text_span"]), norm(item["canonical"]))
            for item in row.get("symptoms", [])
        )
        pred_symptoms = counts_for(
            (norm(item["raw_span"]), norm(item["symptom_name"]))
            for item in prediction.get("symptoms", [])
        )
        symptom_gold += sum(gold_symptoms.values())
        symptom_predicted += sum(pred_symptoms.values())
        symptom_tp += sum((gold_symptoms & pred_symptoms).values())

        gold_severity = Counter(
            (norm(item["text_span"]), norm(item["canonical"]), norm(item.get("severity")))
            for item in row.get("symptoms", [])
        )
        pred_severity = Counter(
            (norm(item["raw_span"]), norm(item["symptom_name"]), norm(item.get("severity")))
            for item in prediction.get("symptoms", [])
        )
        for span_label in gold_symptoms.keys() & pred_symptoms.keys():
            matched = min(gold_symptoms[span_label], pred_symptoms[span_label])
            severity_matched += matched
            gold_sev = Counter({severity: count for (span, label, severity), count in gold_severity.items() if (span, label) == span_label})
            pred_sev = Counter({severity: count for (span, label, severity), count in pred_severity.items() if (span, label) == span_label})
            severity_correct += sum((gold_sev & pred_sev).values())

        gold_parts = counts_for(
            (norm(item["text_span"]), norm(item["region"]), norm(item["laterality"]))
            for item in row.get("body_parts", [])
        )
        pred_parts = counts_for(
            (norm(item["raw_span"]), norm(item["region"]), norm(item["laterality"]))
            for item in prediction.get("affected_body_parts", [])
        )
        body_gold += sum(gold_parts.values())
        body_predicted += sum(pred_parts.values())
        body_tp += sum((gold_parts & pred_parts).values())

        other_person = counts_for(
            (norm(item["text_span"]), norm(item["canonical"]))
            for item in row.get("other_person_symptoms", [])
        )
        other_person_extra_matches += sum(((pred_symptoms - gold_symptoms) & other_person).values())

    elapsed = round(time.perf_counter() - start, 2)
    report = {
        "evaluation": "post-speaker-filter gold evaluation",
        "gold_cases": len(gold_rows),
        "predictions_saved": len(saved),
        "symptoms_exact_span_and_label": score(symptom_tp, symptom_predicted, symptom_gold),
        "body_parts_exact_span_region_laterality": score(body_tp, body_predicted, body_gold),
        "severity_accuracy_on_matched_symptoms": {
            "correct": severity_correct,
            "matched": severity_matched,
            "accuracy": round(severity_correct / severity_matched, 4) if severity_matched else None,
        },
        "extra_predictions_matching_other_person_gold": other_person_extra_matches,
        "negation_and_duration": "not scored: gold set has no negation labels or complaint dates",
        "prediction_run_seconds_this_invocation": elapsed,
        "caveat": "Project gold-set evaluation only; not clinical validation.",
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Saved report: {report_path}")


if __name__ == "__main__":
    main()
