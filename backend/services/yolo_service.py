from __future__ import annotations
import logging
from PIL import Image
from ultralytics import YOLO
from config import settings

logger = logging.getLogger(__name__)

CLASS_TO_CATEGORY: dict[str, str] = {
    "person":   "person",   # 아래에서 상/하 분리
    "tie":      "acc",
    "handbag":  "acc",
    "backpack": "acc",
    "umbrella": "acc",
    "suitcase": "acc",
    # COCO 외 / 패션·Fashionpedia 등 모델에서 자주 쓰는 이름 (소문자 키)
    "hat": "acc",
    "cap": "acc",
    "beanie": "acc",
    "baseball cap": "acc",
    "glasses": "acc",
    "eyeglasses": "acc",
    "sunglasses": "acc",
    "headband": "acc",
    "hair band": "acc",
    "hairband": "acc",
    "hair tie": "acc",
    "hairtie": "acc",
    "earring": "acc",
    "earrings": "acc",
    "scarf": "acc",
    "necklace": "acc",
    "watch": "acc",
    "belt": "acc",
}

_model: YOLO | None = None
_world_model: YOLO | None = None


def get_model() -> YOLO:
    global _model
    if _model is None:
        _model = YOLO(settings.YOLO_MODEL_PATH)
    return _model


def _lookup_category(cls_name: str) -> str | None:
    """클래스명이 모델마다 다르므로 소문자·공백 변형으로 매칭."""
    if cls_name in CLASS_TO_CATEGORY:
        return CLASS_TO_CATEGORY[cls_name]
    k = cls_name.strip().lower()
    if k in CLASS_TO_CATEGORY:
        return CLASS_TO_CATEGORY[k]
    k2 = k.replace(" ", "_")
    if k2 in CLASS_TO_CATEGORY:
        return CLASS_TO_CATEGORY[k2]
    return None


def get_world_model() -> YOLO | None:
    """YOLO-World: 텍스트로 모자·안경 등 오픈어휘 검출. 경로가 비어 있으면 None."""
    global _world_model
    path = (settings.YOLO_WORLD_MODEL_PATH or "").strip()
    if not path:
        return None
    if _world_model is None:
        _world_model = YOLO(path)
        classes = [
            x.strip()
            for x in settings.YOLO_WORLD_CLASSES.split(",")
            if x.strip()
        ]
        if classes:
            _world_model.set_classes(classes)
    return _world_model


def _yolo_world_class_to_category(cls_name: str) -> str | None:
    """
    YOLO-World 프롬프트 문자열 → top / bottom / acc.
    COCO person 박스만으로는 의복 경계를 알 수 없어, World가 직접 찾은 의류 박스를 우선한다.
    """
    k = cls_name.strip().lower()
    if not k:
        return None
    # 긴 토큰 먼저 (suit vs suitcase, laptop vs top 오인 방지)
    if "suitcase" in k or "luggage" in k:
        return "acc"
    # 하의
    if any(
        x in k
        for x in (
            "pant",
            "jean",
            "trouser",
            "skirt",
            "legging",
            "slack",
        )
    ):
        if "shirt" in k:
            return None
        return "bottom"
    if "cargo" in k and "pant" in k:
        return "bottom"
    if "short" in k and "shirt" not in k and "sleeve" not in k:
        return "bottom"
    # 원피스·드레스
    if any(x in k for x in ("dress", "gown", "jumpsuit", "romper")):
        return "top"
    # 상의 (substring 'top' 은 laptop 등과 충돌 → 단어 단위로만)
    if k in ("top", "polo", "tee") or k.endswith(" top") or "tank top" in k or "crop top" in k:
        return "top"
    if any(
        x in k
        for x in (
            "t-shirt",
            "shirt",
            "blouse",
            "sweater",
            "hoodie",
            "cardigan",
            "jacket",
            "coat",
            "vest",
            "blazer",
            "pullover",
            "knitwear",
            "kimono",
            "tank",
            "jersey",
        )
    ):
        if "pant" in k or "bottom" in k:
            return None
        return "top"
    if k == "suit" or "suit jacket" in k or "business suit" in k:
        return "top"
    # 액세서리·소지품
    if any(
        x in k
        for x in (
            "hat",
            "cap",
            "beanie",
            "glass",
            "sunglass",
            "headband",
            "hair band",
            "necktie",
            "bow tie",
            "scarf",
            "backpack",
            "umbrella",
            "earring",
            "watch",
            "belt",
            "necklace",
            "mask",
        )
    ):
        return "acc"
    if k == "tie" or k.endswith(" tie"):
        return "acc"
    if "handbag" in k or k.endswith(" bag") or k.startswith("bag"):
        return "acc"
    if k == "ring" or k.endswith(" ring"):
        return "acc"
    return None


def _predict_yolo_world(img: Image.Image) -> list[dict]:
    """YOLO-World 한 번에 액세서리 + 의류(상·하) 검출. 경로 미설정 시 빈 리스트."""
    model = get_world_model()
    if model is None:
        return []
    try:
        results = model.predict(
            source=img,
            conf=settings.YOLO_WORLD_CONF,
            iou=0.45,
            verbose=False,
            device=settings.YOLO_DEVICE,
        )
    except Exception as e:
        logger.warning("YOLO-World 추론 실패(무시): %s", e)
        return []

    out: list[dict] = []
    for r in results:
        if r.boxes is None:
            continue
        for box in r.boxes:
            cls_id = int(box.cls[0].item())
            cls_name = model.names[cls_id]
            cat = _yolo_world_class_to_category(cls_name)
            if cat is None:
                continue
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            conf = float(box.conf[0].item())
            out.append({
                "category": cat,
                "bbox": [x1, y1, x2, y2],
                "confidence": conf,
                "class_name": cls_name,
            })
    return out


def _best_det_for_person(dets: list[dict], person_bbox: list[float]) -> dict | None:
    """인물 박스와 겹치는 검출 중 신뢰도 최대."""
    if not dets:
        return None
    on_person = [d for d in dets if _accessory_on_person(d["bbox"], person_bbox)]
    pool = on_person if on_person else dets
    return max(pool, key=lambda d: d["confidence"])


def detect_items(image_path: str) -> list[dict]:
    model = get_model()
    img = Image.open(image_path).convert("RGB")
    results = model.predict(
        source=img,
        conf=0.35,
        iou=0.45,
        verbose=False,
        device=settings.YOLO_DEVICE,
    )

    persons = []
    accessories = []

    for r in results:
        if r.boxes is None:
            continue
        for box in r.boxes:
            cls_id   = int(box.cls[0].item())
            cls_name = model.names[cls_id]
            category = _lookup_category(cls_name)
            if category is None:
                continue
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            conf = float(box.conf[0].item())
            if cls_name == "person":
                persons.append({
                    "category":   "person",
                    "bbox":       [x1, y1, x2, y2],
                    "confidence": conf,
                    "class_name": cls_name,
                    "area":       (x2 - x1) * (y2 - y1),  # 면적 계산
                })
            else:
                accessories.append({
                    "category":   category,
                    "bbox":       [x1, y1, x2, y2],
                    "confidence": conf,
                    "class_name": cls_name,
                })

    # YOLO-World: 액세서리 + 의류(상·하) — person 비율 분할 대신 실제 검출 박스 우선
    world_dets = _predict_yolo_world(img)
    world_tops = [d for d in world_dets if d["category"] == "top"]
    world_bottoms = [d for d in world_dets if d["category"] == "bottom"]
    for d in world_dets:
        if d["category"] == "acc":
            accessories.append(d)

    # 가장 큰 person 하나만 사용 — World에 상·하의가 없을 때만 person 박스를 비율로 분할
    expanded = []
    if persons:
        main_person = max(persons, key=lambda x: x["area"])
        x1, y1, x2, y2 = main_person["bbox"]
        pb = [x1, y1, x2, y2]
        _, img_h = img.size
        y_top_start, y_waist, upper_body_only = _split_person_top_bottom(pb, img_h)

        best_top = _best_det_for_person(world_tops, pb)
        best_bottom = _best_det_for_person(world_bottoms, pb)

        if best_top:
            expanded.append({
                "category": "top",
                "bbox": best_top["bbox"],
                "confidence": best_top["confidence"],
                "class_name": best_top.get("class_name") or "world_top",
            })
        elif upper_body_only:
            expanded.append({
                "category": "top",
                "bbox": [x1, y_top_start, x2, y2],
                "confidence": main_person["confidence"],
                "class_name": "person_top",
            })
        else:
            expanded.append({
                "category": "top",
                "bbox": [x1, y_top_start, x2, y_waist],
                "confidence": main_person["confidence"],
                "class_name": "person_top",
            })

        if not upper_body_only:
            if best_bottom:
                expanded.append({
                    "category": "bottom",
                    "bbox": best_bottom["bbox"],
                    "confidence": best_bottom["confidence"],
                    "class_name": best_bottom.get("class_name") or "world_bottom",
                })
            else:
                expanded.append({
                    "category": "bottom",
                    "bbox": [x1, y_waist, x2, y2],
                    "confidence": main_person["confidence"],
                    "class_name": "person_bottom",
                })

        accessories = [a for a in accessories if _accessory_on_person(a["bbox"], main_person["bbox"])]
    else:
        accessories = []

    expanded += accessories
    return expanded


def _lin01(v: float, lo: float, hi: float) -> float:
    """v를 [lo, hi]에서 0~1로 선형 정규화 (범위 밖은 클램프)."""
    if hi <= lo:
        return 0.0
    return max(0.0, min(1.0, (v - lo) / (hi - lo)))


def _split_person_top_bottom(person_bbox: list[float], img_h: int) -> tuple[float, float, bool]:
    """
    COCO person 박스만으로 상의/하의 경계를 잡을 때, 고정 비율은 촬영 비율(전신/상반신/클로즈업)에 따라
    크게 어긋난다. person 박스의 세로/가로비(h/w)와 프레임 대비 높이로 '전신에 가까운지'를 추정해
    head_skip·허리 비율을 보간한다.

    세 번째 반환값 upper_body_only:
        상반신만 나온 사진은 박스가 낮고 넓어 h/w 가 작다. 이때는 다리가 없는데도 비율로 하의를
        쪼개면 상체에 하의 박스가 붙으므로, 호출 측에서 하의를 생략하고 상의만 쓴다.
    """
    x1, y1, x2, y2 = person_bbox
    w = max(x2 - x1, 1e-6)
    h = max(y2 - y1, 1e-6)
    ar = h / w
    rel_h = h / max(float(img_h), 1.0)

    # 전신에 가깝다: 세로로 긴 박스 + 프레임 세로를 꽤 채움
    long_body = _lin01(ar, 1.3, 2.45)
    fills_frame = _lin01(rel_h, 0.32, 0.82)
    full_score = 0.55 * long_body + 0.45 * fills_frame
    full_score = max(0.0, min(1.0, full_score))

    # 전신 스탠딩은 보통 h >> w (ar≈1.7~2.8). 상반신 크롭은 얼굴~가슴 위주로 박스가 낮고 넓어 ar 이 작다.
    upper_body_only = ar < 1.52

    # 전신: 머리 비중이 작아 상단 스킵을 작게 / 허리는 대략 중하단
    # 상반신·와이드 클로즈: 박스가 낮고 넓음 → 얼굴 비중이 커서 스킵을 키우고, 허리선을 더 아래로(하의가 가슴까지 올라오는 현상 완화)
    head_skip = 0.10 + (1.0 - full_score) * 0.16
    waist_ratio = 0.50 + (1.0 - full_score) * 0.19

    min_top_frac = 0.20
    min_bottom_frac = 0.14
    if waist_ratio - head_skip < min_top_frac:
        waist_ratio = head_skip + min_top_frac
    if (1.0 - waist_ratio) < min_bottom_frac:
        waist_ratio = 1.0 - min_bottom_frac
    waist_ratio = max(head_skip + min_top_frac + 0.02, min(waist_ratio, 0.82))

    y_top = y1 + h * head_skip
    y_mid = y1 + h * waist_ratio

    y_top = max(0.0, min(y_top, float(img_h)))
    y_mid = max(y_top + 2.0, min(y_mid, float(img_h)))
    return y_top, y_mid, upper_body_only


def _iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw = max(0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    union = (ax2-ax1)*(ay2-ay1) + (bx2-bx1)*(by2-by1) - inter
    return inter / union if union > 0 else 0.0


def _inter_area(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw = max(0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0, min(ay2, by2) - max(ay1, by1))
    return iw * ih


def _bbox_area(bb):
    x1, y1, x2, y2 = bb
    return max(0, x2 - x1) * max(0, y2 - y1)


def _center_inside(bb, container):
    x1, y1, x2, y2 = bb
    cx = (x1 + x2) * 0.5
    cy = (y1 + y2) * 0.5
    px1, py1, px2, py2 = container
    return px1 <= cx <= px2 and py1 <= cy <= py2


def _accessory_on_person(acc_bbox: list[float], person_bbox: list[float]) -> bool:
    """배경 사물(tie/가방 등 오검) 제거: 메인 인물과 실제로 겹치거나 중심이 인물 안에 있을 때만."""
    if _iou(acc_bbox, person_bbox) >= 0.02:
        return True
    if _center_inside(acc_bbox, person_bbox):
        return True
    aa = _bbox_area(acc_bbox)
    if aa <= 0:
        return False
    return _inter_area(acc_bbox, person_bbox) / aa >= 0.25


def _nms(dets, iou_threshold):
    dets = sorted(dets, key=lambda x: x["confidence"], reverse=True)
    kept = []
    for d in dets:
        suppress = any(
            k["category"] == d["category"] and _iou(k["bbox"], d["bbox"]) > iou_threshold
            for k in kept
        )
        if not suppress:
            kept.append(d)
    return kept
