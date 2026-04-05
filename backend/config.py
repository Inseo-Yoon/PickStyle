from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/pickstyle"
    SYNC_DATABASE_URL: str = "postgresql+psycopg2://postgres:password@localhost:5432/pickstyle"
    REDIS_URL: str = "redis://localhost:6379"
    IMAGE_DIR: str = "uploaded_images"
    YOLO_MODEL_PATH: str = "models/yolo_fashion.pt"
    # 업로드 실시간 분석 등: GPU 없을 때 "cpu" 권장
    YOLO_DEVICE: str = "cpu"
    # 비어 있으면 생략. 예: yolov8s-worldv2.pt (첫 실행 시 자동 다운로드) — 모자·안경·머리띠 등 오픈어휘 검출
    YOLO_WORLD_MODEL_PATH: str = ""
    # 쉼표로 구분 (영문 프롬프트). 상·하의는 여기 포함된 단어가 이미지에서 검출될 때 비율 분할 대신 사용됨
    YOLO_WORLD_CLASSES: str = (
        "hat,cap,beanie,headband,hair band,eyeglasses,sunglasses,"
        "t-shirt,shirt,blouse,sweater,hoodie,cardigan,vest,jacket,coat,blazer,"
        "dress,pants,jeans,trousers,skirt,shorts,leggings"
    )
    YOLO_WORLD_CONF: float = 0.22
    CLIP_MODEL_NAME: str = "patrickjohncyh/fashion-clip"
    TOP_K_RECOMMEND: int = 20
    SIMILARITY_THRESHOLD: float = 0.20

    class Config:
        env_file = ".env"

settings = Settings()
