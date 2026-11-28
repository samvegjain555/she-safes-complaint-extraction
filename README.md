# She Safes — Patient Complaint Extraction (Track A)

This project is a prototype that turns a patient's free-text complaint into structured JSON. The prototype uses a GLiNER span-extraction model for symptoms and body parts, a DeBERTa severity classifier, and rule-based handling for negation, duration, body-part normalization, and who is speaking.

## Current status

- The models were trained and evaluated in Google Colab.
- The FastAPI demo was run from Colab and returned JSON. The standalone API has also been run locally with the trained models on CPU and returned structured JSON.
- This repository includes the FastAPI entry point, inference module, Docker setup, and a small browser demo. The tested local setup works with the model folders installed, but a fresh-machine setup and Docker deployment have not been verified.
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

The 250-case held-out gold review was evaluated after the speaker filter: patient symptom exact span-and-label F1 0.778, body-part exact span/region/laterality F1 0.733, and severity accuracy 0.953 on matched symptoms. The gold set has no complaint dates or negation annotations, so date-relative duration and negation were not scored. These project results are not clinical validation. See [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) for the full methodology and limitations.

The 200-request local CPU benchmark succeeded on all requests, with p50 3.25 s, p95 3.83 s, p99 4.20 s, and peak sampled API-process RSS about 1.99 GB. The assignment's under-300-ms CPU target is not met.

## Data and privacy

This prototype extracts information from text; it does not diagnose or recommend treatment. Use fictional examples for demos. Do not send real patient information to an unapproved service. Do not commit access tokens or model weights. The `data/` directory contains the project's training and annotation artifacts.

## Known gaps against the assignment

- CPU latency remains above the assignment's 300 ms target; GPU inference and production load have not been benchmarked.
- Verify installation on a separate clean machine and verify the Docker setup.
- Speaker attribution still has errors; see the 35 predictions matching other-person annotations in the post-filter gold review.
- The gold set contains no complaint dates or negation labels, so those measures were not scored.
- This is a prototype and has not undergone clinical validation.

## Reproducible evaluation

With the API running locally and the environment activated, reproduce the 200-request benchmark with:

```powershell
python scripts/benchmark_api.py --count 200 --warmup 5
```

Re-run the gold evaluation with `python scripts/evaluate_gold_api.py` when `SheSafes/data/gold_review_250.jsonl` is available locally. Reports and methodology are in `reports/` and [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md).

## Files

- `SheSafes_TrackA_Encoder.ipynb` — Colab notebook for data preparation, training, evaluation, and API experiments.
- `app/main.py` — FastAPI routes and startup model loading.
- `app/inference.py` — GLiNER/deBERTa inference and rule-based normalization.
- `app/schemas.py` — strict request/response schemas.
- `Dockerfile` and `docker-compose.yml` — local container setup.
- `data/` — annotation and training data artifacts; check sharing rights before publishing.
- `docs/annotation_guide.md` — annotation conventions.
