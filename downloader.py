import os
import glob
import logging
from typing import List, Dict, Optional
import yt_dlp

logger = logging.getLogger(__name__)

class InstagramReelsDownloader:
    def __init__(self, download_dir: str = "downloads", cookies_file: Optional[str] = None):
        self.download_dir = download_dir
        self.cookies_file = cookies_file
        os.makedirs(self.download_dir, exist_ok=True)

    def get_recent_reels_metadata(self, username: str, count: int = 5) -> List[Dict]:
        """
        Scrapes metadata for the latest public reels from an Instagram profile.
        Returns a list of dictionaries containing {id, url, title, description, uploader}.
        """
        profile_url = f"https://www.instagram.com/{username}/reels/"
        
        ydl_opts = {
            'extract_flat': True,
            'quiet': True,
            'no_warnings': True,
            'playlistend': count,
        }
        if self.cookies_file and os.path.exists(self.cookies_file):
            ydl_opts['cookiefile'] = self.cookies_file

        reels = []
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(profile_url, download=False)
                if not info:
                    logger.warning(f"Could not retrieve info for {profile_url}")
                    return []
                
                entries = info.get('entries', []) or []
                for entry in entries:
                    if not entry:
                        continue
                    reel_id = entry.get('id')
                    url = entry.get('url') or f"https://www.instagram.com/reel/{reel_id}/"
                    title = entry.get('title') or ""
                    description = entry.get('description') or title

                    reels.append({
                        "id": reel_id,
                        "url": url,
                        "title": title,
                        "description": description,
                        "uploader": entry.get('uploader') or username
                    })
        except Exception as e:
            logger.error(f"Error fetching reels list for @{username}: {e}")

        return reels

    def download_reel(self, reel_url: str, reel_id: str) -> Optional[Dict]:
        """
        Downloads a single Instagram reel in high quality (MP4).
        Returns metadata and local file path.
        """
        output_template = os.path.join(self.download_dir, f"{reel_id}.%(ext)s")
        
        ydl_opts = {
            'format': 'mp4/bestvideo+bestaudio/best',
            'outtmpl': output_template,
            'quiet': True,
            'no_warnings': True,
            'overwrites': True,
        }
        if self.cookies_file and os.path.exists(self.cookies_file):
            ydl_opts['cookiefile'] = self.cookies_file

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(reel_url, download=True)
                if not info:
                    return None

                # Locate downloaded file
                matching_files = glob.glob(os.path.join(self.download_dir, f"{reel_id}.*"))
                if not matching_files:
                    logger.error(f"Downloaded file for {reel_id} not found on disk.")
                    return None

                file_path = matching_files[0]
                caption = info.get('description') or info.get('title') or ""
                duration = info.get('duration') or 0

                return {
                    "id": reel_id,
                    "url": reel_url,
                    "file_path": file_path,
                    "caption": caption,
                    "duration": duration,
                    "uploader": info.get('uploader') or ""
                }
        except Exception as e:
            logger.error(f"Failed to download reel {reel_url}: {e}")
            return None

    def cleanup_file(self, file_path: str):
        """Removes temporary downloaded video file after upload."""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Cleaned up temporary file: {file_path}")
        except Exception as e:
            logger.warning(f"Could not delete {file_path}: {e}")
