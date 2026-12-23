# AGRO NOVA

Web application for farmers to view data from a crop inspection robot (simulated until hardware is ready).

## Project Structure

- `frontend/` — React, Vite, TypeScript, Tailwind CSS (mobile-first PWA)
- `backend/` — Python, FastAPI, pytest
- `ml/` — Machine learning training and prediction code (Phase 5)

## Phase 1: Setup & Running Locally

### Backend (FastAPI)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```powershell
cd backend
.\venv\Scripts\pytest
```

### Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. The app checks `GET /health` on the backend (`http://localhost:8000/health`) and displays the connection status.

## Phase 2: Farmer UI (Sample Data)

- **Screens:** `Home`, `Check Crop`, `Reports`, and `Help` with a 4-item fixed bottom menu and header language switcher.
- **Languages:** English, Kannada (`ಕನ್ನಡ`), and Hindi (`हिन्दी`) via `react-i18next` and translation files in `frontend/src/locales/`.
- **Accessibility & Farmer-first design:** Mobile-first (`360px+`), `>= 48px` touch targets, `>= 18px` body text, high-contrast sunlight-readable colours, colour + icon + text status badges (`Good`, `Watch`, `Act now`), conditional `Listen` speech button (shown only when a device voice is available for the active language), and `Demo` labels on sample data.

Run the frontend locally:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

## Phase 3: Backend, Database & Robot Simulator

- **Database (SQLite + SQLAlchemy):** Tables `fields`, `sensor_readings`, `images`, and `reports` in `backend/app/models.py`.
- **Environment:** Copy `backend/.env.example` to `backend/.env` and set `DEVICE_API_KEY`.
- **APIs:**
  - `POST /sensor-data` (requires `X-API-Key` header) and `GET /sensor-data`
  - `POST /images` (requires `X-API-Key` header; validates JPEG/PNG/WebP and size <= 5 MB)
  - `GET /reports` and `GET /reports/{id}`
- **Robot Simulator:**

```powershell
cd backend
.\venv\Scripts\python.exe simulator.py --once
```

Omit `--once` to stream simulated readings every 5 seconds to the backend, which automatically appear on the Home screen.

## Phase 4: Crop Check Flow

- **Mock Predictor Interface:** `backend/app/predictor.py` defines a clean `LeafPredictor` interface and `MockLeafPredictor` (`is_demo=True`) with low-confidence guidance (`"Not sure, please ask an expert"`) and no invented pesticide names or dosages.
- **Prediction API:** `POST /predict` validates image type (`image/jpeg`, `image/png`, `image/webp`) and size (`<= 5 MB`), stores the uploaded image (`GET /images/{id}`), and saves each check as a `Report` in SQLite.
- **Check Crop Screen:** Validates photo type and size, uploads to `POST /predict`, displays the photo, status (`Good` / `Watch` / `Act now`), simple-word confidence, next step, `Demo` badge, `Listen` button (where supported), and saves the check to Reports.

## Phase 5: Real AI Disease Model (Tomato Leaves Only)

> **Scope:** Only **tomato leaves** are supported. Predictions below the `0.65` confidence threshold return `"Not sure, please ask an expert"` and advise contacting the local agriculture officer or Krishi Vigyan Kendra.

- **Architecture:** MobileNetV2 (ImageNet transfer learning) trained in `ml/train.py`.
- **Dataset:** PlantVillage tomato leaf classes (10 classes), stratified split:
  - Train: `12,707` | Validation: `2,719` | Test: `2,734`
- **Best Validation Accuracy:** `92.90%` (`0.9290`)
- **Held-Out Test Accuracy:** `93.45%` (`0.9345`)

### Per-Class Test Results

| Class | Precision | Recall | F1-Score | Support |
| --- | ---: | ---: | ---: | ---: |
| `Tomato___Bacterial_spot` | 0.9470 | 0.9500 | 0.9485 | 320 |
| `Tomato___Early_blight` | 0.8692 | 0.7533 | 0.8071 | 150 |
| `Tomato___healthy` | 0.9588 | 0.9708 | 0.9648 | 240 |
| `Tomato___Late_blight` | 0.9333 | 0.9268 | 0.9301 | 287 |
| `Tomato___Leaf_Mold` | 0.9122 | 0.9375 | 0.9247 | 144 |
| `Tomato___Septoria_leaf_spot` | 0.9351 | 0.9176 | 0.9263 | 267 |
| `Tomato___Spider_mites Two-spotted_spider_mite` | 0.9051 | 0.9087 | 0.9069 | 252 |
| `Tomato___Target_Spot` | 0.8273 | 0.8585 | 0.8426 | 212 |
| `Tomato___Tomato_mosaic_virus` | 0.9821 | 0.9649 | 0.9735 | 57 |
| `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | 0.9718 | 0.9851 | 0.9784 | 805 |

### Confusion Matrix (Rows = True, Cols = Predicted, Same Class Order)

```text
[[304,   1,   1,   2,   0,   2,   0,   2,   0,   8],
 [  3, 113,   1,   9,   1,   7,   1,  12,   0,   3],
 [  0,   0, 233,   0,   0,   0,   3,   4,   0,   0],
 [  1,   9,   0, 266,   5,   2,   0,   3,   0,   1],
 [  1,   3,   0,   0, 135,   4,   1,   0,   0,   0],
 [  4,   3,   1,   5,   2, 245,   2,   2,   1,   2],
 [  0,   0,   2,   0,   1,   1, 229,  15,   0,   4],
 [  4,   0,   5,   1,   1,   1,  13, 182,   0,   5],
 [  0,   0,   0,   0,   2,   0,   0,   0,  55,   0],
 [  4,   1,   0,   2,   1,   0,   4,   0,   0, 793]]
```

## Phase 6: Reports, Alerts & Map

- **Report History & Detail:** Filter reports by status (`All`, `Act now`, `Watch`, `Good`), open any report to view its uploaded photo, status, summary, next step, `Listen` audio, and simulated (`Demo`) GPS location.
- **Multilingual PDF Download:** `GET /reports/{id}/pdf?lang=en|kn|hi` uses `fpdf2` + `uharfbuzz` with Noto Sans, Noto Sans Kannada, and Noto Sans Devanagari fonts in `backend/fonts/`.
- **In-App Alerts:** Displays a high-contrast `Act now` alert banner when urgent reports exist, with one-tap navigation to the report detail.
- **Interactive Map:** Leaflet + OpenStreetMap map on the Reports screen and Report Detail view showing simulated (`Demo`) photo locations with colour-coded markers.

## Phase 7: Robot Interface (Simulated)

- **Robot Screen (from Home):** Tap the **Robot Status / Robot Controls** card on Home to open the Robot screen (keeping the 4-item bottom menu).
- **Controls:** Large, always-visible **STOP ROBOT** button, field selector (`North Field`, `East Field`, `South Field`), **Start Inspection**, and live status (`Demo`).
- **Command Polling APIs:** `GET /fields`, `GET /robot/status`, `POST /robot/commands`, plus `X-API-Key`-protected `GET /robot/commands/next` and `POST /robot/commands/{id}/ack`.
- **Simulator Integration:** `backend/simulator.py` polls for pending commands, acknowledges them, switches fields, and updates robot status (`inspecting` / `stopped`).
- **API Docs:** See [docs/robot-api.md](docs/robot-api.md) for the full robot hardware integration protocol.

## Phase 8: Offline PWA, Farmer Login & Release

- **Installable PWA & Offline Reports:** Configured via `vite-plugin-pwa` with app icons in `frontend/public/icons/`. Last saved reports and sensor readings are cached locally so farmers can view them offline.
- **Simple Farmer Login:** `POST /auth/login` verifies `FARMER_PIN` (set in `backend/.env`, default demo PIN `1234`) and issues an HMAC-signed bearer token protecting all farmer data, PDFs, images, predictions, and robot commands.
- **Docs:**
  - Farmer User Guide: [docs/farmer-guide.md](docs/farmer-guide.md)
  - Deployment & Free Hosting Guide: [docs/deployment.md](docs/deployment.md)
