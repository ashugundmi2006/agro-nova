# AGRO NOVA — Deployment Guide & Free Hosting Options

## Free Hosting Options

| Part | Free Hosting Options | Notes |
| --- | --- | --- |
| **Frontend (`frontend/`)** | **Vercel**, **Cloudflare Pages**, or **Netlify** | Free static + PWA hosting with HTTPS (required for PWA install on phones). |
| **Backend (`backend/`)** | **Render** (Free Web Service), **Koyeb** (Free tier), or **Hugging Face Spaces** (Docker) | Note: free-tier containers sleep when idle and ephemeral disks reset on redeploy unless you attach a persistent disk or external database. |

---

## 1. Backend Deployment (`backend/`)

1. **Set Environment Variables** on your hosting provider (never commit `.env`):
   - `DEVICE_API_KEY`: Strong secret key for the robot / simulator
   - `FARMER_PIN`: Farmer login PIN (change from `1234` before production)
   - `AUTH_SECRET`: Long random secret string for signing login tokens
   - `CORS_ORIGINS`: Your deployed frontend URL, e.g. `https://agro-nova.vercel.app`
   - `DATABASE_URL`: `sqlite:///./agro_nova.db` (or a persistent Postgres URL)
   - `UPLOAD_DIR`: `./uploads`

2. **Install & Start Command:**
   - **Build:**
     ```bash
     pip install -r backend/requirements.txt
     pip install torch torchvision pillow --index-url https://download.pytorch.org/whl/cpu
     ```
   - **Start:**
     ```bash
     uvicorn app.main:app --host 0.0.0.0 --port $PORT
     ```
   - *(Make sure `ml/models/tomato_mobilenetv2.pth` is available if you want real MobileNetV2 predictions; otherwise the backend safely falls back to `MockLeafPredictor` marked `Demo`.)*

---

## 2. Frontend Deployment (`frontend/`)

1. **Set Environment Variable:**
   - `VITE_API_URL=https://your-backend-url.onrender.com`
2. **Build Settings:**
   - **Root Directory:** `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Deploy over **HTTPS** so browsers allow **Install App (PWA)** and offline service worker caching.
