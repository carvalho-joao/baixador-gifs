#!/usr/bin/env bash
# Baixador de GIFs — versão para computador (Linux / Mac)
cd "$(dirname "$0")" || exit 1
PY="$(command -v python3 || command -v python)"
if [ -z "$PY" ]; then
  echo "Python 3 não encontrado. Instale o Python 3.10 ou mais novo (https://www.python.org/downloads/)."
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "Preparando pela primeira vez, pode levar 1 ou 2 minutos..."
  "$PY" -m venv .venv || { echo "No Ubuntu/Debian, instale antes: sudo apt install python3-venv"; exit 1; }
fi
echo "Atualizando yt-dlp, Deno e ffmpeg..."
.venv/bin/python -m pip install -q --disable-pip-version-check -U -r requirements.txt || { echo "Não consegui instalar. Confira a internet."; exit 1; }
exec .venv/bin/python servidor.py
