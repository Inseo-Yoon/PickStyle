"""
기존 DB에 feed_items.detector_class 컬럼 추가 (PostgreSQL).

    python -m pipelines.migrate_add_detector_class
"""
from sqlalchemy import create_engine, text

from config import settings


def main() -> None:
    engine = create_engine(settings.SYNC_DATABASE_URL)
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE feed_items ADD COLUMN IF NOT EXISTS detector_class VARCHAR(120)"
            )
        )
    print("[migrate] feed_items.detector_class 컬럼 확인/추가 완료")


if __name__ == "__main__":
    main()
