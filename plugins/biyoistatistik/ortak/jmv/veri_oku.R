# temiz.csv'yi analiz betiklerinin okudugu yolla okur ve geri yazar (yazma-okuma dogrulamasi icin).
# is: veri, meta. Sonuc: sutunlar {ad: [deger]}
kendi <- sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE)[1])
source(file.path(dirname(kendi), "ortak.R"), encoding = "UTF-8")
d <- veri_oku(is_$veri, is_$meta)
yaz(list(sutunlar = lapply(d, function(x) if (is.numeric(x)) ifelse(is.na(x), NA, sprintf("%.17g", x)) else x),
         satir_sayisi = nrow(d)))
