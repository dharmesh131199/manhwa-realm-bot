import os
import glob
import re
import logging
from typing import List, Dict, Optional
import requests
import instaloader

logger = logging.getLogger(__name__)

class InstagramReelsDownloader:
    def __init__(self, download_dir: str = "downloads"):
        self.download_dir = download_dir
        os.makedirs(self.download_dir, exist_ok=True)
        self.loader = instaloader.Instaloader(
            download_pictures=False,
            download_videos=False,
            download_video_thumbnails=False,
            download_geotags=False,
            download_comments=False,
            save_metadata=False,
            compress_json=False,
            quiet=True
        )

    def extract_shortcode(self, url: str) -> Optional[str]:
        match = re.search(r'/(?:reel|p)/([A-Za-z0-9_-]+)', url)
        return match.group(1) if match else None

    def get_recent_reels_metadata(self, username: str, count: int = 5) -> List[Dict]:
        """
        Scrapes metadata for the latest public reels/videos from an Instagram profile.
        Returns a list of dictionaries: {id, url, title, description, uploader}.
        """
        reels = []
        try:
            logger.info(f"Connecting to Instagram profile @{username}...")
            profile = instaloader.Profile.from_username(self.loader.context, username)
            
            checked = 0
            for post in profile.get_posts():
                if post.is_video:
                    shortcode = post.shortcode
                    caption = post.caption or ""
                    reels.append({
                        "id": shortcode,
                        "url": f"https://www.instagram.com/reel/{shortcode}/",
                        "title": caption[:80].replace("\n", " ") if caption else "Manga Highlight",
                        "description": caption,
                        "uploader": username
                    })
                    if len(reels) >= count:
                        break
                
                checked += 1
                if checked >= count * 4:  # Don't scan indefinitely if mostly images
                    break

        except Exception as e:
            logger.error(f"Error fetching reels list for @{username}: {e}")

        return reels

    def download_reel(self, reel_url: str, reel_id: str = None) -> Optional[Dict]:
        """
        Downloads a single Instagram reel in high quality (MP4).
        Returns metadata and local file path.
        """
        shortcode = reel_id or self.extract_shortcode(reel_url)
        if not shortcode:
            logger.error(f"Could not parse shortcode from {reel_url}")
            return None

        file_path = os.path.join(self.download_dir, f"{shortcode}.mp4")

        try:
            logger.info(f"Fetching video stream for shortcode: {shortcode}...")
            post = instaloader.Post.from_shortcode(self.loader.context, shortcode)
            
            if not post.is_video or not post.video_url:
                logger.error(f"Post {shortcode} does not contain a video stream.")
                return None

            video_url = post.video_url
            caption = post.caption or ""
            duration = getattr(post, 'video_duration', 0) or 0

            # Stream download to disk
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            with requests.get(video_url, headers=headers, stream=True, timeout=30) as r:
                r.raise_for_status()
                with open(file_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=64 * 1024):
                        if chunk:
                            f.write(chunk)

            logger.info(f"Downloaded reel to: {file_path} ({os.path.getsize(file_path)} bytes)")

            return {
                "id": shortcode,
                "url": reel_url,
                "file_path": file_path,
                "caption": caption,
                "duration": duration,
                "uploader": post.owner_username
            }

        except Exception as e:
            logger.error(f"Failed to download reel {shortcode}: {e}")
            return None

    def cleanup_file(self, file_path: str):
        """Removes temporary downloaded video file after upload."""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Cleaned up temporary file: {file_path}")
        except Exception as e:
            logger.warning(f"Could not delete {file_path}: {e}")
