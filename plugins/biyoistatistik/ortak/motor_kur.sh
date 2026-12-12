#!/usr/bin/env bash
# jamovi motoru kurulumu: jamovi'nin icindeki R (jmv paketiyle) ve Python'u eklentinin
# kullanabilecegi bir klasore kopyalar. SPSS'i olmayan kullanici icin; R bilmek gerekmez.
# jamovi'nin kendi klasorundeki programlar (Microsoft Store / MSIX kurulumu) disaridan
# calistirilamadigi icin kopya gerekir. Hicbir paket indirilmez ya da kurulmaz.
#
# Kullanim: motor_kur.sh            kopyalar (varsa eskisini degistirir)
#           motor_kur.sh --kontrol  yalnizca durumu yazar (kurulu motor ve jamovi surumu)
# Hedef:    BIYO_MOTOR ortam degiskeni, yoksa %USERPROFILE%\biyoistatistik-motor  (alt klasor: jamovi)
# Kaynak:   JAMOVI_DIR ortam degiskeni, yoksa Get-AppxPackage (MSIX) ya da C:\Program Files\jamovi*
# Cikis:    0 tamam / guncel, 2 jamovi ya da motor bulunamadi / deneme basarisiz,
#           5 (--kontrol) motor kurulu ama jamovi surumu farkli (yeniden kurulum onerilir)
set -u
KOK="${BIYO_MOTOR:-${USERPROFILE:-$HOME}/biyoistatistik-motor}"
KOK="$(cygpath -u "$KOK" 2>/dev/null || echo "$KOK")"
HEDEF="$KOK/jamovi"
KONTROL=0; [ "${1:-}" = "--kontrol" ] && KONTROL=1

kaynak_bul() {  # yazar: KAYNAK, SURUM
  KAYNAK=""; SURUM=""
  if [ -n "${JAMOVI_DIR:-}" ]; then
    KAYNAK="$(cygpath -u "$JAMOVI_DIR" 2>/dev/null || echo "$JAMOVI_DIR")"
    SURUM="$(basename "$KAYNAK" | grep -oE '[0-9]+(\.[0-9]+){2,3}' | head -1)"
    return
  fi
  local s
  s="$(powershell.exe -NoProfile -Command "Get-AppxPackage -Name '*jamovi*' | Sort-Object Version | Select-Object -Last 1 | ForEach-Object { \$_.Version.ToString() + '|' + \$_.InstallLocation }" 2>/dev/null | tr -d '\r')"
  if [ -n "$s" ]; then
    SURUM="${s%%|*}"; KAYNAK="$(cygpath -u "${s#*|}")"; return
  fi
  local d
  for d in "/c/Program Files/"jamovi* "/d/Program Files/"jamovi*; do
    [ -d "$d/Frameworks/R" ] && { KAYNAK="$d"; SURUM="$(basename "$d" | grep -oE '[0-9]+(\.[0-9]+){2,3}' | head -1)"; }
  done
}

kurulu_surum() {
  [ -f "$HEDEF/surum.json" ] && grep -oE '"jamovi": *"[^"]*"' "$HEDEF/surum.json" | sed 's/.*"\([^"]*\)"$/\1/'
}

kaynak_bul
if [ $KONTROL -eq 1 ]; then
  K="$(kurulu_surum)"
  if [ -z "$K" ]; then
    echo "MOTOR: kurulu degil ($HEDEF)"
    [ -n "$KAYNAK" ] && echo "JAMOVI: $SURUM bulundu; kurulum icin: motor_kur.sh" || echo "JAMOVI: bulunamadi (https://www.jamovi.org adresinden kurulabilir)"
    exit 2
  fi
  echo "MOTOR: jamovi $K ($HEDEF)"
  if [ -n "$SURUM" ] && [ "$SURUM" != "$K" ]; then
    echo "UYARI: bilgisayardaki jamovi $SURUM, motor $K kopyasindan. Ayni surum icin motor_kur.sh yeniden calistirilmali."
    exit 5
  fi
  [ -z "$KAYNAK" ] && echo "NOT: jamovi artik bulunamiyor; kopya yine calisir."
  exit 0
fi

if [ -z "$KAYNAK" ] || [ ! -d "$KAYNAK/Frameworks/R" ]; then
  echo "DURDURULDU: jamovi bulunamadi. https://www.jamovi.org adresinden kurun ya da JAMOVI_DIR ortam degiskenine kurulum klasorunu yazin." >&2
  exit 2
fi
for p in Frameworks/R Frameworks/python Resources/modules/base Resources/modules/jmv; do
  [ -d "$KAYNAK/$p" ] || { echo "DURDURULDU: jamovi klasorunde $p yok (beklenmeyen jamovi surumu: $SURUM)." >&2; exit 2; }
done

echo "jamovi $SURUM: $KAYNAK"
echo "hedef: $HEDEF (yaklasik 300 MB)"
mkdir -p "$KOK" || exit 2
YENI="$KOK/jamovi.yeni"
rm -rf "$YENI"; mkdir -p "$YENI/modules"
cp -r "$KAYNAK/Frameworks/R" "$YENI/R" && cp -r "$KAYNAK/Frameworks/python" "$YENI/python" \
  && cp -r "$KAYNAK/Resources/modules/base" "$YENI/modules/base" && cp -r "$KAYNAK/Resources/modules/jmv" "$YENI/modules/jmv" \
  || { echo "DURDURULDU: kopyalama basarisiz." >&2; rm -rf "$YENI"; exit 2; }
# Gomulu Python ._pth dosyasi betigin kendi klasorunu arama yolundan cikarir; eklenti modulleri bulunamaz.
rm -f "$YENI"/python/python*._pth

# Deneme: R yalnizca kopyadaki kutuphanelerle (kullanicinin kendi R kurulumu karismaz)
W="$(cygpath -w "$YENI")"
LIBS="$W\\modules\\jmv\\R;$W\\modules\\base\\R"
R_OUT="$(env -u R_LIBS_USER -u R_LIBS_SITE -u R_PROFILE -u R_PROFILE_USER -u R_ENVIRON -u R_ENVIRON_USER -u R_HOME \
  R_LIBS="$LIBS" R_LIBS_USER="$LIBS" R_LIBS_SITE="$LIBS" "$YENI/R/bin/x64/Rscript.exe" --vanilla -e \
  "suppressPackageStartupMessages({library(jmv);library(foreign);library(jsonlite);library(openxlsx)}); r<-jmv::ttestIS(data=data.frame(y=c(1,2,3,4,6,8),g=factor(c(1,1,1,2,2,2))),vars='y',group='g'); cat(as.character(packageVersion('jmv')), R.version\$major, R.version\$minor, sprintf('%.6f', r\$ttest\$asDF[1,'p[stud]']))" 2>&1)"
set -- $R_OUT
if [ "${4:-}" != "0.036278" ]; then
  echo "DURDURULDU: R denemesi basarisiz:" >&2; echo "$R_OUT" >&2; rm -rf "$YENI"; exit 2
fi
JMV="$1"; RV="$2.$3"
PYV="$("$YENI/python/python.exe" -c "import sys, json, csv, decimal, zipfile; print('%d.%d.%d' % sys.version_info[:3])" 2>&1)" \
  || { echo "DURDURULDU: Python denemesi basarisiz: $PYV" >&2; rm -rf "$YENI"; exit 2; }
printf '{\n "jamovi": "%s",\n "jmv": "%s",\n "R": "%s",\n "python": "%s",\n "kaynak": "%s",\n "kurulum": "%s"\n}\n' \
  "$SURUM" "$JMV" "$RV" "$PYV" "$(cygpath -w "$KAYNAK" | sed 's/\\/\\\\/g')" "$(date +%Y-%m-%d)" > "$YENI/surum.json"
rm -rf "$HEDEF" && mv "$YENI" "$HEDEF" || { echo "DURDURULDU: eski motor degistirilemedi ($HEDEF acik olabilir)." >&2; exit 2; }
echo "TAMAM: jamovi $SURUM motoru kuruldu (jmv $JMV, R $RV, Python $PYV)"
echo "klasor: $(cygpath -w "$HEDEF")"
