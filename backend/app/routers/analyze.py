from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.schemas import AnalysisResult, DetectedFood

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
async def analyze(file: Annotated[UploadFile, File()]) -> AnalysisResult:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Allowed types: JPEG, PNG, WebP.",
        )

    # Read in bounded chunks so an oversized upload is rejected without buffering it whole.
    head = await file.read(CHUNK_SIZE)
    if not head:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty file.",
        )

    size = len(head)
    if size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File too large. Maximum size is 10 MB.",
        )

    # The declared content type is client-supplied, so verify the actual bytes match.
    if _sniff_content_type(head) != file.content_type:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="File content does not match a supported image type (JPEG, PNG, WebP).",
        )

    while chunk := await file.read(CHUNK_SIZE):
        size += len(chunk)
        if size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="File too large. Maximum size is 10 MB.",
            )

    # Mock result: the uploaded bytes are intentionally not persisted.
    foods = [
        DetectedFood(name="Grilled chicken breast", confidence=0.92, calories=284.0),
        DetectedFood(name="Steamed broccoli", confidence=0.81, calories=55.0),
    ]
    return AnalysisResult(
        filename=file.filename or "upload",
        content_type=file.content_type,
        foods=foods,
        total_calories=sum(food.calories for food in foods),
    )
