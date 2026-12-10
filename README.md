<p align="center">
  <img src="docs/hero.svg" alt="Rail Fare: tapping train 33812 in the Android app sends GET /fare to the Python backend, where a headless Chromium opens etrain.info, uses its Fare Calculator and reads ₹20, which then appears in the app" width="100%">
</p>

<div align="center">

![Android](https://img.shields.io/badge/Android-8.0%2B-3DDC84?style=for-the-badge&logo=android&logoColor=white)
![Kotlin](https://img.shields.io/badge/Kotlin-2.4.21-7F52FF?style=for-the-badge&logo=kotlin&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165.0-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-1.65.2-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)

**An Android app for Indian train fares, powered by a headless browser**

<a href="#build-from-source"><img src="docs/get-started.svg" alt="Get Started" width="222"></a>

[🚀 Get Started](#build-from-source) • [🔌 API](#api) • [🐛 Report Bug](https://github.com/atanucsejgec/Headless-Browsing-Railfare/issues/new) • [💡 Request Feature](https://github.com/atanucsejgec/Headless-Browsing-Railfare/issues/new)

</div>

---

## ✨ Features

### 🚆 Android App

* **Station search** with suggestions as you type, by name or code, plus a swap button
* **Train list** with times, duration and running days
* **Fare per class**, distance, and the stops the train passes (via)
* Shows "Runs X → Y" when a train uses a nearby station
* Retry button on errors, and a notice when the server is waking up

### 🌐 Headless Scraping

<p align="center"><img src="docs/scrape.svg" alt="Four scraping steps: open the route, click the departure time, open the Fare Calculator and read the fare table" width="100%"></p>

etrain.info draws its train table and fare calculator with JavaScript, so a plain
HTTP request only gets an empty page. A real browser engine is needed. The backend
does exactly what a person would do (`backend/app/scraper.py`):

1. Open `https://etrain.info/trains/Bangaon-Jn-BNJ-to-Sealdah-SDAH` → wait for the
   rows `tr[data-train]`. Each row carries the train's details as JSON in that attribute.
2. Click the train's **departure time** cell → a detail panel opens.
3. Click **Fare Calculator** → a table with From/To dropdowns and prices appears.
4. etrain pre-selects the train's own first/last stop, so set the dropdowns to *our*
   stations, then read the class codes (`GN`, `SL`, `3A`…), the `₹` prices, the
   distance, and the stop list (for "via").

The station list is just a JavaScript file (`station_code.js`) — no browser needed —
so it is downloaded once with `httpx` and searched in memory (`backend/app/stations.py`).

One Chromium is started with the server and reused; every request gets its own tab,
which is closed afterwards. At most 2 tabs run at once, and images/fonts/analytics are
blocked, so it fits in Render's free 512 MB (measured ≈180 MB in Docker).
As a safeguard against slow memory growth, Chromium is restarted after 100 searches,
or when the container uses more than 400 MB (read from Linux cgroups). The restart
waits for searches in progress to finish and takes about a second. Both limits are at
the top of `scraper.py`. Measured with 10 simultaneous users: peak ≈310 MB, back to
≈175 MB right after.
Results are cached (trains 6 h, fares 24 h) so repeat taps are instant and etrain
isn't hammered.

Parsing is kept in pure functions (`backend/app/parsing.py`) and tested against real
pages saved in `backend/tests/fixtures/` (refresh them with `tools/capture_fixtures.py`).

### 🪶 Runs on a Free Server

<p align="center"><img src="docs/memory.svg" alt="At most 2 browser tabs at once; memory is about 180 MB normally and 310 MB with 10 users, and Chromium restarts above 400 MB, under the 512 MB limit" width="100%"></p>

* At most 2 browser tabs at once, with images, fonts and analytics blocked
* Chromium restarts by itself after 100 searches or above 400 MB
* Train lists are cached for 6 hours and fares for 24 hours

---

<a id="build-from-source"></a>

## 🛠️ Build from Source

```bash
git clone https://github.com/atanucsejgec/Headless-Browsing-Railfare.git
cd Headless-Browsing-Railfare
```

### 1. Run the backend on your PC

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium

.venv/bin/pytest              # fast tests, offline (fixtures)
.venv/bin/pytest -m live      # real browser against etrain.info

API_KEY=dev .venv/bin/uvicorn app.main:app --port 8000
curl -H "X-API-Key: dev" "localhost:8000/fare?from=BNJ&to=SDAH&train=33812"
```

Or with Docker (same image Render uses):

```bash
cd backend
docker build -t railway-fare-api .
docker run --rm -e API_KEY=dev -p 8000:8000 railway-fare-api
```

### 2. Deploy to Render (optional)

1. Push this repo to GitHub.
2. Render dashboard → **New → Blueprint** → pick the repo. It reads `render.yaml`
   (Docker, free plan, Singapore region, health check `/health`).
3. When asked, set **`API_KEY`** to a long random string (e.g. `openssl rand -hex 24`).
4. Wait for the deploy, then test:
   `curl -H "X-API-Key: <key>" https://<your-service>.onrender.com/trains?from=BNJ&to=SDAH`

Free-plan notes: the service sleeps after ~15 min without traffic; the first request
afterwards takes 30–60 s (the app tells the user this after 5 s).

**If `/trains` returns 502 on Render** (but works on your PC), etrain is probably
blocking Render's data-centre IP. Options: try another Render region, or run the
backend on your own PC and expose it with a tunnel (e.g. `cloudflared tunnel --url http://localhost:8000`)
and put that URL in the app.

### 3. Run the Android app

1. Open `android/` in Android Studio.
2. Add to `android/local.properties` (this file is not committed):
   ```
   FARE_API_URL=https://<your-service>.onrender.com/
   FARE_API_KEY=<same key as on Render>
   ```
   For a backend on your PC use `http://10.0.2.2:8000/` from the emulator, or
   `http://<your-PC-LAN-IP>:8000/` from a phone on the same Wi-Fi.
3. Run the app. Or from the terminal:
   ```bash
   cd android
   ./gradlew :app:testDebugUnitTest   # ViewModel + JSON contract tests
   ./gradlew :app:assembleDebug       # APK at app/build/outputs/apk/debug/app-debug.apk
   ```

> ⚠️ **Note:** the API key is built into the APK, and anyone with the APK can extract it.
That is fine for a learning project; a public app would need real user auth.

---

<a id="api"></a>

## 🔌 API

All endpoints except `/health` need the header `X-API-Key: <your key>`.

| Endpoint | Example result |
|---|---|
| `GET /health` | `{"ok": true}` |
| `GET /stations?q=sealdah` | `[{"code":"SDAH","name":"SEALDAH"}, …]` (max 10, ≥2 chars) |
| `GET /trains?from=BNJ&to=SDAH` | `{"from":{…},"to":{…},"trains":[{"number":"33812","name":"BNJ SDAH LOCAL","departs":"02:58","arrives":"05:05","duration":"02:07","runsOn":["Sun",…],"fromCode":"BNJ","toCode":"SDAH",…}]}` |
| `GET /fare?from=BNJ&to=SDAH&train=33812` | `{"train":{…},"distanceKm":79,"fares":[{"class":"GN","label":"General","amount":20}],"via":[{"code":"CDP","name":"CHANDPARA"},…],"currency":"INR"}` |

Errors look like `{"error":"train_not_on_route","message":"…"}` with status
400 (bad input), 401 (wrong key), 404 (unknown station / no trains / train not on route),
502 (etrain changed or blocked us), 504 (etrain too slow).

---

## 🏗️ Tech Stack

<div align="center">

[![My Skills](https://skillicons.dev/icons?i=kotlin,androidstudio,gradle,python,fastapi,docker&theme=dark)](https://skillicons.dev)

</div>

| Technology | Purpose |
|---|---|
| Kotlin + Jetpack Compose | Android app |
| Material 3 | App design |
| Retrofit + OkHttp | Calls to the backend |
| Python + FastAPI | Backend API |
| Playwright + Chromium | Headless browsing |
| httpx | Downloads the station list |
| pytest + JUnit | Tests |
| Docker + Render | Deployment |

---

## 🗺️ Architecture

```mermaid
flowchart TD
    A([📱 Android app]) -->|HTTP + X-API-Key| B[FastAPI backend]
    B --> C{Cached?}
    C -->|Yes| A
    C -->|No| D[Playwright]
    D --> E[Headless Chromium]
    E -->|Opens and clicks| F[(etrain.info)]
    F -->|Trains and fares| G[parsing.py]
    G -->|JSON| A

    style A fill:#3DDC84,color:#000
    style B fill:#009688,color:#fff
    style E fill:#7F52FF,color:#fff
    style F fill:#FF6B35,color:#fff
```

---

## 📁 Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py        # API routes, API key check, errors
│   │   ├── scraper.py     # Drives headless Chromium
│   │   ├── parsing.py     # Turns page data into JSON
│   │   ├── stations.py    # Station list and search
│   │   └── cache.py       # Keeps results in memory
│   ├── tests/             # Offline and live tests
│   └── Dockerfile
├── android/               # Kotlin + Jetpack Compose app
└── render.yaml            # Render deployment
```

Inside the app (`android/app/src/main/java/com/example/railfare/`):

| Part | What it does |
|---|---|
| `data/FareApi.kt` | Retrofit interface for the 3 endpoints |
| `data/AppContainer.kt` | Builds OkHttp (adds `X-API-Key`, 60 s timeout) + Retrofit; turns errors into readable text |
| `ui/common/UiState.kt` | `Loading / Error / Success` + a base ViewModel that loads and retries |
| `ui/search/` | Two station boxes with suggestions (waits 300 ms after typing), swap, Find trains |
| `ui/trains/` | Train list; tap → fare. Shows "Runs X → Y" when a train uses a nearby station |
| `ui/fare/` | Fares per class, distance, and the via stops |
| `ui/AppNav.kt` | Navigation: `search` → `trains/{from}/{to}` → `fare/{from}/{to}/{train}` |

---

## 🚀 How to Use

1. Type the **From** and **To** stations and pick them from the suggestions
2. Tap **Find trains**
3. Tap a train
4. See its fare per class, distance and stops

---

## ❓ FAQ

**Q: Why use a browser instead of plain HTTP requests?**
etrain.info draws its tables with JavaScript, so a plain request only gets an empty page.

**Q: Why is the first search slow?**
Render's free plan sleeps after about 15 minutes without traffic, and waking up takes 30–60 seconds.

**Q: Why can't I find my station?**
Search uses etrain's spellings. For example, type "bangaon" or "BNJ", not "bongaon".

---

## ⚠️ Limits

- Data comes from a third-party site whose layout can change at any time; if it does,
  the API returns 502 and the selectors in `scraper.py` need updating.
- Station search matches etrain's spellings (e.g. "BANGAON JN", so typing "bongaon" won't
  find it; type "bangaon" or the code "BNJ". Short prefixes like "bang" show only the first 10 matches).
- Fares are for 1 adult, General quota. Always confirm on IRCTC before travelling.

---

## 👨‍💻 Developer

<div align="center">

**Atanu Biswas**

[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/atanucsejgec)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/atanu-biswas-58aa0b28b/)
[![Instagram](https://img.shields.io/badge/Instagram-E4405F?style=for-the-badge&logo=instagram&logoColor=white)](https://www.instagram.com/atanubiswas7450/)

</div>

---

## 🤝 Contributors

<div align="center">

[![Contributors](https://contrib.rocks/image?repo=atanucsejgec/Headless-Browsing-Railfare)](https://github.com/atanucsejgec/Headless-Browsing-Railfare/graphs/contributors)

</div>

---

## 🙏 Acknowledgements

* [etrain.info](https://etrain.info) for the train and fare data
* Playwright
* FastAPI
* Jetpack Compose

---

<div align="center">

⭐ If you find this project useful, please star the repository! ⭐

[🚀 Get Started](#build-from-source)

</div>

<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:7F52FF,100:00D4FF&height=120&section=footer&animation=fadeIn" width="100%"/>
</p>
