# Tanimlayici istatistikler (jmv descriptives): Toplam ve her grup icin ayri; kategoriklerde frekanslar.
# is: veri, meta, sayisal[], kategorik[], grup (yoksa null), kodlar[] (grup duzeyleri)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
d <- veri_oku(is_$veri, is_$meta)
kolon <- function(dd) tryCatch({
  o <- list()
  if (length(is_$sayisal) > 0)
    o$tanim <- ilk_satir(jmv_cagir(jmv::descriptives, data = dd[, unlist(is_$sayisal), drop = FALSE], vars = unlist(is_$sayisal),
                                   n = TRUE, missing = FALSE, mean = TRUE, sd = TRUE, median = TRUE, min = TRUE, max = TRUE,
                                   pc = TRUE, pcValues = "25,50,75", skew = TRUE, kurt = TRUE, sw = TRUE)$descriptives$asDF)
  o$frekans <- list()
  for (k in unlist(is_$kategorik)) o$frekans[[k]] <- as.list(table(dd[[k]]))
  o
}, error = function(e) list(hata = conditionMessage(e)))
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          kolonlar = list(toplam = kolon(d)))
if (!is.null(is_$grup)) for (k in unlist(is_$kodlar))
  s$kolonlar[[sprintf("%g", k)]] <- kolon(d[!is.na(d[[is_$grup]]) & d[[is_$grup]] == k, , drop = FALSE])
yaz(s)
