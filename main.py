import os
import sys
import json
import time
import hashlib
import argparse
import logging
from datetime import datetime, timezone
from downloader import InstagramReelsDownloader, InstagramFetchError
from transformer import CaptionTransformer
from uploader import YouTubeUploader
from filter import ContentFilter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("automation.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)

def compute_file_hash(file_path: str) -> str:
    """Computes SHA-256 fingerprint of a video file to detect re-uploaded duplicate clips."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()

class ReelToShortsPipeline:
    def __init__(self, config_path: str = "config.json"):
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        self.storage = self.config["storage"]
        self.history_file = self.storage["history_file"]
        self.download_dir = self.storage["download_dir"]
        self.history = self._load_history()

        self.downloader = InstagramReelsDownloader(download_dir=self.download_dir)
        self.content_filter = ContentFilter(self.config.get("content_filter", {}))
        self.uploader = None  # Lazy-loaded on upload

    def _load_history(self) -> dict:
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Normalize structure if old format
                    if not isinstance(data, dict):
                        return {"uploaded_reels": {}, "file_hashes": {}, "titles": []}
                    if "uploaded_reels" not in data:
                        return {
                            "uploaded_reels": data,
                            "file_hashes": {},
                            "titles": [v.get("title", "") for v in data.values() if isinstance(v, dict)]
                        }
                    return data
            except Exception as e:
                logger.warning(f"Error loading {self.history_file}, starting fresh: {e}")
        return {"uploaded_reels": {}, "file_hashes": {}, "titles": []}

    def _save_history(self):
        with open(self.history_file, "w", encoding="utf-8") as f:
            json.dump(self.history, f, indent=2, ensure_ascii=False)

    def is_already_processed(self, reel_id: str) -> bool:
        """Layer 1: Check by Instagram Shortcode / ID"""
        return reel_id in self.history.get("uploaded_reels", {})

    def is_duplicate_hash(self, file_hash: str) -> bool:
        """Layer 2: Check by Video Binary Fingerprint (Catches re-posted clips under new URLs)"""
        return file_hash in self.history.get("file_hashes", {})

    def is_duplicate_title(self, title: str) -> bool:
        """Layer 3: Check by Normalized Video Title"""
        norm = title.lower().strip()
        existing = [t.lower().strip() for t in self.history.get("titles", [])]
        return norm in existing

    def process_reel(self, reel_id: str, reel_url: str, dry_run: bool = False, preliminary_caption: str = "") -> bool:
        logger.info(f"--- Checking Reel: {reel_id} ({reel_url}) ---")

        # Layer 1 Check: Instagram Shortcode
        if self.is_already_processed(reel_id):
            logger.info(f"[DUPLICATE BLOCKED] Reel ID {reel_id} is already in upload history. Skipping.")
            return False

        # Preliminary Caption Filter Check
        if preliminary_caption:
            is_valid, reason = self.content_filter.evaluate(caption=preliminary_caption)
            if not is_valid:
                logger.warning(f"[FILTER BLOCKED] {reel_id}: {reason}. Skipping.")
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "status": "SKIPPED_NOT_MANGA_ANIME",
                    "reason": reason,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_history()
                return False

        # Download Video
        download_res = self.downloader.download_reel(reel_url, reel_id)
        if not download_res:
            logger.error(f"Download failed for {reel_id}. Skipping.")
            return False

        file_path = download_res["file_path"]
        raw_caption = download_res["caption"]

        try:
            # Layer 2 Check: Video Binary Fingerprint (SHA-256)
            file_hash = compute_file_hash(file_path)
            if self.is_duplicate_hash(file_hash):
                matched_id = self.history["file_hashes"][file_hash]
                logger.warning(f"[DUPLICATE VIDEO BLOCKED] Identical video file already uploaded (previous ID: {matched_id}). Skipping.")
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "status": "SKIPPED_DUPLICATE_VIDEO_HASH",
                    "matched_previous_id": matched_id,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_history()
                return False

            # Strict Content Filter Verification
            is_valid, reason = self.content_filter.evaluate(caption=raw_caption)
            if not is_valid:
                logger.warning(f"[FILTER BLOCKED] {reel_id}: {reason}. Skipping.")
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "status": "SKIPPED_NOT_MANGA_ANIME",
                    "reason": reason,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_history()
                return False

            logger.info(f"[FILTER PASSED] {reel_id}: {reason}")

            # Transform Caption into YouTube Metadata
            yt_cfg = self.config["youtube_settings"]
            title, description, tags = CaptionTransformer.generate_youtube_metadata(
                raw_caption=raw_caption,
                default_tags=yt_cfg.get("default_tags", []),
                append_hashtags=yt_cfg.get("append_hashtags_to_description", ""),
                source_url=reel_url
            )

            # Layer 3 Check: Title Duplication
            if self.is_duplicate_title(title):
                logger.warning(f"[DUPLICATE TITLE BLOCKED] A video with title '{title}' was already uploaded. Skipping.")
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "status": "SKIPPED_DUPLICATE_TITLE",
                    "title": title,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_history()
                return False

            logger.info(f"Generated YouTube Title: {title}")
            logger.info(f"Video Hash (SHA-256): {file_hash[:16]}...")

            if dry_run:
                logger.info("[DRY RUN] Video is 100% unique and verified Manga/Anime. Skipping actual upload.")
                return True

            # Upload to YouTube
            if not self.uploader:
                self.uploader = YouTubeUploader(
                    client_secrets_file=self.storage.get("client_secrets_file", "client_secret.json"),
                    token_file=self.storage.get("token_file", "token.json")
                )

            video_id = self.uploader.upload_short(
                video_path=file_path,
                title=title,
                description=description,
                tags=tags,
                privacy_status=yt_cfg.get("privacy_status", "public"),
                category_id=yt_cfg.get("category_id", "24"),
                made_for_kids=yt_cfg.get("made_for_kids", False)
            )

            if video_id:
                short_url = f"https://www.youtube.com/shorts/{video_id}"
                logger.info(f"Video successfully live at: {short_url}")

                # Save to All 3 Protection Indexes
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "youtube_video_id": video_id,
                    "youtube_short_url": short_url,
                    "title": title,
                    "file_hash": file_hash,
                    "status": "UPLOADED",
                    "uploaded_at": datetime.now(timezone.utc).isoformat()
                }
                self.history["file_hashes"][file_hash] = reel_id
                if title not in self.history["titles"]:
                    self.history["titles"].append(title)

                self._save_history()
                return True
            else:
                logger.error(f"YouTube upload failed for {reel_id}.")
                return False

        finally:
            self.downloader.cleanup_file(file_path)

    def run_sync(self, dry_run: bool = False, max_uploads: int = None, username_override: str = None):
        target_cfg = self.config["instagram_target"]
        username = username_override or target_cfg.get("username", "webtoonofficial")
        check_count = target_cfg.get("check_recent_count", 8)
        limit = max_uploads or self.config["youtube_settings"].get("max_uploads_per_run", 2)

        logger.info(f"Fetching latest {check_count} reels from @{username}...")
        try:
            recent_reels = self.downloader.get_recent_reels_metadata(username, count=check_count)
        except InstagramFetchError as e:
            logger.error(f"Could not fetch reels from Instagram: {e}")
            logger.error("If running on GitHub Actions, add IG_SESSIONID or IG_COOKIES_TXT in repository Secrets.")
            sys.exit(1)

        if not recent_reels:
            logger.warning(f"No reels retrieved for @{username}.")
            return

        uploaded_count = 0
        for reel in recent_reels:
            reel_id = reel["id"]
            reel_url = reel["url"]
            preliminary_caption = reel.get("description") or reel.get("title") or ""

            if self.is_already_processed(reel_id):
                status = self.history["uploaded_reels"][reel_id].get("status", "UPLOADED")
                logger.info(f"Reel {reel_id} already in history ({status}). Skipping duplicate.")
                continue

            success = self.process_reel(
                reel_id=reel_id,
                reel_url=reel_url,
                dry_run=dry_run,
                preliminary_caption=preliminary_caption
            )
            if success:
                uploaded_count += 1
                if uploaded_count >= limit:
                    logger.info(f"Reached batch upload limit ({limit}). Stopping this run.")
                    break
                time.sleep(10)

        logger.info(f"Batch completed. Uploaded {uploaded_count} unique Manga/Anime Short(s).")

def main():
    parser = argparse.ArgumentParser(description="Automate Instagram Reels to YouTube Shorts (Manga/Anime Exclusive)")
    parser.add_argument("--dry-run", action="store_true", help="Simulate execution without uploading to YouTube")
    parser.add_argument("--single-url", type=str, help="Process and upload a specific Instagram Reel URL directly")
    parser.add_argument("--username", type=str, help="Override target Instagram username")
    parser.add_argument("--max-uploads", type=int, help="Override max uploads for this run")
    args = parser.parse_args()

    pipeline = ReelToShortsPipeline()

    if args.single_url and args.single_url.strip():
        import re
        match = re.search(r'/reel/([A-Za-z0-9_-]+)', args.single_url)
        reel_id = match.group(1) if match else f"manual_{int(time.time())}"
        pipeline.process_reel(reel_id, args.single_url, dry_run=args.dry_run)
    else:
        pipeline.run_sync(
            dry_run=args.dry_run,
            max_uploads=args.max_uploads,
            username_override=args.username if args.username and args.username.strip() else None
        )

if __name__ == "__main__":
    main()
