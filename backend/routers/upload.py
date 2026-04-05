import os
import uuid
from fastapi import APIRouter, File, HTTPException, UploadFile

from config import settings
from schemas.upload import AnalyzeResponse, AnalyzeItemOut
from services.yolo_service import detect_items

router = APIRouter(prefix="/api/upload", tags=["upload"])

ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
MAX_BYTES = 15 * 1024 * 1024


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_image(file: UploadFile = File(...)):
    """
    새 사진 업로드 시에만 호출: 서버에 임시 저장 후 CPU로 YOLO 분석.
    """
    ct = (file.content_type or "").split(";")[0].strip().lower()
    ext = ALLOWED_TYPES.get(ct)
    if not ext:
        raise HTTPException(
            status_code=400,
            detail="JPEG, PNG, WEBP 이미지만 업로드할 수 있습니다.",
        )

    raw = await file.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="파일 크기는 15MB 이하여야 합니다.")

    rel_dir = "user_uploads"
    out_dir = os.path.join(settings.IMAGE_DIR, rel_dir)
    os.makedirs(out_dir, exist_ok=True)
    fname = f"{uuid.uuid4().hex}{ext}"
    full_path = os.path.join(out_dir, fname)

    try:
        with open(full_path, "wb") as f:
            f.write(raw)
        detections = detect_items(full_path)
    except Exception as e:
        if os.path.isfile(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass
        raise HTTPException(status_code=500, detail=f"이미지 분석 실패: {e!s}") from e

    items = [
        AnalyzeItemOut(
            category=d["category"],
            bbox=d["bbox"],
            confidence=d["confidence"],
            class_name=d.get("class_name"),
        )
        for d in detections
    ]
    image_url = f"{rel_dir}/{fname}"
    return AnalyzeResponse(image_url=image_url, items=items)
