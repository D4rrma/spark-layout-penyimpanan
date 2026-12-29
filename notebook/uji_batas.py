# Dua uji penutup. Dijalankan dari notebook 04 setelah sel 1-7 (memakai fungsi dan data di sana).
#   A. Batas ambang: data tetap (Januari 2026), hanya jumlah folder partisi yang berubah, termasuk tepat 32 dan 33.
#   B. Data acak: apakah partisi harian lebih berguna bila baris tidak tersusun menurut waktu (skala 10 bulan)?
# Hasil disimpan ke Drive tiap ulangan; bila sesi putus, jalankan ulang dan ulangan yang sudah lengkap dilewati.
KUNCI_AMBANG = "spark.sql.sources.parallelPartitionDiscovery.threshold"

def selesai_dari(berkas, n_per_ulangan):
    rows = baca_csv(berkas); hit = {}
    for r in rows: hit[int(r["ulangan"])] = hit.get(int(r["ulangan"]), 0) + 1
    ok = {u for u, c in hit.items() if c == n_per_ulangan}
    return [r for r in rows if int(r["ulangan"]) in ok], ok

def ukur_di(p, f, fungsi):
    """Seperti ukur() di notebook, tetapi untuk folder dan query bebas."""
    spark.catalog.clearCache(); kosongkan_cache(p)
    t0 = time.perf_counter(); d = spark.read.format(f).load(str(p)); t1 = time.perf_counter()
    r = fungsi(d); out = r.collect(); t2 = time.perf_counter()
    return out, dict(detik=round(t2 - t0, 4), detik_daftar=round(t1 - t0, 4), **metrik_query(r, f))

try:
    # ---------- A. Batas ambang ----------
    FOLDER = [8, 16, 24, 32, 33, 48, 64, 128, 256]; AMBANG = [32, 10000]; N_A = 10
    F_BATAS = DRIVE_HASIL / "hasil_batas.csv"
    KOMBI = [(n, f, a, q) for n in FOLDER for f in FORMAT for a in AMBANG for q in ("satu_folder", "semua")]
    rows_b, ok = selesai_dari(F_BATAS, len(KOMBI))
    sisa = [u for u in range(1, N_A + 1) if u not in ok]
    if sisa:
        stg, n_baris = siapkan("1bulan")
        b = stg.agg(F.min(F.unix_timestamp("tpep_pickup_datetime")).alias("a"), F.max(F.unix_timestamp("tpep_pickup_datetime")).alias("z")).collect()[0]
        def lokasi(n, f): return DATA / "batas" / f"{f}_{n}"
        for n in FOLDER:
            potongan = F.floor((F.unix_timestamp("tpep_pickup_datetime") - b["a"]) * n / (b["z"] - b["a"] + 1)).cast("int")
            d = stg.withColumn("potongan", potongan).repartition("potongan")      # n irisan waktu, satu file per folder
            for f in FORMAT:
                p = lokasi(n, f); shutil.rmtree(p, ignore_errors=True)
                d.write.format(f).option("compression", KOMPRESI).partitionBy("potongan").save(str(p))
                assert sum(1 for x in p.iterdir() if x.is_dir()) == n and ukuran(p)[0] == n, (n, f)
        print(f"A. {n_baris:,} baris, jumlah folder {FOLDER}", flush=True)
        def satu_folder(n): return lambda d: d.where(F.col("potongan") == str(n // 2)).agg(F.count("*").alias("n"), F.sum("total_amount").alias("s"))
        for u in sisa:
            t_mulai, rng = time.time(), random.Random(f"batas-{u}"); baru = []
            q_agg(stg).collect()                                                    # pemanasan (tidak diukur)
            urut = KOMBI[:]; rng.shuffle(urut)
            for i, (n, f, a, q) in enumerate(urut, 1):
                spark.conf.set(KUNCI_AMBANG, a)
                out, m = ukur_di(lokasi(n, f), f, q_agg if q == "semua" else satu_folder(n))
                if q == "semua": assert sum(r["n"] for r in out) == n_baris
                else: assert out[0]["n"] > 0 and m["partisi_dibaca"] == 1
                baru.append(dict(sesi=SESI, ulangan=u, urutan=i, n_folder=n, format=f, ambang=a, query=q, **m))
            rows_b += baru; tulis_csv(F_BATAS, list(rows_b[0]), rows_b)
            print(f"   A ulangan {u} tersimpan ({(time.time() - t_mulai) / 60:.1f} menit)", flush=True)
    print("A SELESAI:", len(rows_b), "baris", flush=True)

    # ---------- B. Data acak ----------
    F_ACAK = DRIVE_HASIL / "hasil_acak.csv"; Q_B = ("filter", "filter_hari", "agg"); N_B = 5
    KOMBI = [(f, l, a, q) for f in FORMAT for l in ("none", "none_acak", "day") for a in (32, 10000) for q in Q_B]
    rows_c, ok = selesai_dari(F_ACAK, len(KOMBI))
    sisa = [u for u in range(1, N_B + 1) if u not in ok]
    if sisa:
        spark.conf.set(KUNCI_AMBANG, 32)
        stg, n_baris = siapkan("10bulan")
        for f in FORMAT:
            for l in ("none", "day"): tulis(stg, f, l)
            p = path_of(f, "none_acak"); shutil.rmtree(p, ignore_errors=True)
            stg.repartition(8, F.rand(1)).sortWithinPartitions(F.rand(2)).write.format(f).option("compression", KOMPRESI).save(str(p))
            print(f"   {f}: {ukuran(p)[0]} file acak, {ukuran(p)[1] / 2**20:.0f} MB; {ukuran(path_of(f, 'none'))[1] / 2**20:.0f} MB tersusun", flush=True)
        acuan = {}
        for u in sisa:
            t_mulai, rng = time.time(), random.Random(f"acak-{u}"); baru = []
            q_agg(spark.read.parquet(str(path_of("parquet", "none")))).collect()   # pemanasan (tidak diukur)
            urut = KOMBI[:]; rng.shuffle(urut)
            for i, (f, l, a, q) in enumerate(urut, 1):
                spark.conf.set(KUNCI_AMBANG, a)
                h, m = ukur(f, l, q)
                assert sama(h, acuan.setdefault(q, h)), f"hasil berbeda: {f} {l} {q}"
                baru.append(dict(sesi=SESI, ulangan=u, urutan=i, format=f, layout=l, ambang=a, query=q, **m))
            rows_c += baru; tulis_csv(F_ACAK, list(rows_c[0]), rows_c)
            print(f"   B ulangan {u} tersimpan ({(time.time() - t_mulai) / 60:.1f} menit)", flush=True)
    print("B SELESAI:", len(rows_c), "baris", flush=True)
finally:
    spark.conf.set(KUNCI_AMBANG, 32)

import pandas as pd
db, dc = pd.DataFrame(rows_b), pd.DataFrame(rows_c)
for d in (db, dc):
    for k in ("detik", "detik_daftar", "ambang", "baris_scan"): d[k] = pd.to_numeric(d[k])
db["n_folder"] = pd.to_numeric(db["n_folder"])
display(db[db["query"] == "satu_folder"].pivot_table(index="n_folder", columns=["format", "ambang"], values="detik", aggfunc="median").round(2))
display(dc.pivot_table(index=["format", "layout", "ambang"], columns="query", values="detik", aggfunc="median").round(2))
display(dc[dc["query"] == "filter"].groupby(["format", "layout"])["baris_scan"].median())
