# ROC (ROCR paketi; jamovi kurulumunda var): her belirtec icin AUC, egri noktalari (duyarlilik, ozgulluk) ve
# Youden noktasi (en buyuk J; esitlikte duyarliligi yuksek olan). Birden cok belirtecte ortak hastalarda AUC.
# DeLong standart hatasi / farki burada YOK (jamovi'de bulunmuyor; roc.py Python ile hesaplar ve notta yazar).
# is: veri, meta, durum, poz, neg, belirtecler [{ad, kucuk}], ortak (TRUE/FALSE), yalniz_ortak (TRUE: belirtec tek tek hesaplanmaz)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(ROCR))
d <- veri_oku(is_$veri, is_$meta)
dv <- d[[is_$durum]]
icinde <- !is.na(dv) & dv %in% c(is_$poz, is_$neg)
bel <- is_$belirtecler
if (is.data.frame(bel)) bel <- lapply(seq_len(nrow(bel)), function(i) as.list(bel[i, ]))

roc_hesap <- function(x, y, kucuk) {  # y: 1 pozitif, 0 negatif
  s <- if (isTRUE(kucuk)) -x else x
  pr <- prediction(s, y, label.ordering = c(0, 1))
  auc <- performance(pr, "auc")@y.values[[1]]
  pf <- performance(pr, "tpr", "fpr")
  ct <- pf@alpha.values[[1]]; tpr <- pf@y.values[[1]]; fpr <- pf@x.values[[1]]
  J <- tpr - fpr
  o <- order(-round(J, 12), -round(tpr, 12))[1]
  c0 <- ct[o]
  tp <- sum(s[y == 1] >= c0); fp <- sum(s[y == 0] >= c0)
  list(n_pozitif = sum(y == 1), n_negatif = sum(y == 0), auc = auc, duy = tpr, ozg = 1 - fpr,
       youden = list(kesim_gozlem = if (is.finite(c0)) (if (isTRUE(kucuk)) -c0 else c0) else NULL,
                     duyarlilik = tpr[o], ozgulluk = 1 - fpr[o], tp = tp, fn = sum(y == 1) - tp, fp = fp, tn = sum(y == 0) - fp))
}

s <- list(motor = list(R = paste(R.version$major, R.version$minor, sep = "."),
                       ROCR = as.character(packageVersion("ROCR"))), belirtecler = list())
for (b in if (isTRUE(is_$yalniz_ortak)) list() else bel) {
  x <- d[[b$ad]]; k <- icinde & !is.na(x)
  s$belirtecler[[b$ad]] <- tryCatch(roc_hesap(x[k], as.integer(dv[k] == is_$poz), b$kucuk),
                                    error = function(e) list(hata = conditionMessage(e)))
}
if (isTRUE(is_$ortak)) {
  k <- icinde
  for (b in bel) k <- k & !is.na(d[[b$ad]])
  y <- as.integer(dv[k] == is_$poz)
  s$ortak_n <- list(pozitif = sum(y == 1), negatif = sum(y == 0))
  s$ortak <- list()
  for (b in bel) s$ortak[[b$ad]] <- tryCatch(roc_hesap(d[[b$ad]][k], y, b$kucuk)$auc, error = function(e) NULL)
}
yaz(s)
