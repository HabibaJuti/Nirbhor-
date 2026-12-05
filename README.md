# নির্ভর (Nirbhor) — trusted household-worker platform for Bangladesh

Flask + SQLAlchemy + Tailwind (the design tokens from your Stitch design). Bengali by default, English one tap away.
Workers, customers and admins; booking by hour / day / month; Bangladesh location filters; NID workflow; sandbox bKash/Nagad;
SOS; reviews; local Python voice services (no paid AI API).

## Quick start (Windows)
1. Install Python 3.10+ from python.org (tick **Add Python to PATH**).
2. Double-click `run_windows.bat` (or run `run_windows.ps1`). It makes a venv, installs packages, copies `.env.example` to `.env`, starts the site.
3. Open <http://localhost:5000>.
4. Create the admin (once): in a terminal inside this folder  
   `venv\Scripts\activate` then `flask --app run create-admin` (asks for phone + hidden PIN).
5. Full demo data (8 workers, 4 customers, 17 bookings, payments, reviews, SOS; all labelled DEMO, PIN `1234`): `python demo_full.py`.

Tests: `pip install pytest` then `python -m pytest -q tests` (26 tests, also passing on PostgreSQL via `TEST_DATABASE_URL`: auth, lockout, RBAC, uploads, booking/payment/review, SOS, admin, voice parsing, every page in bn+en).

## What is implemented (and tested)
| Area | Status |
|---|---|
| Phone + 4-digit PIN login, logout, hashed PIN, sessions, lockout after 5 fails, per-IP throttle, PIN reset | ✅ (reset code is shown on screen **only in demo mode**; production needs an SMS gateway – see `routes/auth.py`) |
| CSRF on all forms and API calls, server-side role checks, audit log of admin actions | ✅ |
| Onboarding: name → worker/customer → role onboarding | ✅ |
| Worker registration: 6 resumable steps (location, NID, photo/selfie, services & rates, availability, review) | ✅ |
| All 8 divisions / 64 districts / 495 upazilas, dependent dropdowns, filter by division/district/upazila/area | ✅ (data: MIT-licensed nuhil/bangladesh-geocode) |
| NID images: validated, EXIF stripped, stored outside `static/`, only owner/admin can open, NID number encrypted at rest | ✅ |
| Admin manual verification (approve/reject + reason) | ✅ |
| 4 service categories × hourly/daily/monthly, per-worker rates, price preview, conflict prevention, status machine | ✅ |
| Worker dashboard (real DB numbers), earnings & transactions, customer payments & history | ✅ |
| Reviews: 5 stars + text (+ voice dictation), only the booking's customer, only after completion, once | ✅ |
| SOS: confirmation, optional GPS, saved report, in-app admin notification, admin panel, direct call numbers 999 / 109 | ✅ (does **not** contact police; demo mode flags reports as TEST) |
| bKash / Nagad | ✅ **sandbox only** (clearly labelled fake checkout). Live providers are interfaces in `services/payments.py` that refuse to run without credentials |
| Voice: mic → MediaRecorder → Python → structured result → field/action; status indicator; read-back confirmation; PIN privacy warning + keypad; sensitive commands need confirm | ✅ pipeline & parsing tested. **Speech recognition needs a local engine you enable** (below) |
| PWA manifest + service worker (static files only); site works without installing | ✅ |

## Honest limitations
* **Voice (default `VOICE_ENGINE=browser`)**: speech recognition runs in the visitor's **Chrome or Edge** (Android and desktop) using the browser's built-in recognizer, which **sends the audio to Google**. The app asks for consent first, warns before a spoken PIN, and always shows what it understood before filling a field. It needs internet and **HTTPS** (Render provides it; `localhost` also works). Firefox and some iPhone browsers have no such recognizer, so there the mic says "use Chrome or type". Accuracy for Bangla is decided by Google and varies, especially with noise and accents. The browser flow was tested here only with a *simulated* recognizer (consent, read-back, field filling, accept/reject confirmation, navigation); try it on a real phone.  
  Offline alternative: `VOICE_ENGINE=whisper` (`pip install faster-whisper`, runs on your own server, needs RAM, not for free hosts). `none` = typing only.
* **Spoken prompts**: first the device's own Bangla voice, then Python `espeak-ng` if installed, then Google Translate's unofficial speech URL (may stop working at any time, only after consent). The text of every prompt is always shown on screen.
* **OCR/barcode** (`pytesseract`, `pyzbar`, optional) give admins a *hint only*; they do not prove an NID is genuine. **Face verification is manual** (admin compares selfie and NID) – there is no automatic face matching.
* **Live bKash/Nagad** are not implemented; you must get merchant sandbox credentials and write the two provider classes.
* PINs are 4 digits by design, so lockout is essential; add OTP/2FA for admins before real launch.
* Layout was checked in headless Chromium at 375, 390 and 1280 px only; test on real phones. Screens are rebuilt as responsive templates using the design tokens (mobile + web variants merged), not literal copies of the Stitch HTML (originals are kept in `design_reference/`).
* Icons/fonts load from Google Fonts (needs internet). The Tailwind CSS is pre-built (`app/static/css/app.css`); after editing templates run `npm install && npm run build:css`.

## Admin
`flask --app run create-admin` (preferred) or set `ADMIN_PHONE` + `ADMIN_PIN` in the environment for first start. Admin pages: workers & NID review, customers, bookings, transactions, SOS, complaints, reviews, services/durations, audit log.

## Deploy on Render (free) with a free Postgres
1. Push this folder to a new GitHub repository (`git init`, `git add .`, `git commit`, `git remote add origin ...`, `git push -u origin main`). `.env` and `instance/` are git-ignored.
2. Make a free Postgres at **neon.tech** (or Supabase: use the *Session pooler* string, Render has no IPv6). Copy the connection string.
3. On render.com: **New → Blueprint**, pick the repo (it reads `render.yaml`). Fill the three secrets it asks for: `DATABASE_URL` (the string from step 2), `ADMIN_PHONE`, `ADMIN_PIN`.
4. Deploy. Open the `https://nirbhor-xxxx.onrender.com` link. Log in as admin once, then **delete `ADMIN_PIN`** in Render → Environment.
5. `AUTO_DEMO=1` + `DEMO_MODE=1` fill the site with labelled demo data on first start. For real use set both to `0`.

Notes: one gunicorn worker on purpose. Free web services sleep after ~15 min idle (first visit takes ~1 min). The free disk is **ephemeral: uploaded NID images are lost on restart** (demo images are redrawn automatically). Do not collect real NID data on the free plan; use a paid disk or object storage first.  
Other hosts: PythonAnywhere (free) works with SQLite and keeps files. Netlify/Vercel cannot run this Flask server.

## Project layout
`app/` models, routes, services (bookings, payments, seed, nid), voice (parsing, stt, tts), templates, static · `data/bangladesh_locations.json` · `tests/` · `config.py` · `run.py` · `design_reference/` (original Stitch screens, renamed) · `design_system.md`.
