import os
import re
import math
import wave
import shutil
import struct
import asyncio
import logging
import subprocess
from io import BytesIO
from typing import List, Dict, Tuple, Optional

import requests
import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

WIDTH, HEIGHT = 1080, 1920
FPS = 30

ANILIST_QUERY = """
query ($page: Int, $perPage: Int, $type: MediaType, $country: CountryCode, $sort: [MediaSort]) {
  Page(page: $page, perPage: $perPage) {
    media(type: $type, countryOfOrigin: $country, sort: $sort, isAdult: false) {
      id
      type
      title {
        english
        romaji
      }
      averageScore
      chapters
      episodes
      status
      genres
      coverImage {
        extraLarge
        large
      }
      bannerImage
      characters(sort: FAVOURITES_DESC, perPage: 4) {
        nodes {
          name {
            full
          }
          image {
            large
          }
        }
      }
      description(asHtml: false)
      siteUrl
    }
  }
}
"""


def find_bold_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def find_regular_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


class OriginalShortGenerator:
    def __init__(self, output_dir: str = "generated_shorts", voice: str = "en-US-AndrewMultilingualNeural", voice_rate: str = "+12%"):
        self.output_dir = output_dir
        self.voice = voice
        self.voice_rate = voice_rate
        os.makedirs(self.output_dir, exist_ok=True)

    def fetch_candidates(
        self,
        media_type: str = "MANGA",
        country: str = "KR",
        page: int = 1,
        per_page: int = 15,
        sort: str = "TRENDING_DESC",
    ) -> List[Dict]:
        resp = requests.post(
            "https://graphql.anilist.co",
            json={
                "query": ANILIST_QUERY,
                "variables": {
                    "page": page,
                    "perPage": per_page,
                    "type": media_type,
                    "country": country,
                    "sort": [sort],
                },
            },
            timeout=20,
        )
        resp.raise_for_status()
        return resp.json()["data"]["Page"]["media"]

    @staticmethod
    def clean_description(raw: str) -> str:
        if not raw:
            return ""
        text = re.sub(r"<[^>]+>", " ", raw)
        text = re.sub(r"\(Source:.*?\)", "", text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"Note:.*", "", text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def get_display_title(media: Dict) -> str:
        return (media["title"].get("english") or media["title"].get("romaji") or "Unknown Series").strip()

    def build_narration_script(self, media: Dict, medium_label: str) -> str:
        """
        Builds a tight, high-retention 14-18 second Shorts script:
        1. Curiosity-gap scroll-stopper hook
        2. 1-2 ultra-punchy premise sentences (<= 32 words)
        3. Comment-bait rating CTA
        """
        title = self.get_display_title(media)
        score = media.get("averageScore") or 85
        genres = media.get("genres") or ["Action", "Fantasy"]
        top_genre = genres[0] if genres else "Action"
        med_lower = medium_label.lower()
        verb = "watch" if med_lower == "anime" else "read"
        past_verb = "watched" if med_lower == "anime" else "read"

        hooks = [
            f"Stop scrolling if you love insane {top_genre.lower()} {med_lower}!",
            f"Everyone is sleeping on this {top_genre.lower()} {med_lower}!",
            f"Wait until you hear the premise of {title}!",
            f"If you loved Solo Leveling, {verb} {title} next!",
            f"This {score} percent rated {med_lower} hooks you in chapter one!",
        ]
        hook = hooks[media["id"] % len(hooks)]

        desc = self.clean_description(media.get("description", ""))
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", desc) if len(s.strip()) > 15]
        body_sentences = []
        word_count = 0
        for s in sentences[:2]:
            words = s.split()
            if word_count + len(words) > 32 and body_sentences:
                break
            body_sentences.append(s)
            word_count += len(words)

        if not body_sentences:
            body_sentences = [f"Expect nonstop {top_genre.lower()} twists and an unstoppable protagonist."]

        # Mention title cleanly if hook didn't include it
        intro_bridge = "" if title.lower() in hook.lower() else f"It is called {title}. "
        outro = f"Have you {past_verb} this yet? Rate it out of ten in the comments!"

        return f"{hook} {intro_bridge}{' '.join(body_sentences)} {outro}"

    def build_youtube_metadata(
        self,
        media: Dict,
        medium_label: str,
        default_tags: List[str],
        append_hashtags: str,
        mandatory_tags: List[str] = None,
    ) -> Tuple[str, str, List[str]]:
        title = self.get_display_title(media)
        score = media.get("averageScore") or 85
        genres = media.get("genres") or ["Action", "Fantasy"]
        top_genre = genres[0] if genres else "Action"
        desc = self.clean_description(media.get("description", ""))
        site_url = media.get("siteUrl", "")
        verb = "Watch" if medium_label.lower() == "anime" else "Read"

        title_templates = [
            f"Stop Scrolling! This {medium_label} Is Insane: {title}",
            f"Everyone Is Sleeping On This {top_genre} {medium_label}: {title}",
            f"If You Loved Solo Leveling, {verb} {title}",
            f"This {score}% Rated {medium_label} Hooks You Fast: {title}",
        ]
        suffix = " #Shorts"
        candidate = title_templates[media["id"] % len(title_templates)]
        max_len = 95 - len(suffix)
        if len(candidate) > max_len:
            candidate = candidate[:max_len].rsplit(" ", 1)[0]
        yt_title = f"{candidate}{suffix}"

        count_info = ""
        if media.get("chapters"):
            count_info = f"Chapters: {media['chapters']}"
        elif media.get("episodes"):
            count_info = f"Episodes: {media['episodes']}"

        desc_lines = [
            f"{title} is a must-{'watch' if medium_label.lower() == 'anime' else 'read'} {', '.join(genres[:2])} {medium_label} rated {score}% by fans!",
            "",
            desc[:700],
            "",
            f"Series: {title} | Category: {medium_label} | Score: {score}%",
            f"Genres: {', '.join(genres[:4])}",
        ]
        if count_info:
            desc_lines.append(count_info)
        desc_lines.extend([
            "",
            f"Have you {'watched' if medium_label.lower() == 'anime' else 'read'} {title}? Rate it 1-10 in the comments!",
            "Subscribe to @ManhwaRealmShorts for 3 daily Manhwa, Manga & Anime picks!",
            "",
            append_hashtags,
        ])
        yt_desc = "\n".join([line for line in desc_lines if line is not None])

        # Mandatory channel name/handle tags placed FIRST so they are never truncated
        channel_tags = mandatory_tags if mandatory_tags is not None else ["Manhwa Realm", "manhwarealm", "ManhwaRealmShorts"]
        genre_tags = [f"{g.lower()} {medium_label.lower()}" for g in genres[:3]] + [g.lower() for g in genres[:3]]
        title_slug = re.sub(r"[^a-zA-Z0-9\s]", "", title).lower().strip()
        raw_tags = channel_tags + [
            title_slug,
            f"{title_slug} {medium_label.lower()}" if title_slug else "",
            medium_label.lower(),
            f"{medium_label.lower()} recommendations",
            f"best {medium_label.lower()}",
            f"top {medium_label.lower()}",
        ] + genre_tags + default_tags
        tags = []
        total_len = 0
        for t in dict.fromkeys([x.strip() for x in raw_tags if x and x.strip()]):
            if total_len + len(t) + 1 > 450:
                break
            tags.append(t)
            total_len += len(t) + 1
        return yt_title, yt_desc, tags

    async def _synthesize_voiceover(self, script: str, out_mp3: str) -> Tuple[float, List[Dict]]:
        communicate = edge_tts.Communicate(script, self.voice, rate=self.voice_rate, boundary="WordBoundary")
        timings = []
        last_end = 0.0

        with open(out_mp3, "wb") as audio_file:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_file.write(chunk["data"])
                elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                    start_sec = chunk["offset"] / 10_000_000.0
                    dur_sec = chunk["duration"] / 10_000_000.0
                    end_sec = start_sec + dur_sec
                    last_end = max(last_end, end_sec)
                    if chunk["type"] == "WordBoundary":
                        timings.append({"text": chunk["text"], "start": start_sec, "end": end_sec})

        return max(last_end + 0.6, 5.0), timings

    @staticmethod
    def _group_caption_chunks(timings: List[Dict], fallback_text: str, total_dur: float, words_per_chunk: int = 3) -> List[Dict]:
        if not timings:
            words = fallback_text.split()
            chunks = [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]
            step = total_dur / max(len(chunks), 1)
            return [{"text": c, "start": i * step, "end": (i + 1) * step} for i, c in enumerate(chunks)]

        chunks = []
        cur = []
        for w in timings:
            cur.append(w)
            ends_sentence = w["text"].endswith((".", "!", "?"))
            if len(cur) >= words_per_chunk or ends_sentence:
                chunks.append({
                    "text": " ".join(x["text"] for x in cur),
                    "start": cur[0]["start"],
                    "end": cur[-1]["end"],
                })
                cur = []
        if cur:
            chunks.append({
                "text": " ".join(x["text"] for x in cur),
                "start": cur[0]["start"],
                "end": cur[-1]["end"],
            })

        for i in range(len(chunks) - 1):
            chunks[i]["end"] = max(chunks[i]["end"], chunks[i + 1]["start"])
        if chunks:
            chunks[-1]["end"] = total_dur
        return chunks

    @staticmethod
    def _generate_ambient_wav(out_wav: str, duration_sec: float, sample_rate: int = 44100):
        """Synthesizes a 100% original copyright-free dark synth pulse pad."""
        freqs = [110.0, 164.81, 220.0, 261.63, 329.63]
        num_samples = int(duration_sec * sample_rate)
        amp = 0.045

        with wave.open(out_wav, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)

            chunk_size = 4096
            for start in range(0, num_samples, chunk_size):
                end = min(start + chunk_size, num_samples)
                frames = bytearray()
                for n in range(start, end):
                    t = n / sample_rate
                    env = min(1.0, t / 0.8) * min(1.0, (duration_sec - t) / 0.8)
                    pulse = 0.70 + 0.30 * math.sin(2 * math.pi * 0.5 * t)
                    val = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
                    sample = int(max(-1.0, min(1.0, val * amp * env * pulse)) * 32767)
                    frames.extend(struct.pack("<h", sample))
                wf.writeframes(frames)

    @staticmethod
    def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
        words = text.split()
        lines, cur = [], ""
        for w in words:
            test = f"{cur} {w}".strip()
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= max_width:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    @staticmethod
    def _download_image(url: str) -> Optional[Image.Image]:
        if not url or "default.jpg" in url:
            return None
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            return Image.open(BytesIO(resp.content)).convert("RGB")
        except Exception:
            return None

    def _collect_scene_images(self, media: Dict) -> Tuple[Image.Image, List[Image.Image]]:
        """Collects cover art + character portraits + banner image for dynamic multi-scene cuts."""
        cover_url = media["coverImage"].get("extraLarge") or media["coverImage"].get("large")
        cover_img = self._download_image(cover_url)
        if not cover_img:
            raise RuntimeError("Cover image could not be downloaded.")

        scenes = [cover_img]
        # Add character art + banner
        char_nodes = (media.get("characters") or {}).get("nodes") or []
        for node in char_nodes:
            img_url = (node.get("image") or {}).get("large")
            im = self._download_image(img_url)
            if im:
                scenes.append(im)
            if len(scenes) >= 4:
                break

        if media.get("bannerImage") and len(scenes) < 5:
            banner_im = self._download_image(media["bannerImage"])
            if banner_im:
                scenes.insert(2 if len(scenes) >= 2 else 1, banner_im)

        return cover_img, scenes[:5]

    def _create_layout_assets(
        self,
        media: Dict,
        medium_label: str,
        cover_img: Image.Image,
        scenes: List[Image.Image],
        work_dir: str,
    ) -> Tuple[List[str], str]:
        bg = cover_img.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=38))
        dark_tint = Image.new("RGB", (WIDTH, HEIGHT), (10, 8, 20))
        bg = Image.blend(bg, dark_tint, alpha=0.72).convert("RGBA")

        card_w, card_h = 680, 960
        card_x = (WIDTH - card_w) // 2
        card_y = 320

        mask = Image.new("L", (WIDTH, HEIGHT), 255)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.rounded_rectangle([card_x, card_y, card_x + card_w, card_y + card_h], radius=34, fill=0)
        bg.putalpha(mask)

        draw = ImageDraw.Draw(bg)
        draw.rounded_rectangle(
            [card_x - 4, card_y - 4, card_x + card_w + 4, card_y + card_h + 4],
            radius=38,
            outline=(157, 78, 221, 255),
            width=6,
        )

        # Top Brand Badge
        brand_font = find_bold_font(32)
        brand_text = f"MANHWA REALM  |  {medium_label.upper()}"
        bb = draw.textbbox((0, 0), brand_text, font=brand_font)
        bw = bb[2] - bb[0] + 64
        bx = (WIDTH - bw) // 2
        draw.rounded_rectangle([bx, 72, bx + bw, 136], radius=32, fill=(106, 27, 154, 240), outline=(199, 125, 255, 255), width=3)
        draw.text((WIDTH // 2, 104), brand_text, font=brand_font, fill=(255, 255, 255, 255), anchor="mm")

        # Title
        title = self.get_display_title(media)
        title_font = find_bold_font(46)
        title_lines = self._wrap_text(draw, title.upper(), title_font, WIDTH - 120)[:2]
        ty = 212 if len(title_lines) == 1 else 186
        for line in title_lines:
            draw.text((WIDTH // 2, ty), line, font=title_font, fill=(255, 255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0, 235))
            ty += 54

        # Score & Genres Pill
        score = media.get("averageScore") or 85
        genres = " / ".join((media.get("genres") or ["Action", "Fantasy"])[:3]).upper()
        meta_font = find_bold_font(28)
        meta_text = f"SCORE: {score}%   |   {genres}"
        mb = draw.textbbox((0, 0), meta_text, font=meta_font)
        mw = min(WIDTH - 80, mb[2] - mb[0] + 64)
        mx = (WIDTH - mw) // 2
        draw.rounded_rectangle([mx, 1310, mx + mw, 1370], radius=28, fill=(24, 18, 42, 235), outline=(0, 212, 255, 220), width=2)
        draw.text((WIDTH // 2, 1340), meta_text, font=meta_font, fill=(0, 229, 255, 255), anchor="mm")

        # Bottom CTA
        cta_font = find_bold_font(28)
        draw.text((WIDTH // 2, 1825), "RATE 1-10 IN COMMENTS  |  @ManhwaRealmShorts", font=cta_font, fill=(220, 220, 240, 230), anchor="mm")

        overlay_path = os.path.join(work_dir, "overlay_ui.png")
        bg.save(overlay_path)

        # Save each scene cleanly center-cropped to 1020x1440 (3:4.23 matches 680x960 card aspect)
        scene_paths = []
        for idx, simg in enumerate(scenes):
            fitted = ImageOps.fit(simg, (1020, 1440), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
            sp = os.path.join(work_dir, f"scene_{idx:02d}.png")
            fitted.save(sp)
            scene_paths.append(sp)

        return scene_paths, overlay_path

    def _render_caption_pngs(self, chunks: List[Dict], work_dir: str) -> List[Dict]:
        cap_font = find_bold_font(56)
        rendered = []
        for idx, ch in enumerate(chunks):
            img = Image.new("RGBA", (WIDTH, 320), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            lines = self._wrap_text(draw, ch["text"].upper(), cap_font, WIDTH - 140)[:3]

            y = 160 - (len(lines) - 1) * 36
            for line in lines:
                draw.text(
                    (WIDTH // 2, y),
                    line,
                    font=cap_font,
                    fill=(255, 230, 0, 255),
                    anchor="mm",
                    stroke_width=8,
                    stroke_fill=(0, 0, 0, 255),
                )
                y += 72

            p = os.path.join(work_dir, f"cap_{idx:03d}.png")
            img.save(p)
            rendered.append({"path": p, "start": ch["start"], "end": ch["end"]})
        return rendered

    def generate_short(self, media: Dict, medium_label: str) -> Optional[str]:
        """Generates a dynamic multi-scene 1080x1920 MP4 Short and returns its local path."""
        media_id = media["id"]
        work_dir = os.path.join(self.output_dir, f"tmp_{media_id}")
        os.makedirs(work_dir, exist_ok=True)
        output_mp4 = os.path.join(self.output_dir, f"short_{media_id}.mp4")

        try:
            script = self.build_narration_script(media, medium_label)
            logger.info(f"Generated Narration Script ({medium_label}): {script}")

            voice_mp3 = os.path.join(work_dir, "voice.mp3")
            duration, timings = asyncio.run(self._synthesize_voiceover(script, voice_mp3))
            logger.info(f"Synthesized voiceover ({duration:.2f}s, {len(timings)} word timestamps)")

            chunks = self._group_caption_chunks(timings, script, duration, words_per_chunk=3)
            bgm_wav = os.path.join(work_dir, "bgm.wav")
            self._generate_ambient_wav(bgm_wav, duration)

            cover_img, scenes = self._collect_scene_images(media)
            logger.info(f"Collected {len(scenes)} visual scenes (cover + characters/banner)")
            scene_paths, overlay_path = self._create_layout_assets(media, medium_label, cover_img, scenes, work_dir)
            caption_assets = self._render_caption_pngs(chunks, work_dir)

            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()

            # Inputs:
            # 0..N-1 : scene images (looped)
            # N      : overlay_ui.png
            # N+1    : voice.mp3
            # N+2    : bgm.wav
            # N+3..  : caption PNGs
            n_scenes = len(scene_paths)
            ui_idx = n_scenes
            voice_idx = n_scenes + 1
            bgm_idx = n_scenes + 2
            cap_start_idx = n_scenes + 3

            cmd = [ffmpeg_exe, "-y"]
            for sp in scene_paths:
                cmd.extend(["-loop", "1", "-i", sp])
            cmd.extend(["-i", overlay_path, "-i", voice_mp3, "-i", bgm_wav])
            for cap in caption_assets:
                cmd.extend(["-i", cap["path"]])

            filters = []
            # Build animated zoompan per scene with smooth xfade transitions
            trans_dur = 0.30 if n_scenes > 1 else 0.0
            clip_dur = (duration + (n_scenes - 1) * trans_dur) / n_scenes + 0.15
            clip_frames = int(math.ceil(clip_dur * FPS))

            for idx in range(n_scenes):
                if idx % 2 == 0:
                    # Smooth zoom in
                    z_expr = "min(zoom+0.0020,1.18)"
                else:
                    # Smooth zoom out from 1.18 -> 1.00
                    z_expr = "if(lte(zoom,1.0),1.18,max(1.0,zoom-0.0020))"
                filters.append(
                    f"[{idx}:v]scale=1020:1440,zoompan=z='{z_expr}':d={clip_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=680x960:fps={FPS},setpts=PTS-STARTPTS[sc{idx}]"
                )

            if n_scenes == 1:
                slideshow_label = "sc0"
            else:
                transitions = ["fade", "wipeleft", "slideright", "smoothleft"]
                prev_label = "sc0"
                effective_step = clip_dur - 0.15 - trans_dur
                for idx in range(1, n_scenes):
                    out_label = f"xf{idx}"
                    offset = max(0.2, idx * effective_step)
                    tr = transitions[(idx - 1) % len(transitions)]
                    filters.append(
                        f"[{prev_label}][sc{idx}]xfade=transition={tr}:duration={trans_dur:.2f}:offset={offset:.3f}[{out_label}]"
                    )
                    prev_label = out_label
                slideshow_label = prev_label

            filters.append(
                f"color=c=#0a0814:s={WIDTH}x{HEIGHT}:d={duration:.2f}:r={FPS}[base];"
                f"[base][{slideshow_label}]overlay=x=200:y=320:shortest=1[with_cover];"
                f"[with_cover][{ui_idx}:v]overlay=0:0[with_ui]"
            )

            last_v = "with_ui"
            for i, cap in enumerate(caption_assets):
                in_idx = cap_start_idx + i
                out_v = f"vcap{i}"
                filters.append(
                    f"[{last_v}][{in_idx}:v]overlay=0:1410:enable='between(t,{cap['start']:.3f},{cap['end']:.3f})'[{out_v}]"
                )
                last_v = out_v

            filters.append(
                f"[{voice_idx}:a]volume=1.4[v_audio];[{bgm_idx}:a]volume=0.22[b_audio];"
                f"[v_audio][b_audio]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
            )

            cmd.extend([
                "-filter_complex", ";".join(filters),
                "-map", f"[{last_v}]",
                "-map", "[aout]",
                "-t", f"{duration:.2f}",
                "-c:v", "libx264",
                "-preset", "medium",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                output_mp4,
            ])

            logger.info("Rendering multi-scene 1080x1920 Short via ffmpeg...")
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0:
                logger.error(f"FFmpeg render failed:\n{res.stderr}")
                return None

            size_mb = os.path.getsize(output_mp4) / (1024 * 1024)
            logger.info(f"Rendered Short: {output_mp4} ({size_mb:.2f} MB, {duration:.1f}s)")
            return output_mp4

        except Exception as e:
            logger.error(f"Failed generating Short for AniList ID {media_id}: {e}")
            return None
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
