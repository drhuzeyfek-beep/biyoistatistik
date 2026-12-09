#!/usr/bin/env bash
# SPSS Statistics'in kendi Python'unu bulur ve verilen betigi onunla calistirir.
# Farkli bir kurulum yolu icin: SPSS_PYTHON ortam degiskenine python.exe yolunu yazin.
set -u
PY="${SPSS_PYTHON:-}"
if [ -z "$PY" ]; then
  for d in /c /d /e /f; do
    for v in 31 30 29 28 27 26 25; do
      c="$d/Program Files/IBM/SPSS/Statistics/$v/Python3/python.exe"
      if [ -f "$c" ]; then PY="$c"; break 2; fi
    done
  done
fi
if [ -z "$PY" ] || [ ! -f "$PY" ]; then
  echo "SPSS Python bulunamadi. SPSS_PYTHON ortam degiskenine SPSS'in Python3/python.exe yolunu yazin." >&2
  exit 3
fi
export PYTHONIOENCODING=utf-8
exec "$PY" "$@"
