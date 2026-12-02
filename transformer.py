import re
from typing import Dict, Tuple

class CaptionTransformer:
    @staticmethod
    def clean_text(text: str) -> str:
        """Removes excessive whitespace and unwanted boilerplate text."""
        if not text:
            return ""
        # Remove multiple newlines
        cleaned = re.sub(r'\n{3,}', '\n\n', text).strip()
        return cleaned

    @staticmethod
    def generate_youtube_metadata(
        raw_caption: str,
        default_tags: list,
        append_hashtags: str = "#mangaedit #manga #manhwa #manhwarealm #shorts",
        source_url: str = "",
        mandatory_tags: list = None,
    ) -> Tuple[str, str, list]:
        """
        Transforms Instagram caption into:
        1. Optimized YouTube Title (Max 100 chars, includes #Shorts)
        2. Clean YouTube Description with hashtags and credits
        3. YouTube Tags list
        """
        lines = [line.strip() for line in raw_caption.splitlines() if line.strip()]
        
        # 1. Title Generation
        # Use first non-empty line as primary hook
        first_line = lines[0] if lines else "New Manhwa Recommendation"
        
        # Strip hashtags from the title candidate line
        title_candidate = re.sub(r'#\S+', '', first_line).strip()
        if not title_candidate:
            title_candidate = "Epic Manhwa Highlight"
            
        # Ensure #Shorts tag fits within 95 chars
        suffix = " #Shorts"
        max_title_len = 95 - len(suffix)
        if len(title_candidate) > max_title_len:
            # Cut at the last word boundary
            title_candidate = title_candidate[:max_title_len].rsplit(' ', 1)[0]
            
        youtube_title = f"{title_candidate}{suffix}"

        # 2. Description Generation
        description_parts = [
            raw_caption.strip()[:1000],
            "",
            "---",
            f"Source Reel: {source_url}" if source_url else "",
            "Subscribe to @ManhwaRealmShorts for daily manga & manhwa recommendations!",
            "",
            append_hashtags
        ]
        youtube_description = "\n".join([p for p in description_parts if p is not None])

        # 3. Tags (Mandatory channel tags always first)
        channel_tags = mandatory_tags if mandatory_tags is not None else ["Manhwa Realm", "manhwarealm", "ManhwaRealmShorts"]
        extracted_tags = re.findall(r'#(\w+)', raw_caption)
        combined_tags = list(dict.fromkeys(channel_tags + default_tags + [t.lower() for t in extracted_tags[:10]]))

        return youtube_title, youtube_description, combined_tags
