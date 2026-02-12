# AI Shooter 2D

Top-down AI battle simulator with a Flask + Socket.IO backend and a React + Vite frontend.

## Demo

![AI Shooter 2D demo](documentation/demo.gif)

If your Markdown viewer does not render embedded video, open: [documentation/demo.mp4](documentation/demo.mp4)

## What this project includes

- Real-time 2D combat simulation between two AI teams.
- Three game modes: Survival, King of the Hill, Capture the Flag.
- Multiple map presets: Default, Lanes, Crossroads, Diagonal.
- Configurable communication topologies: none, limited neighbors, limited hub/leader, unlimited.
- Live UI with state sync, controls, spawn editor, replay history, analytics and communication logs.
- Test suite for API, socket behavior, analytics and engine basics.

## Architecture

```text
React + Vite (frontend)
  ├─ REST calls -> /api/*
  └─ WebSocket  -> /socket.io
            |
Flask + Flask-SocketIO (backend)
  ├─ Game engine (ticks, physics, AI behavior)
  ├─ Game modes (Survival / KOTH / CTF)
  ├─ Maps + spawn management
  └─ Analytics + replay archive
```

## Tech stack

- Backend: Python 3.11+, Flask, Flask-SocketIO, Flask-CORS, NumPy, Pandas
- Frontend: React 18, Vite 5, Axios, Socket.IO Client, Chart.js
- Testing: pytest

## Repository layout

```text
backend/         Flask API, game engine, maps, analytics, tests
frontend/        React app, canvas rendering, control panels, charts
documentation/   demo video + project documents
```

## Local development

### 1) Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer
- npm 10 or newer

### 2) Start backend (port 8000)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
python3 app.py
```

Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

### 3) Start frontend (port 5000)

```bash
cd frontend
npm install
npm run dev
```

Frontend dev server proxies `/api` to `http://localhost:8000`.

### 4) Open app

- UI: http://localhost:5000
- Health endpoint: http://localhost:8000/api/health

## Production deployment guide

### 1) Build frontend assets

```bash
cd frontend
npm ci
npm run build
```

Build output: `frontend/dist/`

### 2) Run backend with production env

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt

HOST=0.0.0.0 \
PORT=8000 \
FLASK_DEBUG=0 \
CORS_ALLOWED_ORIGINS=https://your-domain.com \
python3 app.py
```

### 3) Reverse proxy (Nginx example)

```nginx
server {
    listen 80;
    server_name your-domain.com;
    root /var/www/ai-shooter/frontend/dist;
    index index.html;

    location / {
        try_files $uri /index.html;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /socket.io/ {
        proxy_pass http://127.0.0.1:8000/socket.io/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

## Environment variables

| Variable | Default | Description |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | Backend bind host |
| `PORT` | `8000` | Backend port |
| `FLASK_DEBUG` | `0` | Enables Flask debug mode when set to `1/true/yes/on` |
| `CORS_ALLOWED_ORIGINS` | `*` | Allowed CORS and Socket.IO origins (single origin or comma-separated list) |
| `VITE_SOCKET_URL` | auto-detected | Optional frontend override for Socket.IO URL |

## Testing

From repository root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt -r requirements-dev.txt
cd ..
python3 -m pytest -q
```

## API overview

- `POST /api/config` update runtime config
- `POST /api/start` start simulation
- `POST /api/stop` stop simulation and archive replay
- `POST /api/pause` pause simulation
- `POST /api/resume` resume simulation
- `POST /api/step` advance fixed number of ticks
- `POST /api/reset` reset round
- `POST /api/rematch` reset round but keep score
- `GET /api/state` current game state
- `GET /api/messages` communication logs
- `GET /api/analytics` aggregate analytics
- `GET /api/replay` replay payload (latest or by `id`)
- `GET /api/replay/history` archived replay metadata
- `GET /api/health` service health check

## Documentation

- `documentation/demo.mp4`
- `documentation/testingreports.md`
- `documentation/MeetingMinutes.md`
- `documentation/Gantt.png`
- `PROJECT_DESCRIPTION.pdf`
