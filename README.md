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
5. Optional demo data (3 workers + 1 customer, all labelled DEMO, PIN `1234`): `flask --app run seed-demo`.

Tests: `pip install pytest` then `python -m pytest -q tests` (26 tests: auth, lockout, RBAC, uploads, booking/payment/review, SOS, admin, voice parsing, every page in bn+en).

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
* **Bangla speech recognition**: no engine is bundled. `VOICE_ENGINE=none` (default) means the mic buttons say "voice not available, please type" – never a fake transcript. To enable local recognition: `pip install faster-whisper`, set `VOICE_ENGINE=whisper` (needs ~1–2 GB RAM for `small`; first run downloads the model). Whisper-small Bengali accuracy is only moderate, which is why everything is read back and confirmed. You can plug a better Bangla model by subclassing `SpeechEngine` in `app/voice/stt.py`. Not tested here with real recordings.
* **Text-to-speech**: first the phone/browser's own on-device voice (needs a Bangla voice installed, common on Android), then Python `espeak-ng` if installed (robotic). Otherwise the prompt is shown as text.
* **OCR/barcode** (`pytesseract`, `pyzbar`, optional) give admins a *hint only*; they do not prove an NID is genuine. **Face verification is manual** (admin compares selfie and NID) – there is no automatic face matching.
* **Live bKash/Nagad** are not implemented; you must get merchant sandbox credentials and write the two provider classes.
* PINs are 4 digits by design, so lockout is essential; add OTP/2FA for admins before real launch.
* Layout was checked in headless Chromium at 375, 390 and 1280 px only; test on real phones. Screens are rebuilt as responsive templates using the design tokens (mobile + web variants merged), not literal copies of the Stitch HTML (originals are kept in `design_reference/`).
* Icons/fonts load from Google Fonts (needs internet). The Tailwind CSS is pre-built (`app/static/css/app.css`); after editing templates run `npm install && npm run build:css`.

## Admin
`flask --app run create-admin` (preferred) or set `ADMIN_PHONE` + `ADMIN_PIN` in the environment for first start. Admin pages: workers & NID review, customers, bookings, transactions, SOS, complaints, reviews, services/durations, audit log.

## Deploy (free options)
**Netlify and Vercel are not suitable for this version** (Flask server + database + private file uploads). Use:
1. **PythonAnywhere (free)** – best fit: Flask + SQLite work and files persist.  
   Upload/clone the repo → *Web* tab → new Flask app (manual config, Python 3.10+) → set virtualenv, `pip install -r requirements.txt`, WSGI file: `from run import app as application`; env vars in the WSGI file (`SECRET_KEY`, `APP_ENV=production`, `DEMO_MODE=1`). Reload. URL: `yourname.pythonanywhere.com`.
2. **Render (free web service)** + free Postgres (Supabase/Neon): connect the GitHub repo (`render.yaml` included), add `DATABASE_URL`. ⚠ Free Render has an **ephemeral disk – uploaded NID images are lost on restart/redeploy**, and the site sleeps when idle. Fine for demos, not for real NID data (needs a paid disk or object storage).

## Project layout
`app/` models, routes, services (bookings, payments, seed, nid), voice (parsing, stt, tts), templates, static · `data/bangladesh_locations.json` · `tests/` · `config.py` · `run.py` · `design_reference/` (original Stitch screens, renamed) · `design_system.md`.
