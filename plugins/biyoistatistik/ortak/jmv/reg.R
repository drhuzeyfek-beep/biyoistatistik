# Coklu dogrusal regresyon (jmv linReg): kukla sutunlar Python'un tanimiyla burada kurulur (kaynak degisken == kod),
# boylece kodlama SPSS kipiyle ayni olur. Liste bazli silme: bagimli ve tum kaynak degiskenler dolu olgular.
# is: veri, meta, y, kolonlar[{ad, kaynak, kod}] (kod null: sayisal degisken oldugu gibi)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
d <- veri_oku(is_$veri, is_$meta)
kol <- is_$kolonlar
kay <- unique(c(is_$y, kol$kaynak))
tam <- stats::complete.cases(d[, kay, drop = FALSE])
dd <- data.frame(.y = d[[is_$y]][tam])
for (i in seq_len(nrow(kol))) {
  x <- d[[kol$kaynak[i]]][tam]
  dd[[kol$ad[i]]] <- if (is.na(kol$kod[i])) x else as.numeric(x == kol$kod[i])
}
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          n = nrow(dd))
s <- c(s, tryCatch({
  r <- jmv_cagir(jmv::linReg, data = dd, dep = ".y", covs = kol$ad, blocks = list(as.list(kol$ad)), r2Adj = TRUE,
                 modelTest = TRUE, ci = TRUE, stdEst = TRUE, collin = TRUE, durbin = TRUE, norm = TRUE)
  m <- r$models[[1]]
  cf <- m$coef$asDF
  ks <- lapply(seq_len(nrow(cf)), function(j) list(terim = as.character(cf$term[j]), B = cf$est[j], SE = cf$se[j],
                                                   alt = cf$lower[j], ust = cf$upper[j], t = cf$t[j], p = cf$p[j],
                                                   beta = suppressWarnings(as.numeric(cf$stdEst[j]))))
  cl <- m$assump$collin$asDF
  list(model = ilk_satir(r$modelFit$asDF), katsayilar = ks,
       vif = setNames(as.list(cl$vif), as.character(cl$term)),
       dw = ilk_satir(m$assump$durbin$asDF)$dw, sw = ilk_satir(m$assump$norm$asDF))
}, error = function(e) list(hata = conditionMessage(e))))
yaz(s)
