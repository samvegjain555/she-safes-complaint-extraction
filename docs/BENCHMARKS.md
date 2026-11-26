# Benchmark snapshot

## Gold evaluation (before speaker-filter change)

| Measure | Gold | Predicted | Exact matches | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Patient symptom span + label | 274 | 392 | 235 | 0.599 | 0.858 | 0.706 |
| Body-part span + region + laterality | 43 | 54 | 34 | 0.630 | 0.791 | 0.701 |

Severity matched on 224 of 235 exact symptom matches (0.953 accuracy).

## Scope and limitations

- These are the corrected per-record baseline scores from 250 gold records.
- The scores were calculated before the speaker-filter change. No post-filter gold-set scores are reported here.
- 87 additional model predictions matched other-person symptom annotations in the baseline output.
- The gold set contains no negation labels and no complaint dates. Negation false-positive rate and date-relative duration accuracy were not evaluated.
- This is a small project gold set, not clinical validation.
- The assignment's CPU latency target of under 300 ms has not been met or demonstrated. The Colab CPU demo took roughly 12–23 seconds for the example requests recorded during development.
- Peak RAM/VRAM and p50/p95/p99 latency over 200 sequential requests have not been measured.
