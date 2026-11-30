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
Welcome to your daily source for the best Manga, Manhwa, Manhua, and Anime edits! 🔥

We bring you thrilling recommendations, overpowered main character moments, cultivation lore, and hidden gems across the webtoon universe.

⚡ New Shorts Uploaded Daily!
☛ Hit SUBSCRIBE and turn on 🔔 NOTIFICATIONS to never miss a recommendation!

📧 Business & Inquiries: [your-email@gmail.com]

⚠️ Disclaimer: All rights belong to their respective authors, artists, and scanlation studios. If you are a copyright owner and want your content removed or credited differently, please contact us directly at [your-email@gmail.com] and we will address it promptly!
```

---

## 3. Algorithmic Channel Keywords
*Paste this comma-separated list into **YouTube Studio > Settings > Channel > Basic info > Keywords**:*

```text
manga, manhwa, manhua, anime, manga shorts, manhwa shorts, best manhwa, top 10 manhwa, cultivation manhwa, system manhwa, regression manhwa, solo leveling, nano machine, martial peak, isekai, op mc, manga recommendation, anime edits, manga edit, webtoon, murim, action manhwa, reincarnation manhwa
```

---

## 4. Default Upload Settings
*Go to **YouTube Studio > Settings > Upload defaults**:*

### Title:
Leave blank (the automation generates custom hook titles automatically).

### Description:
```text
🔥 Welcome to the channel! Your daily destination for the best Manga, Manhwa, and Anime highlights.

📖 Series Name: [Check Video / Pinned Comment]
🔔 Subscribe for daily Manga & Manhwa recommendations!

---
⚠️ COPYRIGHT & FAIR USE DISCLAIMER:
All rights belong to their respective original authors, illustrators, and publishers. If you own the rights to any material featured here and wish to have it credited or removed, please contact us at [your-email@gmail.com].

#manga #manhwa #anime #mangarecommendations #shorts #mangaedit #manhua #webtoon
```

### Visibility:
Set to **Public** (or **Unlisted** if you prefer to review videos first).

### Category:
* **Entertainment** (Category ID: 24) OR **Film & Animation** (Category ID: 1).

### Tags:
```text
manga, manhwa, manhua, anime, manga shorts, manhwa recommendations, anime edit, webtoon, shorts, mangaedit
```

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
