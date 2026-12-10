from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.dependencies import get_analyzer
from app.schemas import AnalysisResult
from app.services.analysis import NutritionAnalyzer
from app.services.errors import AnalysisError, NotFoodImageError

router = APIRouter(prefix="/api/v1", tags=["analysis"])

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
CHUNK_SIZE = 1024 * 1024


def _sniff_content_type(head: bytes) -> str | None:
    """Identify an image type from its leading bytes, ignoring the declared type."""
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(head) >= 12 and head[0:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


@router.post("/analyze", response_model=AnalysisResult)
async def analyze(
    file: Annotated[UploadFile, File()],
    analyzer: Annotated[NutritionAnalyzer, Depends(get_analyzer)],
) -> AnalysisResult:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Allowed types: JPEG, PNG, WebP.",
        )

    # Read in bounded chunks so an oversized upload is rejected without buffering it whole.
    buffer = bytearray()
    while chunk := await file.read(CHUNK_SIZE):
        buffer.extend(chunk)
        if len(buffer) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="File too large. Maximum size is 10 MB.",
            )

    image = bytes(buffer)
    if not image:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file.",
        )

    # The declared content type is client-supplied, so verify the actual bytes match.
    if _sniff_content_type(image[:16]) != file.content_type:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File content does not match a supported image type (JPEG, PNG, WebP).",
        )

    try:
        return await run_in_threadpool(
            analyzer.analyze,
            image=image,
            content_type=file.content_type,
            filename=file.filename or "upload",
        )
    except NotFoodImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except AnalysisError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Analysis failed: {exc}",
        ) from exc
