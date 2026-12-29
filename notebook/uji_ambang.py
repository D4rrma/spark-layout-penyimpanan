# Uji penyebab penalti partisi harian. Dijalankan dari notebook 04 setelah langkah 8 (memakai layout yang sudah ditulis).
# Bila folder partisi lebih banyak dari spark.sql.sources.parallelPartitionDiscovery.threshold (bawaan 32), Spark
# mendaftar file lewat job terdistribusi (satu task per folder). Di sini ambang itu dinaikkan; hal lain tetap sama.
KUNCI_AMBANG = "spark.sql.sources.parallelPartitionDiscovery.threshold"
AMBANG = [32, 10000]
LAYOUT_UJI = ["none", "day", "day_gabung"]
F_AMBANG = DRIVE_HASIL / "hasil_ambang.csv"
SKALA_UJI = list(DAFTAR_SKALA)[-1]                      # layout di disk berasal dari skala terakhir yang dijalankan
n_folder = sum(1 for x in path_of("parquet", "day").iterdir() if x.is_dir())
n_baris = spark.read.parquet(str(path_of("parquet", "none"))).count()
print(f"skala {SKALA_UJI}: {n_baris:,} baris, {n_folder} folder partisi harian", flush=True)
assert n_folder > 32, "layout harian di disk harus lebih dari 32 folder"

rows_a, acuan = [], {}
try:
    for u in range(1, N_ULANGAN + 1):
        t_mulai, rng = time.time(), random.Random(f"ambang-{SKALA_UJI}-{u}")
        q_agg(spark.read.parquet(str(path_of("parquet", "none")))).collect()   # pemanasan (tidak diukur)
        urut = [(a, f, l, q) for a in AMBANG for f in FORMAT for l in LAYOUT_UJI for q in QUERY]; rng.shuffle(urut)
        for i, (a, f, l, q) in enumerate(urut, 1):
            spark.conf.set(KUNCI_AMBANG, a)
            h, m = ukur(f, l, q)
            assert sama(h, acuan.setdefault(q, h)), f"hasil berbeda: {a} {f} {l} {q}"
            rows_a.append(dict(sesi=SESI, skala=SKALA_UJI, ulangan=u, urutan=i, ambang=a, format=f, layout=l, query=q, **m))
        tulis_csv(F_AMBANG, list(rows_a[0]), rows_a)
        print(f"   ulangan {u} tersimpan ({(time.time() - t_mulai) / 60:.1f} menit)", flush=True)
finally:
    spark.conf.set(KUNCI_AMBANG, 32)

import pandas as pd
da = pd.DataFrame(rows_a)
display(da.pivot_table(index=["format", "layout", "ambang"], columns="query", values="detik", aggfunc="median").round(2))
display(da[da["query"] == "filter"].groupby(["format", "layout", "ambang"])[["detik", "detik_daftar"]].median().round(2))
print("SELESAI:", len(rows_a), "baris")
