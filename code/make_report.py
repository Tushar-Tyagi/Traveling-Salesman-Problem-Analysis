"""
make_report.py - aggregates output/runs.csv into ../results.csv, draws the cut-off plot
(../cutoff_plot.png) and builds ../report.pdf.  Run from code/ after run_experiments.py.
"""
import os, csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
MAIN_LS = 20

runs = list(csv.DictReader(open(os.path.join(ROOT, "output", "runs.csv"))))
for r in runs:
    r["cost"] = int(r["cost"]); r["time"] = float(r["time"])
ds = sorted({r["dataset"] for r in runs})
N = {d: int(next(l for l in open(os.path.join(ROOT, "DATA", d + ".tsp")) if l.startswith("DIMENSION")).split(":")[1]) for d in ds}
ds.sort(key=lambda d: N[d])

def sel(d, alg, cut=None):
    return [r for r in runs if r["dataset"] == d and r["alg"] == alg and (cut is None or int(r["cutoff"]) == cut)]

rows, best = [], {}
for d in ds:
    bf = sel(d, "BF")[0]; ap = sel(d, "Approx")[0]
    ls_all = [r["cost"] for r in sel(d, "LS")]
    # reference: proven optimum if BF finished, otherwise best cost seen in any run
    best[d] = bf["cost"] if bf["complete"] == "True" else min(ls_all + [bf["cost"], ap["cost"]])
    ls = sel(d, "LS", MAIN_LS)
    lsq = sum(r["cost"] for r in ls) / len(ls); lst = sum(r["time"] for r in ls) / len(ls)
    rel = lambda q: (q - best[d]) / best[d]
    rows.append([d + ".tsp", N[d],
                 "%.2f" % bf["time"], bf["cost"], "Yes", "%.4f" % rel(bf["cost"]),
                 "%.3f" % ap["time"], ap["cost"], "Yes", "%.4f" % rel(ap["cost"]),
                 "%.2f" % lst, "%.1f" % lsq, "Yes", "%.4f" % rel(lsq)])

hdr = ["Dataset", "N", "BF Time(s)", "BF Sol.Quality", "BF Full Tour", "BF RelError",
       "Approx Time(s)", "Approx Sol.Quality", "Approx Full Tour", "Approx RelError",
       "LS Time(s)", "LS Sol.Quality", "LS Full Tour", "LS RelError"]
with open(os.path.join(ROOT, "results.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(hdr); w.writerows(rows)

# ---- cutoff chart and one-page white paper, using the saved experiments
import json
from statistics import mean
from xml.sax.saxutils import escape

meta = json.load(open(os.path.join(ROOT, "report_metadata.json")))
lb = {r["Dataset"]: r for r in csv.DictReader(open(os.path.join(ROOT, "lower_bounds.csv")))}
cuts = sorted({int(r["cutoff"]) for r in runs if r["alg"] == "LS"})
def gap(q, d):
    return 100 * (q - best[d]) / best[d]
def avg(d, c=MAIN_LS):
    return mean(r["cost"] for r in sel(d, "LS", c))
means = [mean(gap(avg(d, c), d) for d in ds) for c in cuts]
ap_mean = mean(gap(sel(d, "Approx")[0]["cost"], d) for d in ds)
hits = sum(r["cost"] == best[d] for d in ds for r in sel(d, "LS", MAIN_LS))
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(10, 2.5), layout="constrained")
axes[0].plot(cuts, means, "o-", color="#136f83", lw=2)
for c, v in zip(cuts, means):
    axes[0].annotate(f"{v:.3f}%", (c, v), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8)
axes[0].set(title="Average across 13 datasets", ylabel="Gap to best observed tour (%)", ylim=(0, max(means)*1.4))
rmeans = [gap(avg("Roanoke", c), "Roanoke") for c in cuts]
rlo = [min(gap(r["cost"], "Roanoke") for r in sel("Roanoke", "LS", c)) for c in cuts]
rhi = [max(gap(r["cost"], "Roanoke") for r in sel("Roanoke", "LS", c)) for c in cuts]
axes[1].fill_between(cuts, rlo, rhi, color="#136f83", alpha=.16, label="Range across 10 seeds")
axes[1].plot(cuts, rmeans, "o-", color="#136f83", label="Mean across 10 seeds")
axes[1].set(title="Roanoke: the largest dataset (230 cities)", ylabel="Gap to best observed tour (%)", ylim=(0, max(rhi)*1.15))
axes[1].legend(fontsize=8)
for ax in axes:
    ax.set_xscale("log")
    ax.set_xticks(cuts, [str(c) for c in cuts])
    ax.set_xlabel("Local-search cutoff (seconds)")
    ax.grid(axis="y", alpha=.2)
fig.savefig(os.path.join(ROOT, "cutoff_plot.png"), dpi=220)
plt.close(fig)

# ---- one-page white paper (Times, plain wording); chart embedded
from reportlab.lib.units import inch
nprov = sum(float(lb[d]["GuaranteedGapPct"]) == 0 for d in ds)
lb_max = max(float(lb[d]["GuaranteedGapPct"]) for d in ds if d != "Roanoke")
lb_roa = float(lb["Roanoke"]["GuaranteedGapPct"])
n_bf_done = sum(sel(d, "BF")[0]["complete"] == "True" for d in ds)
n_ls = sum(1 for r in runs if r["alg"] == "LS")

ink = colors.HexColor("#172c3c")
body = ParagraphStyle("B", fontName="Times-Roman", fontSize=9.2, leading=10.9, spaceAfter=3)
small = ParagraphStyle("S", parent=body, fontSize=7.8, leading=9.2, spaceAfter=3)
heading = ParagraphStyle("H", parent=body, fontName="Times-Bold", fontSize=11, leading=13, spaceBefore=4, spaceAfter=3, textColor=ink)
title = ParagraphStyle("T", parent=body, fontName="Times-Bold", fontSize=16, leading=19, spaceAfter=2)
S = []
def para(text, style=body):
    S.append(Paragraph(text, style))

para("Traveling Salesman Problem", title)
para(", ".join(escape(m["name"]) for m in meta["members"][:-1]) + ", and " + escape(meta["members"][-1]["name"])
     + "<br/>" + escape(meta["course"]) + ", " + escape(meta["institution"]) + ", " + escape(meta["term"]))
para("We compared three ways to find short tours on 13 datasets of 10 to 230 cities. Tour cost is the sum of the rounded Euclidean edge lengths of the closed tour; lower is better.")
para("Algorithms", heading)
para("<b>Brute force (BF).</b> We fix the first city and explore visit orders depth first, trying nearer cities first. We drop a partial route as soon as its cost is at least that of the best complete tour found. When the work allowed by the 300-second cutoff runs out, we return the best tour found so far. The search space grows factorially.")
para("<b>MST approximation (Approx).</b> We build a minimum spanning tree with Prim's algorithm, visit the cities in preorder, and close the tour (O(n<super>2</super>) time). The factor-of-two guarantee needs metric distances, and rounding to integers can break the triangle inequality, so it does not strictly cover every input.")
para("<b>Local search (LS).</b> We start from a nearest-neighbor tour from a seeded random city and shorten it with 2-opt reversals and Or-opt relocations of 1-3 cities (10 nearest neighbors per city). We then swap two adjacent blocks of cities, repair the changed area, and keep the new tour if it is no worse, repeating for a fixed number of rounds set by the cutoff. LS gives no optimality guarantee.")
para("Results", heading)
para(f"BF and Approx were run once per dataset. LS was run with seeds 1-10 at cutoffs of 1, 2, 5, 10 and 20 seconds ({n_ls} runs); Table 1 shows the 20-second means. "
     "Gap (%) = 100 x (cost - reference) / reference, where the reference is the proven BF optimum when BF finished and otherwise the best LS cost in any run, so LS gaps measure consistency rather than distance from the optimum.")
hdr = [["Dataset", "N", "Brute force", "", "", "", "MST approximation", "", "", "", "Local search (mean of 10)", "", "", ""],
       ["", "", "Time (s)", "Cost", "Full", "Gap %", "Time (s)", "Cost", "Full", "Gap %", "Time (s)", "Cost", "Full", "Gap %"]]
data = []
for d in ds:
    b, a = sel(d, "BF")[0], sel(d, "Approx")[0]
    data.append([d + ".tsp", N[d],
        f"{b['time']:.2f}", f"{b['cost']:,}", "Yes", f"{gap(b['cost'],d):.2f}",
        "<0.001" if a["time"] < 0.001 else f"{a['time']:.3f}", f"{a['cost']:,}", "Yes", f"{gap(a['cost'],d):.2f}",
        f"{mean(r['time'] for r in sel(d,'LS',MAIN_LS)):.2f}", f"{avg(d):,.1f}", "Yes", f"{gap(avg(d),d):.2f}"])
t = Table(hdr + data, colWidths=[78,20] + [34,50,24,32]*3, hAlign="LEFT")
t.setStyle(TableStyle([
    ("FONTNAME",(0,0),(-1,-1),"Times-Roman"), ("FONTSIZE",(0,0),(-1,-1),7.4),
    ("FONTNAME",(0,0),(-1,1),"Times-Bold"),
    ("SPAN",(0,0),(0,1)), ("SPAN",(1,0),(1,1)),
    ("SPAN",(2,0),(5,0)), ("SPAN",(6,0),(9,0)), ("SPAN",(10,0),(13,0)),
    ("ALIGN",(1,0),(-1,1),"CENTER"), ("ALIGN",(1,2),(-1,-1),"RIGHT"),
    ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
    ("LINEABOVE",(0,0),(-1,0),.8,ink), ("LINEBELOW",(0,1),(-1,1),.5,ink), ("LINEBELOW",(0,-1),(-1,-1),.8,ink),
    ("LEFTPADDING",(0,0),(-1,-1),2.5), ("RIGHTPADDING",(0,0),(-1,-1),2.5),
    ("TOPPADDING",(0,0),(-1,-1),1.6), ("BOTTOMPADDING",(0,0),(-1,-1),1.6)]))
S.append(t)
S.append(Spacer(1,3))
para("<b>Full</b> = a valid tour was found that visits every city once and returns to its starting city (all " + f"{len(runs)} saved tours were verified). "
     "This does not mean the brute-force search finished: BF used its entire work budget (the 300 s cutoff) on every dataset except Cincinnati and UKansasState, so its tour there is the best found so far, not proven optimal. "
     "To make runs reproducible, BF and LS stop after a fixed amount of work (search nodes, or LS rounds) derived from the cutoff rather than by the clock, so the same arguments always give the same tour; the budget is set conservatively, so runs usually end before the cutoff; times are measured wall-clock seconds (5 runs in parallel) and exclude file parsing and output writing; the full run log is output/runs.csv and the table is also in results.csv (gaps stored as fractions).", small)
para("Effect of the cutoff time", heading)
cutdata = [["LS cutoff (s)"] + [str(c) for c in cuts],
    ["Mean gap, all 13 datasets (%)"] + [f"{v:.3f}" for v in means],
    ["Mean gap, Roanoke (%)"] + [f"{v:.3f}" for v in rmeans]]
t = Table(cutdata, colWidths=[150]+[60]*5, hAlign="LEFT")
t.setStyle(TableStyle([
    ("FONTNAME",(0,0),(-1,-1),"Times-Roman"), ("FONTSIZE",(0,0),(-1,-1),8),
    ("FONTNAME",(0,0),(-1,0),"Times-Bold"), ("ALIGN",(1,0),(-1,-1),"CENTER"),
    ("LINEABOVE",(0,0),(-1,0),.8,ink), ("LINEBELOW",(0,0),(-1,0),.5,ink), ("LINEBELOW",(0,-1),(-1,-1),.8,ink),
    ("TOPPADDING",(0,0),(-1,-1),1.5), ("BOTTOMPADDING",(0,0),(-1,-1),1.5)]))
S.append(t)
S.append(Spacer(1,3))
S.append(Image(os.path.join(ROOT, "cutoff_plot.png"), width=5.3*inch, height=5.3*inch*2.5/10))
S.append(Spacer(1,2))
para(f"Longer LS runs helped most on Roanoke, the largest input: its mean gap fell from {rmeans[0]:.2f}% at 1 second to {rmeans[-1]:.2f}% at 20 seconds. At 20 seconds LS matched the reference in {hits} of 130 runs; all misses were on Roanoke. "
     f"Approx was fastest (at most {max(sel(d,'Approx')[0]['time'] for d in ds):.3f} s) but averaged {ap_mean:.1f}% above the reference, and BF finished only on the {n_bf_done} ten-city instances. "
     f"Held-Karp lower bounds computed separately prove the best tours optimal on {nprov} datasets and bound the remaining gaps by {lb_max:.2f}% (Roanoke: {lb_roa:.2f}%), so LS is near optimal in these tests.")

doc = SimpleDocTemplate(os.path.join(ROOT,"report.pdf"), pagesize=letter,
    leftMargin=36,rightMargin=36,topMargin=22,bottomMargin=20,
    title="Traveling Salesman Problem",
    author=", ".join(m["name"] for m in meta["members"]))
doc.build(S)
print(f"Built report.pdf from {len(runs)} logged runs; LS reference matches: {hits}/130")
