"""FastAPI application for the She Safes complaint extraction prototype."""

from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.inference import ComplaintExtractor
from app.schemas import ExtractRequest, ExtractResponse, HealthResponse


ROOT = Path(__file__).resolve().parents[1]
extractor: ComplaintExtractor | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global extractor
    extractor = ComplaintExtractor(
        gliner_path=os.getenv(
            "SHESAFES_GLINER_PATH",
            str(ROOT / "models" / "gliner_tracka_span_v2" / "checkpoint-3264"),
        ),
        severity_path=os.getenv(
            "SHESAFES_SEVERITY_PATH",
            str(ROOT / "models" / "tracka_severity_v3_weighted"),
        ),
        training_data_path=os.getenv(
            "SHESAFES_TRAIN_DATA",
            str(ROOT / "data" / "model_train_pairs_tracka_v4.jsonl"),
        ),
    )
    yield
    extractor = None


app = FastAPI(
    title="She Safes Complaint Extraction API",
    version="0.1.0",
    description="Prototype that structures a patient complaint; it does not diagnose.",
    lifespan=lifespan,
)


@app.get("/", include_in_schema=False)
def demo_page() -> FileResponse:
    return FileResponse(ROOT / "app" / "static" / "index.html")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", model_ready=extractor is not None)


@app.post("/api/v1/extract-complaint", response_model=ExtractResponse)
def extract_complaint(request: ExtractRequest) -> ExtractResponse:
    if extractor is None:
        raise HTTPException(status_code=503, detail="Models are not ready")
    return ExtractResponse.model_validate(
        extractor.predict(request.description, request.complaint_date)
    )


# Keep the Colab demo endpoint available for compatibility.
@app.post("/extract", response_model=ExtractResponse)
def extract_complaint_compat(request: ExtractRequest) -> ExtractResponse:
    return extract_complaint(request)
