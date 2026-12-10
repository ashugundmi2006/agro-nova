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
