# Evaluation and latency results

## Held-out gold review

The full 250-case gold review was scored against the locally running API after the speaker filter was added. The comparison uses exact symptom span plus canonical label, and exact body-part span plus region and laterality.

| Measure | Gold annotations | Predictions | Exact matches | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Patient symptom span + label | 274 | 330 | 235 | 0.712 | 0.858 | 0.778 |
| Body-part span + region + laterality | 43 | 47 | 33 | 0.702 | 0.767 | 0.733 |

Severity matched on 224 of 235 exact symptom matches (0.953 accuracy). There were 35 predictions that matched an annotation for another person, even though they were not matched as patient symptoms; the speaker filter therefore does not eliminate every speaker-attribution error.

The gold set has no negation annotations or complaint dates, so negation and date-relative duration were not scored. The duration value is consequently not a duration benchmark. This is a project gold-set evaluation, not clinical validation.

The pre-speaker-filter baseline had symptom F1 0.706, body-part F1 0.701, and 87 extra predictions matching other-person annotations. These are separate runs; the post-filter run is the current result.

## Sequential API latency and memory

Measured locally on Windows using Python 3.14.10, an AMD64 Family 25 Model 117 (AuthenticAMD) processor with 16 logical processors, and CPU inference. The run used five warm-up requests followed by 200 sequential requests against `POST /api/v1/extract-complaint`. All 200 requests succeeded.

| Measure | Result |
|---|---:|
| Client latency p50 | 3,246 ms |
| Client latency p95 | 3,827 ms |
| Client latency p99 | 4,199 ms |
| Mean client latency | 3,308 ms |
| Model inference p50 / p95 / p99 | 3,243 / 3,822 / 4,194 ms |
| Initial API process RSS | 1,353 MB |
| Peak sampled API process RSS | 1,990 MB |

RSS was sampled after each request, so the reported peak is a sampled value rather than a guaranteed operating-system peak. This is a sequential local CPU benchmark, not a production load test. The CPU target of under 300 ms is not met. GPU performance has not been benchmarked.

Reproduce with the API running and the local environment activated:

```powershell
python scripts/benchmark_api.py --count 200 --warmup 5
```

The command writes the detailed result to `reports/latency_benchmark_200.json`.

## Reproduce gold evaluation

With the local API running, and the human-reviewed gold JSONL available at `SheSafes/data/gold_review_250.jsonl`, run:

```powershell
python scripts/evaluate_gold_api.py
```

The script saves resumable predictions in `reports/gold_eval_post_filter_predictions.jsonl` and the summary in `reports/gold_evaluation_post_filter.json`. It sends only the supplied test complaints to the local API and does not train on the gold set.

## Limitations

- The model is a prototype for structuring complaint text; do not use it to diagnose or recommend treatment.
- A small held-out gold set cannot establish clinical safety or general performance across populations and writing styles.
- Some speaker-attribution errors remain, and date-relative duration and negation have not been quantitatively evaluated.
- Local CPU latency is far above the assignment's 300 ms target; no hosted or production load test has been conducted.
