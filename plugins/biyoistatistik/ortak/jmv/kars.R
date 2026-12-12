# Iki grup karsilastirmasi (jmv): ttestIS (Student, Welch, Mann-Whitney, Levene), descriptives (grup bazinda,
# Shapiro-Wilk, ceyreklikler), contTables (ki-kare, Yates, Fisher, OR). Python her degeri bagimsiz hesaplar.
# is: veri, meta, grup, sayisal[], kategorik[] (Python'un analiz edilebilir buldugu degiskenler)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
d <- veri_oku(is_$veri, is_$meta)
d$.g <- factor(d[[is_$grup]])
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          sayisal = list(), kategorik = list())
for (v in is_$sayisal) {
  dd <- d[!is.na(d[[v]]) & !is.na(d$.g), c(v, ".g")]
  s$sayisal[[v]] <- tryCatch({
    r <- jmv_cagir(jmv::ttestIS, data = dd, vars = v, group = ".g", students = TRUE, welchs = TRUE, mann = TRUE,
                   meanDiff = TRUE, ci = TRUE, effectSize = TRUE, ciES = TRUE, eqv = TRUE)
    ds <- jmv_cagir(jmv::descriptives, data = dd, vars = v, splitBy = ".g", n = TRUE, mean = TRUE, sd = TRUE,
                    median = TRUE, min = TRUE, max = TRUE, pc = TRUE, pcValues = "25,50,75", sw = TRUE, missing = FALSE)
    list(t = ilk_satir(r$ttest$asDF), levene = ilk_satir(r$assum$eqv$asDF), tanim = ilk_satir(ds$descriptives$asDF))
  }, error = function(e) list(hata = conditionMessage(e)))
}
for (k in is_$kategorik) {
  dd <- d[!is.na(d[[k]]) & !is.na(d$.g), c(k, ".g")]
  dd[[k]] <- factor(dd[[k]])
  s$kategorik[[k]] <- tryCatch({
    o <- list(fisher_hata = NULL)
    ct <- tryCatch(jmv_cagir(jmv::contTables, data = dd, rows = k, cols = ".g", chiSq = TRUE, chiSqCorr = TRUE,
                             fisher = TRUE, odds = TRUE, ci = TRUE, exp = TRUE),
                   error = function(e) { o$fisher_hata <<- conditionMessage(e)
                     jmv_cagir(jmv::contTables, data = dd, rows = k, cols = ".g", chiSq = TRUE, exp = TRUE) })
    o$chi <- ilk_satir(ct$chiSq$asDF)
    if (!is.null(ct$odds)) o$odds <- ilk_satir(ct$odds$asDF)
    o
  }, error = function(e) list(hata = conditionMessage(e)))
}
yaz(s)
