#!/usr/bin/env bash
# SPSS Statistics'in kendi Python'unu (yoksa jamovi motorunun Python'unu) bulur ve verilen betigi onunla calistirir.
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
# --spss-var: yalniz SPSS'in kurulu olup olmadigini soyler (betik calistirmaz). Cikis 0: var (yolu yazar), 1: yok.
if [ "${1:-}" = "--spss-var" ]; then
  if [ -n "$PY" ] && [ -f "$PY" ]; then echo "SPSS: $PY"; exit 0; fi
  echo "SPSS bulunamadi"; exit 1
fi
# SPSS yoksa jamovi motorunun Python'u (motor_kur.sh ile kurulur). Hangi motorla analiz yapilacagini
# veri dosyasi belirler: temiz.sav -> SPSS, temiz.csv -> jamovi (karar_uygula.py --motor).
if [ -z "$PY" ]; then
  KOK="${BIYO_MOTOR:-${USERPROFILE:-$HOME}/biyoistatistik-motor}"
  KOK="$(cygpath -u "$KOK" 2>/dev/null || echo "$KOK")"
  [ -f "$KOK/jamovi/python/python.exe" ] && PY="$KOK/jamovi/python/python.exe"
fi
if [ -z "$PY" ] || [ ! -f "$PY" ]; then
  echo "SPSS Python ya da jamovi motoru bulunamadi. SPSS varsa SPSS_PYTHON ortam degiskenine SPSS'in Python3/python.exe yolunu yazin;" >&2
  echo "SPSS yoksa jamovi kurulduktan sonra motor_kur.sh calistirilmali." >&2
  exit 3
fi
export PYTHONIOENCODING=utf-8
exec "$PY" "$@"
