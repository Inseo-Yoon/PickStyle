"""
CLIP 임베딩 서비스
- 이미지 → 512-dim 벡터 추출
- FeedItem 크롭 영역, Product 이미지 모두 처리
"""
from __future__ import annotations
import numpy as np
from PIL import Image
import torch
from transformers import CLIPProcessor, CLIPModel
from config import settings

_model: CLIPModel | None = None
_processor: CLIPProcessor | None = None


def _load():
    global _model, _processor
    if _model is None:
        _model     = CLIPModel.from_pretrained(settings.CLIP_MODEL_NAME)
        _processor = CLIPProcessor.from_pretrained(settings.CLIP_MODEL_NAME)
        _model.eval()


def embed_image(image: Image.Image) -> list[float]:
    """PIL Image → 512-dim normalized embedding (list[float])"""
    _load()
    inputs = _processor(images=image, return_tensors="pt")
    with torch.no_grad():
        feat = _model.get_image_features(**inputs)
        feat = feat / feat.norm(dim=-1, keepdim=True)
    return feat[0].cpu().numpy().tolist()


def embed_image_path(image_path: str) -> list[float]:
    img = Image.open(image_path).convert("RGB")
    return embed_image(img)


def embed_crop(image_path: str, bbox: list[float]) -> list[float]:
    """이미지에서 bbox 영역만 크롭 후 임베딩"""
    img = Image.open(image_path).convert("RGB")
    x1, y1, x2, y2 = [int(v) for v in bbox]
    crop = img.crop((x1, y1, x2, y2))
    return embed_image(crop)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.array(a, dtype=np.float32)
    vb = np.array(b, dtype=np.float32)
    denom = (np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0:
        return 0.0
    return float(np.dot(va, vb) / denom)
