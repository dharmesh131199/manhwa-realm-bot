# 🚀 New Manga & Anime YouTube Channel Setup Kit

Use this guide to set up your new YouTube channel in **YouTube Studio** (`studio.youtube.com`). Everything is pre-written and optimized for the YouTube Shorts algorithm.

---

## 1. Channel Identity & Branding

Choose one of these proven channel identities:

### 🌟 Top Recommendation: **Manhwa Realm**
* **Handle:** `@ManhwaRealmShorts` or `@TheManhwaRealm`
* **Tagline:** The Ultimate Destination for Manhwa, Manga & Anime Highlights

### Alternative Options:
* **MangaSphere** (`@MangaSphereShorts` / `@MangaSphereDaily`)
* **Murim Nexus** (`@MurimNexus` / `@MurimNexusShorts`)
* **Solo Manga** (`@SoloMangaShorts` / `@SoloMangaVault`)

---

## 2. Channel Description (About Section)
*Paste this into **YouTube Studio > Customization > Basic info > Description**:*

```text
Welcome to Manhwa Realm — your daily source for fast, spoiler-free Manhwa, Manga, Manhua, and Anime recommendations! 🔥

Every day we spotlight top-rated and trending series with quick story hooks, fan ratings, and hidden gems you need on your reading list.

⚡ 3 New Narrated Shorts Every Day!
☛ Hit SUBSCRIBE and turn on 🔔 NOTIFICATIONS to discover your next favorite series!

📧 Business & Inquiries: [your-email@gmail.com]

ℹ️ Note: Artwork is used strictly for commentary, review, and recommendation purposes under fair use. All rights belong to their respective authors and publishers.
```

---

## 3. Algorithmic Channel Keywords
*Paste this comma-separated list into **YouTube Studio > Settings > Channel > Basic info > Keywords**:*

```text
manhwa recommendations, manga recommendations, anime recommendations, manhwa shorts, manga shorts, best manhwa to read, top manhwa, trending manhwa, solo leveling like manhwa, cultivation manhwa, system manhwa, regression manhwa, murim manhwa, action manhwa, manhua, webtoon, manhwa recap, anime picks, manhwa realm
```

---

## 4. Default Upload Settings
*Go to **YouTube Studio > Settings > Upload defaults**:*

### Basic info tab:
* **Title:** Leave blank *(the automation generates custom curiosity hook titles automatically)*.
* **Description:**
```text
🔥 Welcome to Manhwa Realm — fast, spoiler-free Manhwa, Manga, Manhua & Anime recommendations!

📖 Have you read or watched this series? Rate it 1–10 in the comments!
🔔 Subscribe to @ManhwaRealmShorts for 3 daily picks!

---
ℹ️ FAIR USE & ATTRIBUTION:
Artwork and synopsis commentary are used for review, recommendation, and transformative storytelling. All rights belong to their respective authors and publishers.

#manhwa #manga #anime #manhwarealm #mangarecommendations #shorts
```
* **Visibility:** `Public`
* **Tags:**
```text
manhwa, manga, manhua, anime, manhwa recommendations, manga recommendations, anime recommendations, manhwa shorts, manhwa realm, shorts
```

### Advanced settings tab:
* **License:** Standard YouTube License
* **Category:** `Entertainment` (or `Film & Animation`)
* **Video language:** `English`
* **Caption certification:** `This content has never aired on television in the U.S.`
* **Title and description language:** `English`
* **Comments:** `On` (Allow all or Hold potentially inappropriate comments)

---

## 5. Starter Playlists to Create Immediately
*Go to **YouTube Studio > Content > Playlists > New playlist**:*

1. **🔥 Must-Read Manhwa Masterpieces**
2. **⚡ Overpowered MC & System Manhwa**
3. **🥋 Cultivation & Murim Legends**
4. **🗡️ Action & Regression Webtoons**
5. **✨ Epic Anime Edits & Moments**

---

## 6. Channel Artwork (Avatar & Banner)

* **Profile Picture (800 x 800 px):**
  * *Concept:* Stylized silhouette or close-up of a manhwa protagonist with glowing eyes (violet or electric blue) on a dark gradient.
  * *AI Generation Prompt (Midjourney / DALL-E / Gemini):*
    > `Stylized manhwa male protagonist with glowing violet eyes and dark aura, sharp anime lineart, cinematic dark neon background, circular emblem avatar style, 8k resolution, trending on ArtStation`

* **Channel Banner (2560 x 1440 px, Safe Area: 1546 x 423 px):**
  * *Concept:* Diagonal cut manhwa panels tearing through dark space with neon energy lightning and your channel name in the center.
  * *AI Generation Prompt:*
    > `Epic wide panoramic banner featuring manga and manhwa comic panels tearing through dark space with neon cyan and purple energy lightning, clean dark center space for typography, 2560x1440, hyper-detailed`

---

## 7. Connecting Your Automation to the New Channel

When your new channel is created, connect the automation script in 3 quick steps:

1. In [Google Cloud Console](https://console.cloud.google.com/), ensure the Google account owning your **new channel** is listed under **Test Users** in the OAuth Consent Screen.
2. In the `insta-to-shorts` folder, **delete `token.json`** (if one exists).
3. Run:
   ```bash
   python auth_setup.py
   ```
4. In the browser window, select your **new channel** account to grant upload permission.
5. A fresh `token.json` is generated, and the bot will now automatically upload to your **new channel**!
