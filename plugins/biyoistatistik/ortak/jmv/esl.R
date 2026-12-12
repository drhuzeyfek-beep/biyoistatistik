# Eslestirilmis / tekrarli olcumler (jmv ttestPS, anovaRM, anovaRMNP; kategorikte stats). Veri R'da ayrica okunur:
# genis bicimde zaman basina sutun, uzun bicimde kimlik x zaman (her hasta tek satira, SPSS CASESTOVARS karsiligi).
# Kategorik kodlar Python'un etiket eslemesiyle (esle) ortak 1..m koduna cevrilir; eslesmeyen kod eksik sayilir (RECODE ELSE=SYSMIS).
# is: veri, meta, bicim ('genis'|'uzun'), K, [kim, zv, kodlar], olcumler[{ad, tip, kaynak[], esle[K]{kod: yeni} | null, m}]
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(jmv))
OLC <- fromJSON(commandArgs(trailingOnly = TRUE)[1], simplifyVector = FALSE)$olcumler
d <- veri_oku(is_$veri, is_$meta)
K <- is_$K
# hata olursa o parca NULL doner; ileti r$hatalar (dongudeki genel r) icine yazilir, eksik deger Python'da yakalanir
dene <- function(ifade, ad) tryCatch(ifade, error = function(e) { r$hatalar[[ad]] <<- conditionMessage(e); NULL })

if (is_$bicim == "uzun") {
  idv <- d[[is_$kim]]; zv <- d[[is_$zv]]
  gecerli <- !is.na(idv) & idv != "" & !is.na(zv)
  ids <- sort(unique(idv[gecerli]))
}
matris <- function(o) {
  X <- matrix(NA_real_, nrow = if (is_$bicim == "uzun") length(ids) else nrow(d), ncol = K)
  for (j in seq_len(K)) {
    if (is_$bicim == "uzun") {
      v <- d[[o$kaynak[[1]]]]; s <- gecerli & zv == is_$kodlar[[j]]
      X[, j] <- v[s][match(ids, idv[s])]
    } else X[, j] <- d[[o$kaynak[[j]]]]
    if (o$tip == "kategorik") {
      es <- o$esle[[j]]
      X[, j] <- vapply(X[, j], function(x) if (is.na(x) || is.null(es[[sprintf("%g", x)]])) NA_real_ else as.numeric(es[[sprintf("%g", x)]]), 0)
    }
  }
  X[stats::complete.cases(X), , drop = FALSE]
}
tanim <- function(df) ilk_satir(jmv_cagir(jmv::descriptives, data = df, vars = names(df), n = TRUE, missing = FALSE,
                                               mean = TRUE, sd = TRUE, median = TRUE, min = FALSE, max = FALSE,
                                               pc = TRUE, pcValues = "25,75", sw = TRUE)$descriptives$asDF)
binom_p <- function(b, c) if (b + c == 0) 1 else binom.test(b, b + c, 0.5)$p.value

s <- list(motor = list(jmv = as.character(packageVersion("jmv")), R = paste(R.version$major, R.version$minor, sep = ".")),
          n_hasta = if (is_$bicim == "uzun") length(ids) else nrow(d), olcumler = list())
for (o in OLC) {
  X <- matris(o); n <- nrow(X); r <- list(n = n, hatalar = list())
  ad <- paste0("e", seq_len(K)); df <- as.data.frame(X); names(df) <- ad
  if (n >= 2 && o$tip == "sayisal") {
    if (K == 2) {
      df$fark <- df$e2 - df$e1
      r$tanim <- dene(tanim(df), "tanim")
      t <- dene(jmv_cagir(jmv::ttestPS, data = df[, ad], pairs = list(list(i1 = "e2", i2 = "e1")), students = TRUE, wilcoxon = TRUE,
                          meanDiff = TRUE, ci = TRUE, effectSize = TRUE, ciES = TRUE)$ttest$asDF, "ttestPS")
      if (!is.null(t)) r$t <- list(t = t[["stat[stud]"]], df = t[["df[stud]"]], p = t[["p[stud]"]], fark = t[["md[stud]"]],
                                    ga_alt = t[["cil[stud]"]], ga_ust = t[["ciu[stud]"]], d = t[["es[stud]"]],
                                    d_alt = t[["ciles[stud]"]], d_ust = t[["ciues[stud]"]],
                                    V = t[["stat[wilc]"]], p_w = t[["p[wilc]"]], rb = t[["es[wilc]"]])
    } else {
      r$tanim <- dene(tanim(df), "tanim")
      cells <- lapply(ad, function(a) list(measure = a, cell = a))
      a <- dene(jmv_cagir(jmv::anovaRM, data = df, rm = list(list(label = "zaman", levels = ad)), rmCells = cells,
                          rmTerms = list("zaman"), effectSize = "partEta", spherTests = TRUE, spherCorr = c("none", "GG"),
                          postHoc = list("zaman"), postHocCorr = "bonf"), "anovaRM")
      if (!is.null(a)) {
        rm <- a$rmTable$asDF; sp <- a$assump$spherTable$asDF; ph <- a$postHoc[[1]]$asDF
        r$anova <- list(F = rm[["F[none]"]][1], p_kd = rm[["p[none]"]][1], p_gg = rm[["p[GG]"]][1], eta2p = rm[["partEta[none]"]][1],
                        mauchly_W = sp$mauch[1], mauchly_p = sp$p[1], gg = sp$gg[1],
                        ikili = setNames(lapply(seq_len(nrow(ph)), function(i) list(p = ph$pbonferroni[i])),
                                         paste(match(as.character(ph$zaman1), ad), match(as.character(ph$zaman2), ad))))
      }
      f <- dene(jmv_cagir(jmv::anovaRMNP, data = df, measures = ad, pairs = TRUE), "anovaRMNP")
      if (!is.null(f)) {
        ft <- f$table$asDF; cp <- f$comp$asDF
        r$friedman <- list(chi2 = ft$stat[1], df = ft$df[1], p = ft$p[1],
                           ikili = setNames(lapply(seq_len(nrow(cp)), function(i) list(t = cp$stat[i], p = cp$p[i])),
                                            paste(match(as.character(cp$i1), ad), match(as.character(cp$i2), ad))))
      }
    }
  } else if (n >= 2) {
    m <- o$m
    r$frekans <- lapply(seq_len(K), function(j) as.list(as.numeric(table(factor(X[, j], levels = seq_len(m))))))
    if (K == 2) {
      tab <- table(factor(X[, 1], levels = seq_len(m)), factor(X[, 2], levels = seq_len(m)))
      r$tablo <- lapply(seq_len(m), function(i) as.numeric(tab[i, ]))
      if (m == 2) r$mcnemar_p <- binom_p(tab[1, 2], tab[2, 1])
      else if (m > 2) {
        b <- dene(stats::mcnemar.test(tab), "mcnemar.test")
        if (!is.null(b) && is.finite(b$statistic)) r$bowker <- list(chi2 = unname(b$statistic), df = unname(b$parameter), p = b$p.value)
        else {
          # stats::mcnemar.test toplami sifir olan hucre ciftinde NaN verir: o ciftler disarida birakilarak ayni formul
          y <- tab[upper.tri(tab)]; x <- t(tab)[upper.tri(tab)]; k_ <- (x + y) > 0
          st <- sum((y[k_] - x[k_])^2 / (y[k_] + x[k_])); dfb <- sum(k_)
          r$bowker <- list(chi2 = st, df = dfb, p = if (dfb > 0) pchisq(st, dfb, lower.tail = FALSE) else NULL, ciftsiz = TRUE)
        }
      }
    } else if (m == 2) {
      B <- (X == 1) * 1
      fq <- dene(stats::friedman.test(B), "friedman.test")
      if (!is.null(fq) && is.finite(fq$statistic)) r$cochran <- list(Q = unname(fq$statistic), p = fq$p.value)
      r$cochran_ikili <- list()
      for (a in 1:(K - 1)) for (b in (a + 1):K)
        r$cochran_ikili[[paste(a, b)]] <- list(p = binom_p(sum(B[, a] == 1 & B[, b] == 0), sum(B[, a] == 0 & B[, b] == 1)))
    }
  }
  s$olcumler[[length(s$olcumler) + 1]] <- r
}
yaz(s)
