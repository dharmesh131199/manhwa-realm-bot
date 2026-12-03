import os
import sys
import json
import time
import hashlib
import argparse
import logging
from datetime import datetime, timezone, timedelta
from downloader import InstagramReelsDownloader, InstagramFetchError
from transformer import CaptionTransformer
from uploader import YouTubeUploader
from filter import ContentFilter
from generator import OriginalShortGenerator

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
    """Computes SHA-256 fingerprint of a video file to detect duplicate uploads."""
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

        gen_cfg = self.config.get("original_generator", {})
        self.generator = OriginalShortGenerator(
            output_dir=gen_cfg.get("output_dir", "generated_shorts"),
            voice=gen_cfg.get("voice", "en-US-AndrewMultilingualNeural"),
            voice_rate=gen_cfg.get("voice_rate", "+8%"),
        )
        self.uploader = None  # Lazy-loaded on upload

    def _load_history(self) -> dict:
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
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

    def is_already_processed(self, item_id: str) -> bool:
        return item_id in self.history.get("uploaded_reels", {})

    def is_duplicate_hash(self, file_hash: str) -> bool:
        return file_hash in self.history.get("file_hashes", {})

    def is_duplicate_title(self, title: str) -> bool:
        norm = title.lower().strip()
        existing = [t.lower().strip() for t in self.history.get("titles", [])]
        return norm in existing

    def count_uploads_today_ist(self) -> int:
        """Counts how many Shorts were uploaded today in IST (UTC+05:30)."""
        ist = timezone(timedelta(hours=5, minutes=30))
        today_ist = datetime.now(ist).date()
        count = 0
        for entry in self.history.get("uploaded_reels", {}).values():
            if not isinstance(entry, dict) or entry.get("status") != "UPLOADED":
                continue
            ts = entry.get("uploaded_at")
            if not ts:
                continue
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if dt.astimezone(ist).date() == today_ist:
                    count += 1
            except Exception:
                continue
        return count

    def _get_uploader(self) -> YouTubeUploader:
        if not self.uploader:
            self.uploader = YouTubeUploader(
                client_secrets_file=self.storage.get("client_secrets_file", "client_secret.json"),
                token_file=self.storage.get("token_file", "token.json")
            )
        return self.uploader

    def run_original_sync(self, dry_run: bool = False, max_uploads: int = None, medium_filter: str = None):
        """
        100% Copyright-Free Pipeline:
        Fetches unique Manga/Manhwa/Anime from AniList, generates narrated 9:16 video
        with royalty-free audio + synced captions, and uploads to YouTube Shorts.
        """
        gen_cfg = self.config.get("original_generator", {})
        categories = gen_cfg.get("categories", [
            {"label": "Manhwa", "type": "MANGA", "country": "KR"},
            {"label": "Anime", "type": "ANIME", "country": "JP"},
            {"label": "Manga", "type": "MANGA", "country": "JP"},
            {"label": "Manhua", "type": "MANGA", "country": "CN"},
        ])
        if medium_filter and medium_filter.lower() != "auto":
            categories = [c for c in categories if c["label"].lower() == medium_filter.lower()] or categories

        yt_cfg = self.config["youtube_settings"]
        daily_limit = yt_cfg.get("daily_upload_limit", 3)
        uploaded_today = self.count_uploads_today_ist()
        remaining_today = max(0, daily_limit - uploaded_today)

        if not dry_run and remaining_today == 0:
            logger.info(f"Daily upload limit ({uploaded_today}/{daily_limit}) already reached for today (IST). Nothing to upload.")
            return

        requested = max_uploads or yt_cfg.get("max_uploads_per_run", 3)
        limit = requested if dry_run else min(requested, remaining_today)
        logger.info(f"Today's IST uploads so far: {uploaded_today}/{daily_limit}. Target for this run: {limit}.")

        # Rotate category cleanly across runs based on history count
        start_idx = len(self.history.get("uploaded_reels", {})) % len(categories)
        ordered_cats = categories[start_idx:] + categories[:start_idx]

        uploaded_count = 0
        for cat in ordered_cats:
            if uploaded_count >= limit:
                break

            label = cat["label"]
            media_type = cat["type"]
            country = cat["country"]
            # Alternate between TRENDING_DESC and POPULARITY_DESC for fresh viral picks + classics
            sort_mode = "TRENDING_DESC" if len(self.history.get("uploaded_reels", {})) % 2 == 1 else "POPULARITY_DESC"
            logger.info(f"Searching AniList for next un-uploaded {label} ({media_type}/{country}, sort={sort_mode})...")

            # Scan pages 1..8 until we find fresh un-uploaded items
            selected_media = None
            for page in range(1, 9):
                try:
                    candidates = self.generator.fetch_candidates(media_type=media_type, country=country, page=page, per_page=15, sort=sort_mode)
                except Exception as e:
                    logger.error(f"AniList fetch error on page {page}: {e}")
                    break

                if not candidates:
                    break

                for item in candidates:
                    item_key = f"anilist_{item['id']}"
                    if self.is_already_processed(item_key):
                        continue
                    title, description, tags = self.generator.build_youtube_metadata(
                        item,
                        medium_label=label,
                        default_tags=yt_cfg.get("default_tags", []),
                        append_hashtags=yt_cfg.get("append_hashtags_to_description", ""),
                        mandatory_tags=yt_cfg.get("mandatory_channel_tags"),
                    )
                    if self.is_duplicate_title(title):
                        continue
                    if not item.get("coverImage", {}).get("extraLarge") and not item.get("coverImage", {}).get("large"):
                        continue
                    selected_media = (item, item_key, title, description, tags)
                    break

                if selected_media:
                    break

            if not selected_media:
                logger.warning(f"No new unique {label} found in scanned pages.")
                continue

            item, item_key, title, description, tags = selected_media
            logger.info(f"Selected {label}: {self.generator.get_display_title(item)} ({item_key})")

            video_path = self.generator.generate_short(item, medium_label=label)
            if not video_path or not os.path.exists(video_path):
                logger.error(f"Video generation failed for {item_key}.")
                continue

            try:
                file_hash = compute_file_hash(video_path)
                if self.is_duplicate_hash(file_hash):
                    logger.warning(f"[DUPLICATE HASH BLOCKED] {item_key} already uploaded. Skipping.")
                    continue

                logger.info(f"YouTube Title: {title}")
                logger.info(f"Video Hash (SHA-256): {file_hash[:16]}...")

                if dry_run:
                    logger.info(f"[DRY RUN] Generated {video_path} cleanly. Skipping YouTube upload.")
                    uploaded_count += 1
                    continue

                video_id = self._get_uploader().upload_short(
                    video_path=video_path,
                    title=title,
                    description=description,
                    tags=tags,
                    privacy_status=yt_cfg.get("privacy_status", "public"),
                    category_id=yt_cfg.get("category_id", "24"),
                    made_for_kids=yt_cfg.get("made_for_kids", False),
                )

                if video_id:
                    short_url = f"https://www.youtube.com/shorts/{video_id}"
                    logger.info(f"Video successfully live at: {short_url}")

                    self.history["uploaded_reels"][item_key] = {
                        "source": "anilist_original",
                        "medium": label,
                        "anilist_id": item["id"],
                        "series_title": self.generator.get_display_title(item),
                        "youtube_video_id": video_id,
                        "youtube_short_url": short_url,
                        "title": title,
                        "file_hash": file_hash,
                        "status": "UPLOADED",
                        "uploaded_at": datetime.now(timezone.utc).isoformat(),
                    }
                    self.history["file_hashes"][file_hash] = item_key
                    if title not in self.history["titles"]:
                        self.history["titles"].append(title)
                    self._save_history()
                    uploaded_count += 1
                    if uploaded_count < limit:
                        time.sleep(8)
                else:
                    logger.error(f"YouTube upload failed for {item_key}.")
                    sys.exit(1)

            finally:
                if os.path.exists(video_path):
                    try:
                        os.remove(video_path)
                        logger.info(f"Cleaned up temporary video: {video_path}")
                    except Exception as e:
                        logger.warning(f"Could not delete {video_path}: {e}")

        if uploaded_count == 0 and not dry_run:
            logger.error("No new Shorts were generated or uploaded in this run.")
            sys.exit(1)

        logger.info(f"Batch completed. Uploaded {uploaded_count} copyright-free {('Short' if uploaded_count == 1 else 'Shorts')}.")

    def process_reel(self, reel_id: str, reel_url: str, dry_run: bool = False, preliminary_caption: str = "") -> bool:
        logger.info(f"--- Checking Reel: {reel_id} ({reel_url}) ---")

        if self.is_already_processed(reel_id):
            logger.info(f"[DUPLICATE BLOCKED] Reel ID {reel_id} is already in upload history. Skipping.")
            return False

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

        download_res = self.downloader.download_reel(reel_url, reel_id)
        if not download_res:
            logger.error(f"Download failed for {reel_id}. Skipping.")
            return False

        file_path = download_res["file_path"]
        raw_caption = download_res["caption"]

        try:
            file_hash = compute_file_hash(file_path)
            if self.is_duplicate_hash(file_hash):
                matched_id = self.history["file_hashes"][file_hash]
                logger.warning(f"[DUPLICATE VIDEO BLOCKED] Identical video already uploaded (previous ID: {matched_id}). Skipping.")
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "status": "SKIPPED_DUPLICATE_VIDEO_HASH",
                    "matched_previous_id": matched_id,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_history()
                return False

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

            yt_cfg = self.config["youtube_settings"]
            title, description, tags = CaptionTransformer.generate_youtube_metadata(
                raw_caption=raw_caption,
                default_tags=yt_cfg.get("default_tags", []),
                append_hashtags=yt_cfg.get("append_hashtags_to_description", ""),
                source_url=reel_url,
                mandatory_tags=yt_cfg.get("mandatory_channel_tags"),
            )

            if self.is_duplicate_title(title):
                logger.warning(f"[DUPLICATE TITLE BLOCKED] Title '{title}' already uploaded. Skipping.")
                self.history["uploaded_reels"][reel_id] = {
                    "reel_url": reel_url,
                    "status": "SKIPPED_DUPLICATE_TITLE",
                    "title": title,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                self._save_history()
                return False

            if dry_run:
                logger.info("[DRY RUN] Video is unique and verified Manga/Anime. Skipping upload.")
                return True

            video_id = self._get_uploader().upload_short(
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
            return False

        finally:
            self.downloader.cleanup_file(file_path)

    def run_instagram_sync(self, dry_run: bool = False, max_uploads: int = None, username_override: str = None):
        target_cfg = self.config["instagram_target"]
        username = username_override or target_cfg.get("username", "webtoonofficial")
        check_count = target_cfg.get("check_recent_count", 8)
        limit = max_uploads or self.config["youtube_settings"].get("max_uploads_per_run", 1)

        logger.info(f"Fetching latest {check_count} reels from @{username}...")
        try:
            recent_reels = self.downloader.get_recent_reels_metadata(username, count=check_count)
        except InstagramFetchError as e:
            logger.error(f"Could not fetch reels from Instagram: {e}")
            sys.exit(1)

        uploaded_count = 0
        for reel in recent_reels:
            reel_id = reel["id"]
            if self.is_already_processed(reel_id):
                continue
            success = self.process_reel(
                reel_id=reel_id,
                reel_url=reel["url"],
                dry_run=dry_run,
                preliminary_caption=reel.get("description") or reel.get("title") or ""
            )
            if success:
                uploaded_count += 1
                if uploaded_count >= limit:
                    break
                time.sleep(10)

        logger.info(f"Batch completed. Uploaded {uploaded_count} unique Short(s).")


def main():
    parser = argparse.ArgumentParser(description="Manhwa Realm 24/7 Copyright-Free YouTube Shorts Automation")
    parser.add_argument("--mode", choices=["original", "instagram"], default="original", help="Pipeline mode (default: original copyright-free Shorts)")
    parser.add_argument("--medium", type=str, default="auto", help="Filter category for original mode: auto, Manhwa, Anime, Manga, Manhua")
    parser.add_argument("--dry-run", action="store_true", help="Simulate execution without uploading to YouTube")
    parser.add_argument("--single-url", type=str, help="Process and upload a specific Instagram Reel URL directly")
    parser.add_argument("--username", type=str, help="Override target Instagram username (instagram mode)")
    parser.add_argument("--max-uploads", type=int, help="Override max uploads for this run")
    args = parser.parse_args()

    pipeline = ReelToShortsPipeline()

    if args.single_url and args.single_url.strip():
        import re
        match = re.search(r'/reel/([A-Za-z0-9_-]+)', args.single_url)
        reel_id = match.group(1) if match else f"manual_{int(time.time())}"
        pipeline.process_reel(reel_id, args.single_url, dry_run=args.dry_run)
    elif args.mode == "instagram":
        pipeline.run_instagram_sync(
            dry_run=args.dry_run,
            max_uploads=args.max_uploads,
            username_override=args.username if args.username and args.username.strip() else None
        )
    else:
        pipeline.run_original_sync(
            dry_run=args.dry_run,
            max_uploads=args.max_uploads,
            medium_filter=args.medium
        )


if __name__ == "__main__":
    main()
