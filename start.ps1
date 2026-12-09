Write-Host "Starting JOBWITH EZY1 Backend (port 8000) and Frontend (port 3000)..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd D:\JOBWITHEZY1\backend; uvicorn app.main:app --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd D:\JOBWITHEZY1\frontend; npm run start -- -p 3000"
Write-Host "Open http://localhost:3000 (Frontend) and http://127.0.0.1:8000/docs (API Docs)"
