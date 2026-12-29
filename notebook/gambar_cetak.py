"""Gambar versi cetak (hitam-putih). Pakai, setelah notebook 03: python gambar_cetak.py <folder hasil>
Menulis gambar2.png, gambar3.png, gambar4.png, dan gambar6_kolom.png ke <hasil>/analisis/cetak/."""
import sys, pathlib; H = pathlib.Path(sys.argv[1]); A = H / "analisis"
import pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Arial", "font.size": 8.5, "axes.titlesize": 9, "axes.spines.top": False, "axes.spines.right": False, "hatch.linewidth": 0.6})
O = A / "cetak"; O.mkdir(exist_ok=True)
r = pd.read_csv(A / "ringkasan_query_semua_run.csv", keep_default_na=False).astype({c: float for c in ("median", "q1", "q3", "rasio_vs_none")}); S = r; r = r[r.run == "cpu-10"]

G = [("parquet", "snappy"), ("parquet", "zstd"), ("orc", "snappy"), ("orc", "zstd")]; N = ["Parquet\nsnappy", "Parquet\nzstd", "ORC\nsnappy", "ORC\nzstd"]
Q = [("filter", "Q1 filter"), ("agg", "Q2 agregasi"), ("join", "Q3 join")]
GAYA = {"none": ("white", ""), "month": ("#bdbdbd", ""), "day": ("#404040", "")}
def ambil(d, **k):
    for a, b in k.items(): d = d[d[a] == b]
    assert len(d) == 1, (k, len(d)); return d.iloc[0]
def dasar(h):
    f, ax = plt.subplots(1, 3, figsize=(5.9, h), sharey=True)
    for a, (_, t) in zip(ax, Q): a.set_title(t); a.tick_params(length=2.5)
    return f, ax
def simpan(f, ax, nama, hl, lab, xl):
    f.legend(hl, lab, loc="lower center", ncol=len(lab), frameon=False); ax[1].set_xlabel(xl); ax[0].invert_yaxis()
    f.tight_layout(rect=(0, .07, 1, 1), w_pad=.8); f.savefig(O / nama, dpi=400); plt.close(f)
f, ax = dasar(3.7)
for a, (q, _) in zip(ax, Q):
    for j, l in enumerate(GAYA):
        d = [ambil(r, format=x, kompresi=k, layout=l, query=q) for x, k in G]
        a.barh([i + (j-1)*.27 for i in range(4)], [x["median"] for x in d], .25, color=GAYA[l][0], ec="black", lw=.7, label=l,
               xerr=[[x["median"]-x.q1 for x in d], [x.q3-x["median"] for x in d]], error_kw=dict(lw=.9, capsize=1.8, ecolor="#808080" if l == "day" else "black"))
    c = ambil(r, format="csv", query=q); a.barh([4], [c["median"]], .4, color="white", ec="black", lw=.7, hatch="////", label="CSV")
    a.text(c["median"]*.9, 3.62, f"{c['median']:.0f} s", ha="right", va="bottom", fontsize=8); a.set_xscale("log"); a.set_xlim(.2, 200)
    a.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))); a.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax[0].set_yticks(range(5), N + ["CSV"]); simpan(f, ax, "gambar2.png", *ax[0].get_legend_handles_labels(), "Waktu query (detik, skala log)")
f, ax = dasar(3.0)
for a, (q, _) in zip(ax, Q):
    for j, l in enumerate(("month", "day")):
        v = [ambil(r, format=x, kompresi=k, layout=l, query=q).rasio_vs_none for x, k in G]; y = [i + (j-.5)*.36 for i in range(4)]
        a.barh(y, v, .33, color=GAYA[l][0], ec="black", lw=.7, label=l)
        for yy, vv in zip(y, v): a.text(max(vv, 1) + .25, yy, f"{vv:.1f}".replace(".", ","), va="center", fontsize=8)
    a.axvline(1, ls="--", c="black", lw=.8); a.set_xlim(0, 14)
ax[0].set_yticks(range(4), N); simpan(f, ax, "gambar3.png", *ax[0].get_legend_handles_labels(), "Rasio median terhadap layout none (kali)")
f, ax = dasar(3.0)
for a, (q, _) in zip(ax, Q):
    for j, (k0, lab, c) in enumerate((("cpu-1", "1 bulan", "#d9d9d9"), ("cpu-10", "10 bulan", "#404040"))):
        v = [ambil(S, run=k0, format=x, kompresi=k, layout="day", query=q).rasio_vs_none for x, k in G]; y = [i + (j-.5)*.36 for i in range(4)]
        a.barh(y, v, .33, color=c, ec="black", lw=.7, label=lab)
        for yy, vv in zip(y, v): a.text(max(vv, 1) + .25, yy, f"{vv:.1f}".replace(".", ","), va="center", fontsize=8)
    a.axvline(1, ls="--", c="black", lw=.8); a.set_xlim(0, 14)
ax[0].set_yticks(range(4), N); simpan(f, ax, "gambar4.png", *ax[0].get_legend_handles_labels(), "Rasio median day terhadap none (kali)")

# Waktu query satu folder menurut jumlah folder partisi, versi satu kolom
plt.rcParams.update({"font.family": "Arial", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
b = pd.read_csv(H / "eksperimen_tambahan_cpu" / "hasil_batas.csv"); b = b[(b["query"] == "satu_folder") & (b.format == "parquet")]; X = sorted(b.n_folder.unique())
f, ax = plt.subplots(figsize=(3.11, 2.35))
for t, mk, fc, ls, lab in ((32, "s", "black", "-", "Ambang 32 (bawaan)"), (10000, "o", "white", "--", "Ambang 10.000")):
    e = b[b.ambang == t].groupby("n_folder")["detik"].quantile([.25, .5, .75]).unstack().loc[X]
    ax.errorbar(range(len(X)), e[.5], yerr=[e[.5] - e[.25], e[.75] - e[.5]], color="black", ls=ls, marker=mk, mfc=fc, ms=4, lw=.9, capsize=2, label=lab)
    if t == 32: assert round(e[.5][32], 2) == .21 and round(e[.5][33], 2) == .60
ax.axvline(X.index(32) + .5, color="0.5", lw=.8, ls=":"); ax.set_xticks(range(len(X)), X); ax.set_ylim(0); ax.set_xlabel("Jumlah folder partisi"); ax.set_ylabel("Waktu query (detik)")
ax.legend(frameon=False, loc="upper left"); f.tight_layout(pad=.3); f.savefig(H / "analisis/cetak/gambar6_kolom.png", dpi=400)
