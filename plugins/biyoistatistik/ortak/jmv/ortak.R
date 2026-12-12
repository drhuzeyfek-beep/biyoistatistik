# jamovi motoru ortak R yardimcilari. Her betik: Rscript --vanilla <betik>.R <is.json>
# Kutuphaneler yalnizca kopyalanmis jamovi klasorunden gelir (R_LIBS motor.py tarafindan ayarlanir).
suppressPackageStartupMessages(library(jsonlite))
is_ <- fromJSON(commandArgs(trailingOnly = TRUE)[1], simplifyVector = TRUE)

yaz <- function(x) {
  writeLines(toJSON(x, auto_unbox = TRUE, digits = NA, na = "null", null = "null"), is_$sonuc, useBytes = TRUE)
}

# temiz.csv: turler temiz_meta.json'dan gelir, R tahmin etmez (sayi/kod -> numeric, digerleri metin)
veri_oku <- function(csv, meta) {
  m <- fromJSON(meta, simplifyVector = FALSE)
  bas <- names(read.csv(csv, fileEncoding = "UTF-8-BOM", nrows = 1, check.names = FALSE))
  tip <- setNames(vapply(m$degiskenler, function(d) d$tip, ""), vapply(m$degiskenler, function(d) d$ad, ""))
  sinif <- ifelse(bas == "satir" | (bas %in% names(tip) & tip[bas] %in% c("sayisal", "kategorik")), "numeric", "character")
  read.csv(csv, fileEncoding = "UTF-8-BOM", colClasses = setNames(sinif, bas), na.strings = "",
           check.names = FALSE, stringsAsFactors = FALSE)
}

# jmv argumanlari standart disi degerlendirir: degisken adi do.call ile metin olarak verilir
jmv_cagir <- function(f, ...) do.call(f, list(...))

ilk_satir <- function(df) lapply(as.list(df[1, , drop = FALSE]), function(x) if (is.factor(x)) as.character(x) else x)
