# Cok grup (k>=3) karsilastirmasi (jmv): anovaOneW (Fisher, Welch, Levene ortalama, Tukey, Games-Howell), ANOVA (eta2, omega2),
# anovaNP (Kruskal-Wallis, epsilon2, Dunn-Bonferroni), descriptives (grup bazinda, Shapiro-Wilk, ceyreklikler),
# car::leveneTest (medyan merkezli), contTables (ki-kare, olabilirlik orani, Cramer V, Fisher-Freeman-Halton).
# is: veri, meta, grup, sayisal[], kategorik[]. Python her degeri bagimsiz hesaplar.
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages({library(jmv); library(car)})
d <- veri_oku(is_$veri, is_$meta)
s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          sayisal = list(), kategorik = list())
# post-hoc matrisi (asDF: satir = I, sutun '<J>[md]' / '<J>[p]') -> i<j ciftleri; duzey adlari '%g' kodlar
ikili <- function(df, duz) {
  o <- list()
  for (i in seq_along(duz)) for (j in seq_along(duz)) if (i < j) {
    md <- df[i, paste0(duz[j], "[md]")]; p <- df[i, paste0(duz[j], "[p]")]
    o[[paste(duz[i], duz[j])]] <- list(md = suppressWarnings(as.numeric(md)), p = suppressWarnings(as.numeric(p)))
  }
  o
}
for (v in unlist(is_$sayisal)) {
  dd <- d[!is.na(d[[v]]) & !is.na(d[[is_$grup]]), c(v, is_$grup)]
  dd$.g <- factor(sprintf("%g", dd[[is_$grup]]), levels = sprintf("%g", sort(unique(dd[[is_$grup]]))))
  duz <- levels(dd$.g)
  # her parca ayri denenir: biri calismazsa (or. n=1 grupta Welch/Games-Howell) digerleri yine doner; eksik deger Python'da yakalanir
  o <- list(duzeyler = duz, hatalar = list())
  dene <- function(ad, ifade) tryCatch(ifade, error = function(e) { o$hatalar[[ad]] <<- conditionMessage(e); NULL })
  tk <- dene("anova_tukey", jmv_cagir(jmv::anovaOneW, data = dd, deps = v, group = ".g", fishers = TRUE, eqv = TRUE,
                                      phMethod = "tukey", phMeanDif = TRUE, phSig = TRUE))
  if (!is.null(tk)) { o$anova <- ilk_satir(tk$anova$asDF); o$levene <- ilk_satir(tk$assump$eqv$asDF)
                      o$tukey <- dene("tukey", ikili(tk$postHoc[[1]]$asDF, duz)) }
  gh <- dene("welch_gh", jmv_cagir(jmv::anovaOneW, data = dd, deps = v, group = ".g", fishers = FALSE, welchs = TRUE,
                                   phMethod = "gamesHowell", phMeanDif = TRUE, phSig = TRUE))
  if (!is.null(gh)) { o$welch <- ilk_satir(gh$anova$asDF); o$gh <- dene("gh", ikili(gh$postHoc[[1]]$asDF, duz)) }
  an <- dene("es", jmv_cagir(jmv::ANOVA, formula = as.formula(paste0("`", v, "` ~ .g")), data = dd, effectSize = c("eta", "omega")))
  if (!is.null(an)) o$es <- ilk_satir(an$main$asDF)
  lm_ <- dene("levene_med", leveneTest(dd[[v]], dd$.g, center = median))
  if (!is.null(lm_)) o$levene_med <- list(F = lm_[1, "F value"], p = lm_[1, "Pr(>F)"])
  kw <- dene("kw", jmv_cagir(jmv::anovaNP, data = dd, deps = v, group = ".g", es = TRUE, pairsDunn = TRUE))
  if (!is.null(kw)) {
    o$kw <- ilk_satir(kw$table$asDF)
    dn <- kw$comparisonsDunn[[1]]$asDF
    o$dunn <- lapply(seq_len(nrow(dn)), function(r) lapply(as.list(dn[r, , drop = FALSE]), function(x) if (is.factor(x)) as.character(x) else x))
  }
  ds <- dene("tanim", jmv_cagir(jmv::descriptives, data = dd, vars = v, splitBy = ".g", n = TRUE, mean = TRUE, sd = TRUE,
                                median = TRUE, min = TRUE, max = TRUE, pc = TRUE, pcValues = "25,50,75", sw = TRUE, missing = FALSE))
  if (!is.null(ds)) o$tanim <- ilk_satir(ds$descriptives$asDF)
  s$sayisal[[v]] <- o
}
for (k in unlist(is_$kategorik)) {
  dd <- d[!is.na(d[[k]]) & !is.na(d[[is_$grup]]), c(k, is_$grup)]
  dd$.k <- factor(dd[[k]]); dd$.g <- factor(dd[[is_$grup]])
  s$kategorik[[k]] <- tryCatch({
    o <- list(fisher_hata = NULL)
    ct <- tryCatch(jmv_cagir(jmv::contTables, data = dd, rows = ".k", cols = ".g", chiSq = TRUE, likeRat = TRUE, fisher = TRUE,
                             phiCra = TRUE, exp = TRUE),
                   error = function(e) { o$fisher_hata <<- conditionMessage(e)
                     jmv_cagir(jmv::contTables, data = dd, rows = ".k", cols = ".g", chiSq = TRUE, likeRat = TRUE, phiCra = TRUE, exp = TRUE) })
    o$chi <- ilk_satir(ct$chiSq$asDF); o$nom <- ilk_satir(ct$nom$asDF)
    o
  }, error = function(e) list(hata = conditionMessage(e)))
}
yaz(s)
