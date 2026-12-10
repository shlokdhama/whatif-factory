# SETUP — step-by-step checklist

Everything runs on your Windows laptop. Do the steps in order. Commands go in **PowerShell**, from the repo folder, unless noted.

---

## 1. Install Python, Node and ffmpeg

```powershell
winget install -e --id Python.Python.3.11
winget install -e --id OpenJS.NodeJS.LTS
winget install -e --id Gyan.FFmpeg
```

Close and reopen PowerShell, then check:

```powershell
python --version    # 3.11+
node --version      # 20+
ffmpeg -version     # optional: the pipeline falls back to a bundled ffmpeg
claude --version    # Claude Code CLI, logged in to your Claude Pro account
```

If `claude` isn't logged in, run `claude` once and follow the login.

## 2. Python venv, packages, renderer, models

```powershell
cd "C:\path\to\whatif-factory"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd renderer; npm install; cd ..

.\.venv\Scripts\python.exe -m pipeline.models --download   # Kokoro TTS (~340 MB) + faster-whisper base.en
.\.venv\Scripts\python.exe -m pipeline.synth               # procedural CC0 music + sound effects
```

Optional: put free-licence music in `assets/music/` (see `assets/music/LICENSES.md`) and log each file there.

## 3. Telegram bot (approval buttons)

1. In Telegram, open **@BotFather** → `/newbot` → pick a name and a username ending in `bot`.
2. Copy the token into `.env` as `TELEGRAM_BOT_TOKEN=...` (create `.env` by copying `.env.example`).
3. Open your new bot in Telegram and send it any message (for example "hi").
4. Get your chat id:
   ```powershell
   .\.venv\Scripts\python.exe -m pipeline.telegram --chat-id
   ```
   Copy the printed `TELEGRAM_CHAT_ID=...` line into `.env`.
5. Test: `.\.venv\Scripts\python.exe -m pipeline.telegram --test`

## 4. Instagram (Graph API)

You need an Instagram **Professional** account (Business or Creator) linked to a **Facebook Page**.

1. **Switch to Professional:** Instagram app → Settings → Account type and tools → Switch to professional account.
2. **Create a Facebook Page** (if you don't have one) and **link it**: Instagram → Settings → Account Center, or Page settings → Linked accounts → Instagram.
3. **Create a Meta developer app:** https://developers.facebook.com/apps → Create app → use case "Other" → type **Business**. Add the product **Instagram** ("API setup with Facebook login").
4. In **Graph API Explorer** (https://developers.facebook.com/tools/explorer), select your app, then *Get User Access Token* with these permissions:
   `instagram_basic, instagram_content_publish, instagram_manage_insights, pages_show_list, pages_read_engagement, business_management`.
5. **Make it long-lived (60 days):** put `META_APP_ID`, `META_APP_SECRET` (App settings → Basic) and the short token as `IG_ACCESS_TOKEN` in `.env`, then run:
   ```powershell
   .\.venv\Scripts\python.exe -m pipeline.instagram --refresh-token
   ```
   This exchanges the token for a long-lived one and rewrites `.env`.
6. **IG user id:** in Graph API Explorer, run `me/accounts?fields=instagram_business_account{id,username}`. Put the `instagram_business_account.id` in `.env` as `IG_USER_ID`.
7. Check it: `.\.venv\Scripts\python.exe -m pipeline.instagram --check`
8. **Refresh before it expires:** run `python -m pipeline.instagram --refresh-token` once a month (set a reminder; tokens last about 60 days).

Notes:
- While the Meta app is in **Development mode**, it can publish to accounts with a role on the app (yours). That's enough for your own account. App Review is only needed for other people's accounts.
- Research uses **Business Discovery**, which only works for other **professional** accounts. Not every account/media type exposes `view_count`. When it's missing, the pipeline falls back to likes + comments and says so in `outliers.json`.
- Other creators' `media_url` is often missing, so hook transcription is then skipped (`hook_confidence: "low"`). Downloaded clips are deleted right after transcription.

## 5. YouTube (Data API v3)

1. https://console.cloud.google.com → create a project (for example `whatif-factory`).
2. **APIs & Services → Library → YouTube Data API v3 → Enable.**
3. **OAuth consent screen:** External, app name, your email. Add yourself under **Test users**.
4. **Credentials → Create credentials → OAuth client ID → Desktop app.** Download the JSON to `secrets/youtube_client_secret.json` (create the `secrets` folder; it is gitignored).
5. First-run consent (opens your browser; pick the channel you post to):
   ```powershell
   .\.venv\Scripts\python.exe -m pipeline.youtube --auth
   ```
   The token is cached in `secrets/youtube_token.json` and refreshes automatically.

> ⚠️ **Unverified API projects:** videos uploaded through an API project that hasn't passed Google's audit may be **locked to private**. The pipeline tells you on Telegram if that happens. To publish publicly through the API, request an audit: https://support.google.com/youtube/contact/yt_api_form. Until then you can switch each video to public by hand in YouTube Studio. Also, while the consent screen is in "Testing", refresh tokens expire after 7 days: publish the consent screen ("In production") to avoid weekly re-auth.

## 6. Fill `.env`, dry run, scheduler

1. Copy `.env.example` to `.env` and fill in what you have. Missing keys never block a run: those parts are skipped or mocked, and the logs tell you.
2. **Dry run** (fixtures for every agent and API, real render):
   ```powershell
   .\.venv\Scripts\python.exe -m pipeline.run --dry-run --date 2030-01-01
   .\.venv\Scripts\python.exe -m pipeline.post --dry-run --date 2030-01-01 --approve --ignore-time
   .\.venv\Scripts\python.exe -m pipeline.analytics --dry-run --date 2030-01-01 --now 2030-01-05T06:00
   ```
3. **Tests:** `.\.venv\Scripts\python.exe -m pytest -q`
4. **Install the scheduled tasks:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File scheduler\install_tasks.ps1
   ```
   Then allow wake timers: Control Panel → Power Options → Change plan settings → Change advanced power settings → Sleep → **Allow wake timers: Enable**. Keep Windows on **India Standard Time**.
   Remove the tasks with `scheduler\uninstall_tasks.ps1`.

Daily flow: 05:30 analytics, 06:00 build (≈ 10 to 25 min) → Telegram message with the video → you tap **Post** → posted after 19:00 IST.
