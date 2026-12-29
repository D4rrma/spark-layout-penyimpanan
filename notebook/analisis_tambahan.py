"""Analisis eksperimen tambahan (notebook 04). Pakai: python analisis_tambahan.py <folder hasil>
Membaca <hasil>/eksperimen_tambahan_cpu/*.csv; menulis tabel8-10, lampiran, dan gambar 5 ke <hasil>/analisis/."""
import sys, pathlib
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm
from scipy.stats import mannwhitneyu

H = pathlib.Path(sys.argv[1]); T = H / "eksperimen_tambahan_cpu"; A = H / "analisis"; (A / "cetak").mkdir(parents=True, exist_ok=True)
SKALA, FORMAT = ["1bulan", "5bulan", "10bulan"], ["parquet", "orc"]
LAYOUT = ["none", "month", "month_gabung", "day", "day_gabung"]; QUERY = ["filter", "filter_bulan", "filter_hari", "agg", "join"]
def baca(n):
    d = pd.read_csv(T / n, keep_default_na=False)
    for c in d.columns.difference(["sesi", "skala", "runtime", "format", "kompresi", "layout", "query"]): d[c] = pd.to_numeric(d[c])
    return d
q, w = baca("hasil_query.csv"), baca("hasil_tulis.csv")
assert (q.groupby(["skala", "format", "layout", "query"]).size() == 5).all() and len(q) == 750 and len(w) == 150
rng = np.random.default_rng(2026)

def rasio_ci(a, b, n=10000):
    """Rasio median a/b dan CI bootstrap 95%, ditarik ulang di dalam tiap format (daftar pasangan array)."""
    r = np.array([np.median(rng.choice(x, (n, len(x))), axis=1) / np.median(rng.choice(y, (n, len(y))), axis=1) for x, y in zip(a, b)])
    t = np.exp(np.mean([np.log(np.median(x) / np.median(y)) for x, y in zip(a, b)]))
    lo, hi = np.percentile(np.exp(np.log(r).mean(axis=0)), [2.5, 97.5])
    return round(t, 2), round(lo, 2), round(hi, 2)
def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); out = np.empty_like(p); m = 0
    for i, k in enumerate(o): m = max(m, min(1, (len(p) - i) * p[k])); out[k] = m
    return out
def cliff(a, b): return float(np.mean(np.sign(np.subtract.outer(a, b))))
def ambil(d, kol, **k):
    for x, v in k.items(): d = d[d[x] == v]
    return d[kol].to_numpy()

# Tabel 8: tulis dan query per layout, skala 10 bulan (median)
W = w[w.skala == "10bulan"].groupby(["format", "layout"])[["detik_tulis", "n_file", "mb"]].median()
Q = q[q.skala == "10bulan"].pivot_table(index=["format", "layout"], columns="query", values="detik", aggfunc="median")[QUERY]
t8 = W.join(Q).reindex(pd.MultiIndex.from_product([FORMAT, LAYOUT], names=["format", "layout"])).round(2); t8.to_csv(A / "tabel8_penggabungan_file.csv")

# Tabel 9: rincian waktu Q1 per skala (median)
q["detik_baca_data"] = q.detik - q.detik_daftar; q["porsi_daftar"] = q.detik_daftar / q.detik
t9 = (q[q["query"] == "filter"].groupby(["skala", "format", "layout"])[["partisi_dibaca", "file_dibaca", "baris_scan", "mb_baca", "mb_disk", "detik", "detik_daftar", "detik_baca_data", "porsi_daftar"]]
      .median().reindex(pd.MultiIndex.from_product([SKALA, FORMAT, LAYOUT], names=["skala", "format", "layout"])).round(5)); t9.to_csv(A / "tabel9_rincian_waktu_filter.csv")

# Perbandingan berpasangan: rasio gabungan kedua format, CI bootstrap, Mann-Whitney per format (Holm)
P = [("day", "none"), ("day_gabung", "none"), ("day_gabung", "day"), ("month_gabung", "month"), ("month", "none")]; rows = []
for s in SKALA:
    for x, y in P:
        for z in QUERY + ["tulis"]:
            d, kol, k = (w, "detik_tulis", {}) if z == "tulis" else (q, "detik", {"query": z})
            a, b = ([ambil(d, kol, skala=s, format=f, layout=l, **k) for f in FORMAT] for l in (x, y))
            r, lo, hi = rasio_ci(a, b); rows.append(dict(skala=s, layout=x, pembanding=y, metrik=z, rasio=r, ci_bawah=lo, ci_atas=hi,
                **{f"p_{f}": mannwhitneyu(m, n).pvalue for f, m, n in zip(FORMAT, a, b)}, **{f"delta_{f}": round(cliff(m, n), 2) for f, m, n in zip(FORMAT, a, b)}))
c = pd.DataFrame(rows)
for f in FORMAT: c[f"p_{f}_holm"] = c.groupby("skala")[f"p_{f}"].transform(holm).round(3); c[f"p_{f}"] = c[f"p_{f}"].round(4)
c.to_csv(A / "lampiran_tambahan_berpasangan.csv", index=False)

# ANOVA dua arah pada log(waktu)
def anova(d, y, rumus, **ket):
    a = anova_lm(smf.ols(f"np.log({y}) ~ {rumus}", d).fit(), typ=2); e = a.sum_sq / (a.sum_sq + a.sum_sq["Residual"])
    return [dict(**ket, efek=i.replace("C(", "").replace(")", ""), F=round(a.F[i], 2), df=int(a.df[i]), df_res=int(a.df["Residual"]), p=a["PR(>F)"][i], eta2p=round(e[i], 2)) for i in a.index if i != "Residual"]
R = []
for s in SKALA:
    for z in QUERY: R += anova(q[(q.skala == s) & (q["query"] == z)], "detik", "C(format) * C(layout)", skala=s, metrik=z)
    R += anova(w[w.skala == s], "detik_tulis", "C(format) * C(layout)", skala=s, metrik="tulis")
an = pd.DataFrame(R); an["p_holm"] = an.groupby("skala")["p"].transform(holm).round(4); an["p"] = an["p"].round(5); an.to_csv(A / "lampiran_tambahan_anova.csv", index=False)

pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 30)
print(t8.to_string()); print(c[c.skala != "1bulan"].drop(columns=["p_parquet", "p_orc"]).to_string(index=False)); print(an[an.efek != "format"].drop(columns="p").to_string(index=False))

# Uji ambang (bila sudah ada)
if (T / "hasil_ambang.csv").exists():
    h = baca("hasil_ambang.csv"); assert len(h) == 300 and (h.groupby(["ambang", "format", "layout", "query"]).size() == 5).all()
    t10 = h.pivot_table(index=["format", "layout"], columns=["query", "ambang"], values="detik", aggfunc="median")[QUERY].reindex(pd.MultiIndex.from_product([FORMAT, ["none", "day", "day_gabung"]], names=["format", "layout"])).round(2)
    t10.to_csv(A / "tabel10_uji_ambang.csv"); print(t10.to_string())
    print(h[h["query"] == "filter"].groupby(["format", "layout", "ambang"])[["detik", "detik_daftar"]].median().round(2).to_string())
    rows = []
    for z in QUERY:
        for l in ("none", "day", "day_gabung"):
            a, b = ([ambil(h, "detik", format=f, layout=l, query=z, ambang=t) for f in FORMAT] for t in (32, 10000))
            r, lo, hi = rasio_ci(a, b); rows.append(dict(query=z, banding=f"{l}: 32 / 10000", rasio=r, ci_bawah=lo, ci_atas=hi))
        for t in (32, 10000):
            for l in ("day", "day_gabung"):
                a, b = ([ambil(h, "detik", format=f, layout=x, query=z, ambang=t) for f in FORMAT] for x in (l, "none"))
                r, lo, hi = rasio_ci(a, b); rows.append(dict(query=z, banding=f"{l} / none, ambang {t}", rasio=r, ci_bawah=lo, ci_atas=hi))
    r10 = pd.DataFrame(rows); r10.to_csv(A / "lampiran_uji_ambang_rasio.csv", index=False); print(r10.to_string(index=False))
    R = []
    for z in QUERY: R += anova(h[(h["query"] == z) & (h.layout != "none")], "detik", "C(ambang) * C(layout) * C(format)", metrik=z)
    a10 = pd.DataFrame(R); a10["p_holm"] = holm(a10["p"]).round(4); a10["p"] = a10["p"].round(5); a10.to_csv(A / "lampiran_uji_ambang_anova.csv", index=False); print(a10[a10.efek == "ambang"].to_string(index=False))

    # Gambar 5: rincian waktu Q1 per jumlah folder partisi, dan efek menaikkan ambang
    plt.rcParams.update({"font.family": "Arial", "font.size": 8.5, "axes.titlesize": 9, "axes.spines.top": False, "axes.spines.right": False})
    f_, ax = plt.subplots(1, 2, figsize=(5.9, 2.9), sharey=True, gridspec_kw=dict(width_ratios=[3, 2])); ax[0].set_ylim(0, 4.1)
    def tumpuk(a, x, d, lab):
        m = d[["detik_daftar", "detik"]].median(); a.bar(x, m.detik_daftar, .62, color="#404040", ec="black", lw=.7, label="Mendaftar folder dan file" if lab else None)
        a.bar(x, m.detik - m.detik_daftar, .62, bottom=m.detik_daftar, color="white", ec="black", lw=.7, label="Merencanakan dan menjalankan query" if lab else None)
        a.text(x, m.detik + .06, f"{m.detik:.2f}".replace(".", ","), ha="center", fontsize=8)
    p = q[(q["query"] == "filter") & (q.format == "parquet")]; F = {"1bulan": 31, "5bulan": 151, "10bulan": 304}
    for i, s in enumerate(SKALA):
        for j, l in enumerate(("none", "day")): tumpuk(ax[0], i * 2.3 + j * .85, p[(p.skala == s) & (p.layout == l)], i + j == 0)
    ax[0].set_xticks([i * 2.3 + j * .85 for i in range(3) for j in range(2)], ["none", "day"] * 3); ax[0].set_title("(a) Ambang bawaan (32),\ntiga skala"); ax[0].set_ylabel("Waktu Q1 (detik)")
    for i, s in enumerate(SKALA): ax[0].text(i * 2.3 + .42, -.2, f"{s.replace('bulan', ' bulan')}\n({F[s]} folder)", ha="center", va="top", fontsize=8.5, transform=ax[0].get_xaxis_transform())
    for i, l in enumerate(("none", "day", "day_gabung")):
        d = h[(h["query"] == "filter") & (h.format == "parquet") & (h.ambang == 10000) & (h.layout == l)]; tumpuk(ax[1], i, d, False)
    ax[1].set_xticks(range(3), ["none", "day", "day\ndigabung"]); ax[1].set_title("(b) Ambang 10.000,\n10 bulan (304 folder)")
    f_.legend(*ax[0].get_legend_handles_labels(), loc="lower center", ncol=2, frameon=False); f_.tight_layout(rect=(0, .08, 1, 1)); f_.savefig(A / "cetak" / "gambar5.png", dpi=400)

# Uji batas ambang dan data acak (bila sudah ada)
if (T / "hasil_batas.csv").exists():
    b_ = baca("hasil_batas.csv"); assert len(b_) == 720 and (b_.groupby(["n_folder", "format", "ambang", "query"]).size() == 10).all()
    rows = []
    for z in ("satu_folder", "semua"):
        for n in sorted(b_.n_folder.unique()):
            a, b = ([ambil(b_, "detik", format=f, n_folder=n, query=z, ambang=t) for f in FORMAT] for t in (32, 10000))
            r, lo, hi = rasio_ci(a, b); g = lambda t, k: b_[(b_["query"] == z) & (b_.n_folder == n) & (b_.ambang == t)].groupby("format")[k].median().round(3)
            rows.append(dict(query=z, n_folder=n, **{f"{f}_{t}": g(t, "detik")[f] for t in (32, 10000) for f in FORMAT}, **{f"daftar_{f}_{t}": g(t, "detik_daftar")[f] for t in (32, 10000) for f in FORMAT}, rasio=r, ci_bawah=lo, ci_atas=hi))
    t11 = pd.DataFrame(rows); t11.to_csv(A / "tabel11_uji_batas.csv", index=False); print(t11.to_string(index=False))

    # Gambar 6: waktu query satu folder menurut jumlah folder partisi (Parquet; median dan IQR)
    f_, ax = plt.subplots(figsize=(4.6, 2.7)); X = sorted(b_.n_folder.unique())
    for t, mk, fc, ls, lab in ((32, "s", "black", "-", "Ambang 32 (bawaan)"), (10000, "o", "white", "--", "Ambang 10.000")):
        e = b_[(b_["query"] == "satu_folder") & (b_.format == "parquet") & (b_.ambang == t)].groupby("n_folder")["detik"].quantile([.25, .5, .75]).unstack().loc[X]
        ax.errorbar(range(len(X)), e[.5], yerr=[e[.5] - e[.25], e[.75] - e[.5]], color="black", ls=ls, marker=mk, mfc=fc, ms=5, lw=1, capsize=2.5, label=lab)
    ax.axvline(X.index(32) + .5, color="0.5", lw=.8, ls=":"); ax.set_xticks(range(len(X)), X); ax.set_ylim(0); ax.set_xlabel("Jumlah folder partisi"); ax.set_ylabel("Waktu query satu folder (detik)")
    ax.legend(frameon=False, loc="upper left"); f_.tight_layout(); f_.savefig(A / "cetak" / "gambar6.png", dpi=400)
if (T / "hasil_acak.csv").exists():
    k_ = baca("hasil_acak.csv"); QB = ["filter", "filter_hari", "agg"]; assert len(k_) == 180 and (k_.groupby(["format", "layout", "ambang", "query"]).size() == 5).all()
    m = k_.groupby(["format", "layout", "ambang", "query"])[["detik", "baris_scan", "mb_baca"]].median().unstack("query").round(3); m.to_csv(A / "tabel12_data_acak.csv"); print(m.to_string())
    rows = []
    for z in QB:
        for (x, tx), (y, ty) in ((("none_acak", 32), ("none", 32)), (("day", 32), ("none_acak", 32)), (("day", 10000), ("none_acak", 10000)), (("day", 10000), ("none", 10000))):
            a, b = ([ambil(k_, "detik", format=f, layout=l, query=z, ambang=t) for f in FORMAT] for l, t in ((x, tx), (y, ty)))
            r, lo, hi = rasio_ci(a, b); rows.append(dict(query=z, banding=f"{x} / {y}, ambang {tx}", rasio=r, ci_bawah=lo, ci_atas=hi))
    r12 = pd.DataFrame(rows); r12.to_csv(A / "lampiran_data_acak_rasio.csv", index=False); print(r12.to_string(index=False))
