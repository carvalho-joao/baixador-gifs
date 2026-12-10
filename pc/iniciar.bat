@echo off
chcp 65001 >nul
title Baixador de GIFs
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python nao encontrado.
  echo Instale em https://www.python.org/downloads/ e marque a opcao "Add python.exe to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Preparando pela primeira vez, pode levar 1 ou 2 minutos...
  %PY% -m venv .venv
  if errorlevel 1 ( pause & exit /b 1 )
)

echo Atualizando yt-dlp, Deno e ffmpeg...
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -U -r requirements.txt
if errorlevel 1 (
  echo Nao consegui instalar. Confira a internet e tente de novo.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" servidor.py
pause
