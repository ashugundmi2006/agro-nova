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
