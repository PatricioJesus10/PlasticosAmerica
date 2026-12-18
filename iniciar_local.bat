@echo off
title Plasticos America - Local Dev
echo Iniciando Backend FastAPI (puerto 8000)...
start "Plasticos America - Backend" cmd /k "cd /d C:\PlasticosAmerica && C:\Users\Admin\AppData\Local\Programs\Python\Python314\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
echo Iniciando Frontend Next.js (puerto 3000)...
start "Plasticos America - Frontend" cmd /k "cd /d C:\PlasticosAmerica\frontend && npm run dev -- -p 3000"
echo Listo. Abre http://localhost:3000 en tu navegador.
