# She Safes — Patient Complaint Extraction (Track A)

This project is a prototype that turns a patient's free-text complaint into structured JSON. The prototype uses a GLiNER span-extraction model for symptoms and body parts, a DeBERTa severity classifier, and rule-based handling for negation, duration, body-part normalization, and who is speaking.

## Current status

- The models were trained and evaluated in Google Colab.
- A FastAPI demo was run from Colab and returned JSON from `POST /extract`.
- The Colab URL is temporary. It stops working when the Colab runtime stops.
- This repository currently contains the downloaded notebook and data preparation files. It does **not** yet contain a standalone, locally runnable API package or the trained model weights.
- The notebook expects model files in Google Drive. See `SheSafes_TrackA_Encoder.ipynb` for the training and demo workflow.

## Example output

Input: `I have had a headache for three days.`

```json
{
  "affected_body_parts": [],
  "symptoms": [
    {
      "symptom_name": "Headache",
      "raw_span": "headache",
      "severity": "MODERATE",
      "duration_value": 3,
      "duration_unit": "DAYS",
      "confidence": 0.7931
    }
  ],
  "negated_symptoms": [],
  "metadata": {
    "model_version": "gliner_tracka_span_v2 + tracka_severity_v3_weighted + speaker_filter_v1",
    "inference_time_ms": 13322.58,
    "truncated": false
  }
}
```

## Demo API

In the Colab session, open its current `/docs` URL and use `POST /extract`. Example request:

```json
{
  "complaint_date": "2026-11-26",
  "description": "I have had a headache for three days."
}
```

The endpoint URL is session-specific and should not be treated as a permanent deployment.

## Evaluation snapshot

The saved gold-set evaluation was run before the speaker-filter change. It measured patient symptom exact span-and-label F1 of 0.706, body-part exact span/region/laterality F1 of 0.701, and severity accuracy of 0.953 on matched symptoms. These are baseline results, not post-filter metrics. The gold set has no complaint dates or negation annotations, so date-relative duration and negation were not scored. Do not describe these results as a complete clinical validation.

See [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) for the metric details and limitations.

## Data and privacy

Do not commit private patient information, access tokens, or model weights. Keep only data that is approved for sharing. The `data/` directory currently contains source and annotation files; review each file's permission and contents before publishing this repository.

## Next steps before submission

1. Review the notebook and remove exploratory/debug cells that are not needed to reproduce the result.
2. Create a standalone API entry point and dependency file so a reviewer can run the service without Colab.
3. Add the required `/api/v1/extract-complaint` route, or document the `/extract` route if the assignment owner accepts that interface.
4. Re-run the required latency benchmark on CPU and report p50/p95/p99, memory use, and the measured hardware. The current Colab CPU examples take several seconds, so the under-300 ms CPU target has not been demonstrated.
5. Add the model download instructions and a minimal client/demo, then verify the setup from a fresh environment.

## Files

- `SheSafes_TrackA_Encoder.ipynb` — Colab notebook for data preparation, training, evaluation, and API experiments.
- `app/schemas.py` — request/response schema definitions.
- `data/` — annotation and training data artifacts; check sharing rights before publishing.
- `docs/annotation_guide.md` — annotation conventions.
