"""
Instaloader 기반 인스타그램 피드 수집기
사용법:
    from crawlers.instagram import fetch_instagram_feed
    posts = fetch_instagram_feed("influencer_id", max_posts=30)
"""
from __future__ import annotations
import os, instaloader
from config import settings

_loader = instaloader.Instaloader(
    download_pictures=True,
    download_videos=False,
    download_video_thumbnails=False,
    save_metadata=False,
    post_metadata_txt_pattern="",
    quiet=True,
)


def fetch_instagram_feed(instagram_id: str, max_posts: int = 30) -> list[dict]:
    """
    공개 계정의 피드 이미지를 다운로드하고 메타데이터 반환.
    Returns:
        [{"instagram_post_id": str, "image_path": str, "caption": str}, ...]
    """
    save_dir = os.path.join(settings.IMAGE_DIR, instagram_id)
    os.makedirs(save_dir, exist_ok=True)

    profile = instaloader.Profile.from_username(_loader.context, instagram_id)
    posts_data = []

    for post in profile.get_posts():
        if len(posts_data) >= max_posts:
            break
        if post.is_video:
            continue
        filename = f"{post.shortcode}.jpg"
        filepath = os.path.join(save_dir, filename)
        if not os.path.exists(filepath):
            _loader.download_pic(filepath, post.url, post.date_utc)
        posts_data.append({
            "instagram_post_id": post.shortcode,
            "image_path":        f"{instagram_id}/{filename}",   # IMAGE_DIR 기준 상대경로
            "caption":           post.caption or "",
        })

    return posts_data
