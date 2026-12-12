# Excel'i R (openxlsx) ile okur: veri temizligi dogrulamasinda Python okuyucusundan (xlsx_oku.py) bagimsiz ikinci okuyucu.
# is: xlsx, sayfa. Sonuc: sutunlar (her biri satir 1'den itibaren metin; bos -> null)
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
suppressPackageStartupMessages(library(openxlsx))
d <- read.xlsx(is_$xlsx, sheet = is_$sayfa, colNames = FALSE, skipEmptyRows = FALSE, skipEmptyCols = FALSE,
               detectDates = FALSE, na.strings = character(0))
ilk <- openxlsx::getSheetNames(is_$xlsx)
kol <- lapply(d, function(x) {
  if (is.numeric(x)) ifelse(is.na(x), NA, sprintf("%.17g", x)) else ifelse(is.na(x), NA, as.character(x))
})
names(kol) <- NULL
yaz(list(sutunlar = kol, satir_sayisi = nrow(d), openxlsx = as.character(packageVersion("openxlsx"))))
