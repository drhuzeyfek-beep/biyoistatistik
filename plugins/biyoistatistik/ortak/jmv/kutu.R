# Kutu grafigi ozetleri (jmv descriptives): her degisken icin (istenirse her grupta) n, medyan, C1, C3 (R type 7), min, maks.
# is: veri, meta, degiskenler[], grup (yoksa null), kodlar[] (grup duzeyleri)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
d <- veri_oku(is_$veri, is_$meta)
ozet <- function(dd, v) tryCatch(ilk_satir(jmv_cagir(jmv::descriptives, data = dd[, v, drop = FALSE], vars = v, n = TRUE, missing = FALSE,
                                                   mean = FALSE, sd = FALSE, median = TRUE, min = TRUE, max = TRUE,
                                                   pc = TRUE, pcValues = "25,75")$descriptives$asDF),
                                 error = function(e) list(hata = conditionMessage(e)))
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          degiskenler = list())
for (v in unlist(is_$degiskenler)) {
  if (is.null(is_$grup)) s$degiskenler[[v]] <- list(tum = ozet(d[!is.na(d[[v]]), , drop = FALSE], v))
  else {
    o <- list()
    for (k in unlist(is_$kodlar)) {
      dd <- d[!is.na(d[[is_$grup]]) & d[[is_$grup]] == k & !is.na(d[[v]]), , drop = FALSE]
      o[[sprintf("%g", k)]] <- if (nrow(dd) > 0) ozet(dd, v) else NULL
    }
    s$degiskenler[[v]] <- o
  }
}
yaz(s)
