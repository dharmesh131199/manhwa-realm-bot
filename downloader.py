import os
import re
import logging
from urllib.parse import unquote
from http.cookiejar import MozillaCookieJar
from typing import List, Dict, Optional
import requests
import instaloader

logger = logging.getLogger(__name__)


class InstagramFetchError(RuntimeError):
    """Raised when Instagram blocks or fails to return profile/post data."""


class InstagramReelsDownloader:
    def __init__(self, download_dir: str = "downloads", cookies_file: str = "ig_cookies.txt"):
        self.download_dir = download_dir
        self.cookies_file = cookies_file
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
        self._configure_auth()

    def _configure_auth(self):
        """Loads Instagram session cookies from ig_cookies.txt or IG_SESSIONID env var if provided."""
        if self.cookies_file and os.path.exists(self.cookies_file) and os.path.getsize(self.cookies_file) > 0:
            try:
                jar = MozillaCookieJar(self.cookies_file)
                jar.load(ignore_discard=True, ignore_expires=True)
                self.loader.context._session.cookies.update(jar)
                csrf = self.loader.context._session.cookies.get("csrftoken")
                if csrf:
                    self.loader.context._session.headers.update({"X-CSRFToken": csrf})
                logger.info(f"Loaded Instagram cookies from {self.cookies_file}.")
                return
            except Exception as e:
                logger.warning(f"Failed to load {self.cookies_file}: {e}")

        session_id = os.environ.get("IG_SESSIONID", "").strip()
        if session_id:
            session = self.loader.context._session
            session.cookies.set("sessionid", session_id, domain=".instagram.com", path="/")

            # Extract ds_user_id from sessionid prefix (digits before ':' or '%3A') if not explicitly given
            ds_user_id = os.environ.get("IG_DS_USER_ID", "").strip()
            if not ds_user_id:
                decoded = unquote(session_id)
                prefix = decoded.split(":", 1)[0]
                if prefix.isdigit():
                    ds_user_id = prefix
            if ds_user_id:
                session.cookies.set("ds_user_id", ds_user_id, domain=".instagram.com", path="/")

            try:
                # Warm up session to obtain a fresh csrftoken for authenticated GraphQL calls
                resp = session.get("https://www.instagram.com/", timeout=15)
                csrf = next((c.value for c in session.cookies if c.name == "csrftoken" and c.value), None)
                if not csrf:
                    csrf = next((c.value for c in resp.cookies if c.name == "csrftoken" and c.value), None)
                if csrf:
                    session.headers.update({"X-CSRFToken": csrf})

                # Set context.username so instaloader.context.is_logged_in is True
                logged_user = self.loader.test_login()
                if logged_user:
                    self.loader.context.username = logged_user
                    logger.info(f"Configured Instagram session as @{logged_user}.")
                else:
                    self.loader.context.username = ds_user_id or "ig_session_user"
                    logger.warning("IG_SESSIONID set, but test_login() did not return a username.")
            except Exception as e:
                self.loader.context.username = ds_user_id or "ig_session_user"
                logger.warning(f"Could not validate IG_SESSIONID fully: {e}")

    def extract_shortcode(self, url: str) -> Optional[str]:
        match = re.search(r'/(?:reel|p)/([A-Za-z0-9_-]+)', url)
        return match.group(1) if match else None

    def get_recent_reels_metadata(self, username: str, count: int = 5) -> List[Dict]:
        """
        Scrapes metadata for the latest public reels/videos from an Instagram profile.
        Raises InstagramFetchError if Instagram blocks or redirects the request.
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
                if checked >= count * 4:
                    break

        except Exception as e:
            logger.error(f"Error fetching reels list for @{username}: {e}")
            raise InstagramFetchError(f"Instagram fetch failed for @{username}: {e}") from e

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
