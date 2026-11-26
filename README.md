# She Safes — Patient Complaint Extraction (Track A)

This project is a prototype that turns a patient's free-text complaint into structured JSON. The prototype uses a GLiNER span-extraction model for symptoms and body parts, a DeBERTa severity classifier, and rule-based handling for negation, duration, body-part normalization, and who is speaking.

## Current status

- The models were trained and evaluated in Google Colab.
- A FastAPI demo was run from Colab and returned JSON.
- This repository now includes a standalone FastAPI entry point, inference module, Docker setup, and a small browser demo. The local API setup has not yet been verified in a fresh environment.
- Trained model weights are not included. They must be downloaded from the project's Google Drive and placed in the folders below before starting the API.
- The Colab URL is temporary and stops working when its runtime stops.
- The original training notebook remains available for the Colab training workflow.

## Run locally

Use Python 3.14.10 (the local setup was checked with this version). Download the trained folders from Google Drive and place them here:

```text
models/
├── gliner_tracka_span_v2/
│   └── checkpoint-3264/   # include GLiNER config, tokenizer files, spm.model, and weights
└── tracka_severity_v3_weighted/  # include config, tokenizer files, spm.model, and weights
```

The label and phrase lookup is built from `data/model_train_pairs_tracka_v4.jsonl`, which is included in this repository. For the provided local GLiNER checkpoint, special-token detection is configured automatically (`class_token_index: -1`, `vocab_size: -1`).

Then install the CPU version of PyTorch and the API dependencies:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch
python -m pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open `http://127.0.0.1:8000/` for the small demo page or `http://127.0.0.1:8000/docs` for Swagger. The API route required by the assignment is `POST /api/v1/extract-complaint`; `GET /health` reports readiness. The earlier Colab route `POST /extract` remains as a compatibility route.

### Docker

After putting the model folders under `models/`, run:

```bash
docker compose up --build
```

The app is then available at `http://127.0.0.1:8000/`. Model files are mounted read-only and are not copied into the image.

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

## Request format

Example request body for `POST /api/v1/extract-complaint`:

```json
{
  "complaint_date": "2026-11-26",
  "description": "I have had a headache for three days."
}
```

The response contains detected patient symptoms, body parts, severity, any extracted duration, and inference metadata.

## Evaluation snapshot

The saved gold-set evaluation was run before the speaker-filter change. It measured patient symptom exact span-and-label F1 of 0.706, body-part exact span/region/laterality F1 of 0.701, and severity accuracy of 0.953 on matched symptoms. These are baseline results, not post-filter metrics. The gold set has no complaint dates or negation annotations, so date-relative duration and negation were not scored. Do not describe these results as a complete clinical validation.

See [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) for the metric details and limitations.

## Data and privacy

This prototype extracts information from text; it does not diagnose or recommend treatment. Use fictional examples for demos. Do not send real patient information to an unapproved service. Do not commit access tokens or model weights. The `data/` directory contains the project's training and annotation artifacts.

## Known gaps against the assignment

- Verify the standalone setup with model files in a fresh environment.
- Run the required 200-request latency benchmark and report p50/p95/p99 and peak memory. The CPU target under 300 ms has not been demonstrated; the recorded Colab CPU examples took roughly 12–23 seconds.
- Re-run the full gold-set evaluation after the speaker filter. The reported gold metrics are pre-filter baseline metrics.
- A local CPU smoke check returned the expected headache JSON. Its single first-request time was about 2.8 seconds; this is not a latency benchmark and does not meet the 300 ms target.
- The gold set contains no complaint dates or negation annotations, so those measures were not scored.
- Add a CPU/GPU memory report and explicit attribute-binding, relaxed-span, and negation false-positive metrics if the gold annotations support them.

## Files

- `SheSafes_TrackA_Encoder.ipynb` — Colab notebook for data preparation, training, evaluation, and API experiments.
- `app/main.py` — FastAPI routes and startup model loading.
- `app/inference.py` — GLiNER/deBERTa inference and rule-based normalization.
- `app/schemas.py` — strict request/response schemas.
- `Dockerfile` and `docker-compose.yml` — local container setup.
- `data/` — annotation and training data artifacts; check sharing rights before publishing.
- `docs/annotation_guide.md` — annotation conventions.
