import re
import logging
from typing import Tuple, List, Dict

logger = logging.getLogger(__name__)

# Core keywords defining Manga, Manhwa, Manhua, and Anime content
DEFAULT_MANGA_ANIME_KEYWORDS = [
    # Mediums & Formats
    "manga", "manhwa", "manhua", "anime", "webtoon", "webtoons", "webnovel", "light novel",
    "otaku", "cosplay", "scan", "scans", "mangaedit", "mangaedits", "manhwaedit", "manhwaedits",
    "animedit", "animeedit", "animeedits", "webtoonedit", "webtoonedits",
    
    # Common Tropes & Subgenres (Murim, Cultivation, Isekai, System)
    "cultivation", "cultivator", "murim", "isekai", "reincarnation", "reincarnated",
    "regression", "regressor", "system", "necromancer", "hunter", "dungeon",
    "martial art", "martial arts", "wuxia", "xianxia", "demon king", "demon lord",
    "leveling", "overpowered", "op mc", "villainess", "constellation", "awakened",
    "magic", "monarch", "shadow monarch", "sovereign", "zenith", "tower of god",
    
    # Progress / Chapter indicators
    "chapter", "ch.", "ep.", "episode", "season", "vol.", "volume",
    
    # Major Known Series Titles / Franchises (including hashtag forms)
    "solo leveling", "sololeveling", "nano machine", "nanomachine", "martial peak", "martialpeak",
    "magic emperor", "magicemperor", "tensura", "rimuru", "guy crimson", "diablo", "slime",
    "demon slayer", "demonslayer", "kimetsu", "jujutsu kaisen", "jujutsukaisen", "jjk",
    "naruto", "one piece", "onepiece", "bleach", "attack on titan", "attackontitan", "aot",
    "chainsaw man", "chainsawman", "black clover", "blackclover",
    "lookism", "wind breaker", "windbreaker", "omniscient reader", "omniscientreadersviewpoint",
    "orv", "the beginning after the end", "tbate", "catastrophic necromancer",
    "scumbag tycoon", "peerless regression", "rich tycoon", "remarried empress",
    "theremarriedempress", "towerofgod", "unordinary", "true beauty", "lore olympus"
]

DEFAULT_BLOCKED_KEYWORDS = [
    "giveaway", "sponsored", "promo", "crypto", "trading", "forex",
    "dropshipping", "paid collaboration", "discount code", "dm for credit"
]

class ContentFilter:
    def __init__(self, filter_config: Dict = None):
        cfg = filter_config or {}
        self.enabled = cfg.get("enabled", True)
        self.strict_mode = cfg.get("strict_mode", True)
        
        # Merge default manga/anime keywords with any custom keywords from config
        custom_allowed = cfg.get("allowed_keywords", [])
        self.allowed_keywords = set([k.lower() for k in DEFAULT_MANGA_ANIME_KEYWORDS])
        self.allowed_keywords.update([k.lower() for k in custom_allowed])
        
        custom_blocked = cfg.get("blocked_keywords", [])
        self.blocked_keywords = set([k.lower() for k in DEFAULT_BLOCKED_KEYWORDS])
        self.blocked_keywords.update([k.lower() for k in custom_blocked])
        
        self.min_matches = cfg.get("min_keyword_matches", 1)

    def evaluate(self, caption: str, title: str = "", tags: List[str] = None) -> Tuple[bool, str]:
        """
        Evaluates whether a reel is manga/anime content.
        Returns:
            (is_valid: bool, reason: str)
        """
        if not self.enabled:
            return True, "Filter disabled in config"

        # Combine all text components into lowercased search corpus
        corpus_parts = [caption or "", title or ""]
        if tags:
            corpus_parts.extend(tags)
        full_text = " ".join(corpus_parts).lower()

        # 1. Check for Blocked / Spam Keywords
        for blocked in self.blocked_keywords:
            pattern = r'\b' + re.escape(blocked) + r'\b'
            if re.search(pattern, full_text):
                return False, f"Blocked keyword matched: '{blocked}'"

        # 2. Check for Manga / Anime Keywords
        matches_found = []
        for kw in self.allowed_keywords:
            pattern = r'\b' + re.escape(kw) + r'\b' if len(kw) > 3 else re.escape(kw)
            if re.search(pattern, full_text):
                matches_found.append(kw)

        if len(matches_found) >= self.min_matches:
            match_str = ", ".join(matches_found[:4])
            return True, f"Verified Manga/Anime content (matched: {match_str})"

        # If strict mode is enabled, reject any content that lacks manga/anime markers
        if self.strict_mode:
            return False, "Rejected: No manga/anime/manhwa keywords detected in caption or tags"

        return True, "Allowed (non-strict mode)"
