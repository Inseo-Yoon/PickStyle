from pydantic import BaseModel


class AnalyzeItemOut(BaseModel):
    category: str
    bbox: list[float]
    confidence: float
    class_name: str | None = None


class AnalyzeResponse(BaseModel):
    """업로드 이미지 저장 경로(IMAGE_DIR 기준 상대) + YOLO 감지 결과"""
    image_url: str
    items: list[AnalyzeItemOut]
