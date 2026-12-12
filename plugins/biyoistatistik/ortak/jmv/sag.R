# Sagkalim (survival paketi; jamovi kurulumunda var): Kaplan-Meier (log(-log) GA), medyan ve %95 GA (R yontemi:
# GA bantlarinin 0.5'i kestigi zamanlar), istenen zamanlarda S(t), log-rank, Cox (Breslow) ve her parametre icin
# x*ln(t) zamana bagli terim.
# is: veri, meta, sure, olay, olay_kod, km (TRUE/FALSE), grup (yoksa null), gkod[], zamanlar[], kolon [{ad, degisken, kod}], ph (TRUE/FALSE)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(survival))
d <- veri_oku(is_$veri, is_$meta)
tt_ <- d[[is_$sure]]; ee <- d[[is_$olay]]
gr <- if (is.null(is_$grup)) NULL else d[[is_$grup]]
s <- list(motor = list(R = paste(R.version$major, R.version$minor, sep = "."),
                       survival = as.character(packageVersion("survival"))), hatalar = list())
dene <- function(ifade, ad) tryCatch(ifade, error = function(e) { s$hatalar[[ad]] <<- conditionMessage(e); NULL })

# ---------------- Kaplan-Meier ----------------
k <- !is.na(tt_) & !is.na(ee) & (if (is.null(gr)) TRUE else !is.na(gr))
zam <- unlist(is_$zamanlar)
km1 <- function(t, e) {
  f <- survfit(Surv(t, e) ~ 1, conf.type = "log-log")
  tb <- summary(f)$table
  o <- f$n.event > 0
  r <- list(n = f$n, olay = sum(f$n.event), olay_t = f$time[o], olay_S = f$surv[o], olay_se = (f$std.err * f$surv)[o],
            medyan = unname(tb["median"]), medyan_alt = unname(tb["0.95LCL"]), medyan_ust = unname(tb["0.95UCL"]))
  if (length(zam)) {
    sm <- summary(f, times = zam, extend = TRUE)
    r$zamanda <- list(t = sm$time, S = sm$surv, alt = sm$lower, ust = sm$upper, risk = sm$n.risk)
  }
  r
}
s$gruplar <- list()
if (!isTRUE(is_$km)) {
} else if (is.null(gr)) {
  s$gruplar[["tum"]] <- dene(km1(tt_[k], as.integer(ee[k] == is_$olay_kod)), "km")
} else {
  for (c in unlist(is_$gkod)) {
    kk <- k & gr == c
    if (sum(kk) > 0) s$gruplar[[sprintf("%g", c)]] <- dene(km1(tt_[kk], as.integer(ee[kk] == is_$olay_kod)), paste0("km_", c))
  }
  lr <- dene(survdiff(Surv(tt_[k], as.integer(ee[k] == is_$olay_kod)) ~ factor(gr[k])), "logrank")
  if (!is.null(lr)) {
    df <- sum(lr$n > 0) - 1
    s$logrank <- list(ki2 = lr$chisq, df = df, p = pchisq(lr$chisq, df, lower.tail = FALSE))
  }
}

# ---------------- Cox ----------------
kol <- is_$kolon
if (is.data.frame(kol)) kol <- lapply(seq_len(nrow(kol)), function(i) as.list(kol[i, ]))
if (length(kol)) {
  degs <- unique(vapply(kol, function(x) x$degisken, ""))
  kc <- !is.na(tt_) & !is.na(ee)
  for (v in degs) kc <- kc & !is.na(d[[v]])
  X <- as.data.frame(lapply(kol, function(x) {
    v <- d[[x$degisken]][kc]
    if (is.null(x$kod) || is.na(x$kod)) as.numeric(v) else as.numeric(v == x$kod)
  }))
  names(X) <- paste0("x", seq_along(kol))
  X$.t <- tt_[kc]; X$.e <- as.integer(ee[kc] == is_$olay_kod)
  fo <- as.formula(paste("Surv(.t, .e) ~", paste(paste0("x", seq_along(kol)), collapse = " + ")))
  kont <- coxph.control(eps = 1e-10, iter.max = 100)
  m <- dene(coxph(fo, data = X, ties = "breslow", control = kont), "cox")
  if (!is.null(m)) {
    cf <- summary(m)$coefficients
    s$cox <- list(n = m$n, olay = m$nevent, B = unname(cf[, "coef"]), SE = unname(cf[, "se(coef)"]),
                  z = unname(cf[, "z"]), p = unname(cf[, "Pr(>|z|)"]), HR = unname(cf[, "exp(coef)"]),
                  alt = unname(exp(cf[, "coef"] - qnorm(0.975) * cf[, "se(coef)"])),
                  ust = unname(exp(cf[, "coef"] + qnorm(0.975) * cf[, "se(coef)"])),
                  m2ll = -2 * m$loglik[2], lr = unname(summary(m)$logtest["test"]), lr_df = unname(summary(m)$logtest["df"]),
                  lr_p = unname(summary(m)$logtest["pvalue"]), skor = unname(summary(m)$sctest["test"]),
                  skor_p = unname(summary(m)$sctest["pvalue"]))
    if (isTRUE(is_$ph)) {
      s$ph <- list()
      for (j in seq_along(kol)) {
        fj <- as.formula(paste("Surv(.t, .e) ~", paste(paste0("x", seq_along(kol)), collapse = " + "), "+ tt(x", j, ")", sep = ""))
        mj <- dene(coxph(fj, data = X, ties = "breslow", control = kont, tt = function(x, t, ...) x * log(t)), paste0("ph_", j))
        if (!is.null(mj)) {
          cj <- summary(mj)$coefficients
          s$ph[[j]] <- list(B = unname(cj[nrow(cj), "coef"]), p = unname(cj[nrow(cj), "Pr(>|z|)"]))
        } else s$ph[[j]] <- list(B = NULL, p = NULL)
      }
    }
  }
}
yaz(s)
