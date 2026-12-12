# Ikili lojistik regresyon (jmv logRegBin): kukla sutunlar Python'un tanimiyla kurulur (kaynak == kod); sonuc 1 = olay kodu,
# 0 = diger duzey (referans). Liste bazli silme. OR GA'si Wald (SPSS ile ayni). Hosmer-Lemeshow jamovi'de yok.
# is: veri, meta, y, olay, kolonlar[{ad, kaynak, kod}]
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
d <- veri_oku(is_$veri, is_$meta)
kol <- is_$kolonlar
kay <- unique(c(is_$y, kol$kaynak))
tam <- stats::complete.cases(d[, kay, drop = FALSE])
dd <- data.frame(.y = factor(as.numeric(d[[is_$y]][tam] == is_$olay), levels = c(0, 1)))
for (i in seq_len(nrow(kol))) {
  x <- d[[kol$kaynak[i]]][tam]
  dd[[kol$ad[i]]] <- if (is.na(kol$kod[i])) x else as.numeric(x == kol$kod[i])
}
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          n = nrow(dd), olay_n = sum(dd$.y == "1"))
s <- c(s, tryCatch({
  l <- jmv_cagir(jmv::logRegBin, data = dd, dep = ".y", covs = kol$ad, blocks = list(as.list(kol$ad)),
                 refLevels = list(list(var = ".y", ref = "0")), modelTest = TRUE, dev = TRUE, pseudoR2 = c("r2cs", "r2n"),
                 OR = TRUE, ciOR = TRUE, class = TRUE, acc = TRUE, cutOff = 0.5)
  m <- l$models[[1]]
  cf <- m$coef$asDF
  ks <- lapply(seq_len(nrow(cf)), function(j) list(terim = as.character(cf$term[j]), B = cf$est[j], SE = cf$se[j], z = cf$z[j],
                                                   p = cf$p[j], OR = cf$odds[j], alt = cf$oddsLower[j], ust = cf$oddsUpper[j]))
  # VIF bagimsizlar arasi korelasyondan (Python ve SPSS kipi ile ayni tanim): bagimlidan bagimsizdir, linReg collin ile alinir
  dv <- dd; dv$.y <- as.numeric(dv$.y == "1")
  cl <- tryCatch(jmv_cagir(jmv::linReg, data = dv, dep = ".y", covs = kol$ad, blocks = list(as.list(kol$ad)),
                           collin = TRUE)$models[[1]]$assump$collin$asDF, error = function(e) NULL)
  list(model = ilk_satir(l$modelFit$asDF), katsayilar = ks, dogru = ilk_satir(m$pred$measures$asDF)$accuracy,
       vif = if (is.null(cl)) NULL else setNames(as.list(cl$vif), as.character(cl$term)))
}, error = function(e) list(hata = conditionMessage(e))))
yaz(s)
