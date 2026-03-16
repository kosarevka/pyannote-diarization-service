"""
Pyannote Diarization Service
REST API for pyannote/speaker-diarization-3.1 model.
"""

import os
import tempfile
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.responses import JSONResponse
from pyannote.audio import Pipeline
import torch
import torchaudio

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pyannote-diarization-service")

# ---------------------------------------------------------------------------
# Global pipeline reference (loaded once at startup)
# ---------------------------------------------------------------------------
pipeline: Pipeline | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the diarization pipeline on startup."""
    global pipeline

    hf_token = os.environ.get("HF_TOKEN")
    if not hf_token:
        raise RuntimeError(
            "HF_TOKEN environment variable is required. "
            "Get one at https://huggingface.co/settings/tokens"
        )

    logger.info("Loading pyannote/speaker-diarization-3.1 pipeline …")
    pipeline = Pipeline.from_pretrained(
        "pyannote/speaker-diarization-3.1",
        use_auth_token=hf_token,
    )

    # Force CPU (no GPU required)
    pipeline.to(torch.device("cpu"))
    logger.info("Pipeline loaded successfully (CPU mode).")

    yield  # app is running

    logger.info("Shutting down.")


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Pyannote Diarization Service",
    description="REST API for pyannote speaker-diarization-3.1",
    version="1.0.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------
@app.get("/health")
async def health():
    """Readiness probe — returns 200 when the model is loaded."""
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Model not loaded yet")
    return {"status": "ok", "model": "pyannote/speaker-diarization-3.1", "device": "cpu"}


# ---------------------------------------------------------------------------
# Diarization endpoint
# ---------------------------------------------------------------------------
SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".webm"}


@app.post("/diarize")
async def diarize(
    file: UploadFile = File(..., description="Audio file to diarize"),
    num_speakers: int | None = Query(None, description="Known number of speakers (optional)"),
    min_speakers: int | None = Query(None, description="Minimum number of speakers (optional)"),
    max_speakers: int | None = Query(None, description="Maximum number of speakers (optional)"),
):
    """
    Run speaker diarization on an uploaded audio file.

    Returns a list of segments, each with a speaker label and start/end times.
    """
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Model not loaded yet")

    # Validate file extension
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    # Save uploaded file to a temp path (pyannote needs a file path)
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        logger.info(
            "Diarizing '%s' (%.1f MB) …",
            file.filename,
            len(content) / (1024 * 1024),
        )

        # Build pipeline kwargs
        kwargs = {}
        if num_speakers is not None:
            kwargs["num_speakers"] = num_speakers
        if min_speakers is not None:
            kwargs["min_speakers"] = min_speakers
        if max_speakers is not None:
            kwargs["max_speakers"] = max_speakers

        # Run diarization
        diarization = pipeline(tmp_path, **kwargs)

        # Convert to JSON-serializable segments
        segments = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            segments.append(
                {
                    "speaker": speaker,
                    "start": round(turn.start, 3),
                    "end": round(turn.end, 3),
                }
            )

        logger.info("Done — %d segments found.", len(segments))

        return JSONResponse(
            content={
                "filename": file.filename,
                "num_segments": len(segments),
                "segments": segments,
            }
        )

    except Exception as e:
        logger.exception("Diarization failed")
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # Clean up temp file
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
