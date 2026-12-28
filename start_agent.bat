@echo off
cd /d C:\Users\USER\Desktop\Work\mis-whatsapp-agent

echo [1/3] Starting WAHA Core container...
docker compose up -d
timeout /t 5 /nobreak >nul

echo [2/3] Checking WAHA session status...
curl -s http://localhost:3000/api/sessions -H "X-Api-Key: change-me-local-waha-key"
echo.

echo [3/3] Starting FastAPI agent on port 8080...
uv run uvicorn app.main:app --host 0.0.0.0 --port 8080
