# Instagram Reels to YouTube Shorts Automation Pipeline (Manga & Anime Exclusive)

Automate downloading public Instagram Reels and uploading them directly to your YouTube channel (**@DPBuddy**) as YouTube Shorts. Includes **strict content filtering to ensure only Manga, Manhwa, Manhua, and Anime content is uploaded**, with duplicate prevention and automated SEO formatting.

---

## 📁 Project Structure

```
insta-to-shorts/
├── config.json              # Configuration (Instagram target, tags, Manga filter, privacy)
├── requirements.txt         # Python dependencies
├── filter.py                # Strict Manga/Anime content filter & spam blocker
├── downloader.py            # Instagram scraper & MP4 downloader (yt-dlp)
├── transformer.py           # Caption cleaning, #Shorts hook generation, tags builder
├── uploader.py              # YouTube Data API v3 uploader (resumable chunked upload)
├── auth_setup.py            # One-time interactive Google OAuth setup
├── main.py                  # Main orchestrator & sync scheduler
├── run_local.bat            # Windows 1-click batch launcher
├── history.json             # Persistent log of uploaded/skipped reel IDs
└── .github/
    └── workflows/
        └── auto_upload.yml  # Serverless 24/7 cloud cron runner (GitHub Actions)
```

---

## 🛡️ Manga & Anime Only Filter (`filter.py`)

This pipeline features a **Strict Content Filter**:
1. **Allowed Themes:** Scans for keywords related to:
   - Formats: `manga`, `manhwa`, `manhua`, `anime`, `webtoon`, `light novel`
   - Tropes & Genres: `cultivation`, `murim`, `isekai`, `regression`, `system`, `reincarnation`, `necromancer`, `hunter`, `dungeon`, `martial arts`, `demon king`, `op mc`
   - Progress markers: `chapter`, `ch.`, `episode`, `ep.`, `season`
   - Series names: *Solo Leveling*, *Nano Machine*, *Martial Peak*, *TenSura / Slime*, *Demon Slayer*, *JJK*, etc.
2. **Blocked Themes:** Immediately rejects sponsored ads, giveaways, crypto/trading promos, and non-manga posts.
3. **Smart History:** Rejection reasons are logged into `history.json` as `SKIPPED_NOT_MANGA_ANIME` so the script doesn't waste bandwidth re-checking them.

You can customize or add your own keywords at any time in `config.json` under `"content_filter"`.

---

## 🚀 Quick Setup (Step-by-Step)

### Step 1: Install Python & Dependencies
If Python is not yet installed on your machine, install it via Windows PowerShell:
```powershell
winget install Python.Python.3.11
```
Open a terminal in this directory and install the required packages:
```bash
cd C:\Users\Qtonz\.gemini\antigravity\scratch\insta-to-shorts
pip install -r requirements.txt
```

---

### Step 2: Get Google Cloud Credentials (`client_secret.json`)

To allow the script to upload videos to your YouTube channel:
1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project (e.g., `DPBuddy-Shorts-Uploader`).
3. Search for **YouTube Data API v3** and click **Enable**.
4. Go to **APIs & Services > OAuth consent screen**:
   - User Type: **External**
   - App Name: `DPBuddy Uploader`
   - User support email: your email
   - Under **Test Users**, click **Add Users** and enter your Google account email that manages the `@DPBuddy` channel.
5. Go to **APIs & Services > Credentials**:
   - Click **Create Credentials > OAuth client ID**.
   - Application type: **Desktop app**.
   - Name: `Shorts Desktop Client`.
   - Click **Create**, then click **Download JSON**.
6. Rename the downloaded file to `client_secret.json` and place it in this project folder.

---

### Step 3: Authorize Your Channel (One-Time)

Run the one-time authentication script:
```bash
python auth_setup.py
```
* Your web browser will open asking you to sign in with your Google account.
* Select the account that owns/manages **DP Buddy**.
* Accept the permissions for YouTube upload.
* The script will automatically generate `token.json`. Once this is generated, **no further browser interaction is ever needed**; tokens refresh automatically in the background.

---

### Step 4: Configure Your Target & Upload Rules

Open `config.json` and adjust:
```json
{
  "instagram_target": {
    "username": "target_manga_page",    // Public Instagram username to fetch reels from
    "check_recent_count": 8
  },
  "content_filter": {
    "enabled": true,
    "strict_mode": true
  },
  "youtube_settings": {
    "privacy_status": "unlisted",        // Set to "unlisted" or "private" to test, or "public" for live
    "max_uploads_per_run": 2,            // 1-2 recommended per batch
    "default_tags": ["manga", "manhwa", "dpbuddy", "shorts"]
  }
}
```

---

### Step 5: Test the Pipeline

#### 1. Dry Run (Verifies Manga/Anime filtering & titles without uploading)
```bash
python main.py --dry-run
```

#### 2. Test Single Reel URL Directly
```bash
python main.py --single-url "https://www.instagram.com/reel/C_xxxxxxx/"
```

#### 3. Run Live Sync
```bash
python main.py
```

---

## ⏰ How to Run 24/7 (Choose One)

### Option A: Free Serverless Cloud (GitHub Actions) — Recommended
You don't need to keep your PC turned on:
1. Create a **Private** repository on GitHub and push this code.
2. Go to repository **Settings > Secrets and variables > Actions > New repository secret**:
   - `CLIENT_SECRET_JSON`: Paste the raw text contents of your `client_secret.json`.
   - `TOKEN_JSON`: Paste the raw text contents of your generated `token.json`.
3. The included workflow (`.github/workflows/auto_upload.yml`) will automatically run every 6 hours, check for new reels, filter for manga/anime, upload them to YouTube, and commit `history.json` so no reel is ever uploaded twice.

### Option B: Local Windows Task Scheduler
If you prefer running it locally on your PC:
1. Open Windows **Task Scheduler**.
2. Click **Create Basic Task**.
3. Trigger: **Daily** or **Repeat every 4 hours**.
4. Action: **Start a program**.
5. Program/script: browse to `run_local.bat` in this folder.
