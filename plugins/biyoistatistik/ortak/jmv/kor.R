# Korelasyon (jmv): her degisken icin Shapiro-Wilk (descriptives, kendi dolu olgulari), her cift icin corrMatrix
# (Pearson r ve p, Spearman rho ve p, n; ciftte iki degiskenin de dolu oldugu olgular). Python her degeri bagimsiz hesaplar.
# is: veri, meta, degiskenler[]
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
d <- veri_oku(is_$veri, is_$meta)
deg <- unlist(is_$degiskenler)
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          sw = list(), ciftler = list())
for (v in deg) {
  s$sw[[v]] <- tryCatch({
    ds <- ilk_satir(jmv_cagir(jmv::descriptives, data = d[, v, drop = FALSE], vars = v, n = TRUE, missing = FALSE, mean = FALSE,
                              median = FALSE, sd = FALSE, min = FALSE, max = FALSE, sw = TRUE)$descriptives$asDF)
    list(n = ds[[paste0(v, "[n]")]], W = ds[[paste0(v, "[sww]")]], p = ds[[paste0(v, "[sw]")]])
  }, error = function(e) list(hata = conditionMessage(e)))
}
for (i in seq_along(deg)) for (j in seq_along(deg)) if (i < j) {
  a <- deg[i]; b <- deg[j]
  dd <- d[!is.na(d[[a]]) & !is.na(d[[b]]), c(a, b)]
  s$ciftler[[paste0(a, "~", b)]] <- tryCatch({
    m <- jmv_cagir(jmv::corrMatrix, data = dd, vars = c(a, b), pearson = TRUE, spearman = TRUE, n = TRUE)$matrix$asDF
    k <- function(an) suppressWarnings(as.numeric(m[2, paste0(a, "[", an, "]")]))
    list(r = k("r"), rp = k("rp"), rho = k("rho"), rhop = k("rhop"), n = k("n"))
  }, error = function(e) list(hata = conditionMessage(e)))
}
yaz(s)
