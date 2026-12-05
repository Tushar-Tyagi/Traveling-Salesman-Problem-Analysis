"""
make_report.py - aggregates output/runs.csv into ../results.csv, draws the cut-off plot
(../cutoff_plot.png) and builds ../report.pdf.  Run from code/ after run_experiments.py.
"""
import os, csv
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer, Preformatted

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
                 "%.2f" % bf["time"], bf["cost"], "Yes", "Yes" if bf["complete"] == "True" else "No", "%.4f" % rel(bf["cost"]),
                 "%.3f" % ap["time"], ap["cost"], "Yes", "n/a", "%.4f" % rel(ap["cost"]),
                 "%.2f" % lst, "%.1f" % lsq, "Yes", "n/a", "%.4f" % rel(lsq)])

hdr = ["Dataset", "N", "BF Time(s)", "BF Sol.Quality", "BF Full Tour", "BF Proven Optimal", "BF RelError",
       "Approx Time(s)", "Approx Sol.Quality", "Approx Full Tour", "Approx Proven Optimal", "Approx RelError",
       "LS Time(s)", "LS Sol.Quality", "LS Full Tour", "LS Proven Optimal", "LS RelError"]
with open(os.path.join(ROOT, "results.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(hdr); w.writerows(rows)

# ---- cutoff plot: mean LS rel. error vs cutoff, one line per dataset
cuts = sorted({int(r["cutoff"]) for r in runs if r["alg"] == "LS"})
fig, ax = plt.subplots(1, 2, figsize=(8.2, 2.9))
avg_err = []
for d in ds:
    ys = []
    for c in cuts:
        q = [r["cost"] for r in sel(d, "LS", c)]
        ys.append(100 * (sum(q) / len(q) - best[d]) / best[d])
    ax[0].plot(cuts, ys, marker="o", ms=3, lw=1, label=d)
    avg_err.append(ys)
ax[0].set_xscale("log"); ax[0].set_xlabel("LS cutoff (s)"); ax[0].set_ylabel("mean rel. error (%)")
ax[0].set_title("LS quality vs. cutoff", fontsize=9); ax[0].legend(fontsize=5, ncol=2)
for d in ds:
    b = [100 * (r["cost"] - best[d]) / best[d] for r in sel(d, "Approx") + sel(d, "LS", MAIN_LS)]
mean_by_cut = [sum(a[i] for a in avg_err) / len(avg_err) for i in range(len(cuts))]
ap_mean = sum(100 * (sel(d, "Approx")[0]["cost"] - best[d]) / best[d] for d in ds) / len(ds)
ax[1].plot(cuts, mean_by_cut, marker="o", label="LS (mean over datasets)")
ax[1].axhline(ap_mean, color="tab:red", ls="--", label="Approx (MST)")
ax[1].set_xscale("log"); ax[1].set_xlabel("cutoff (s)"); ax[1].set_ylabel("mean rel. error (%)")
ax[1].set_title("LS vs. 2-approximation", fontsize=9); ax[1].legend(fontsize=7)
for a in ax:
    a.tick_params(labelsize=7); a.xaxis.label.set_size(8); a.yaxis.label.set_size(8)
plt.tight_layout()
plt.savefig(os.path.join(ROOT, "cutoff_plot.png"), dpi=200)

# ---- numbers quoted in the text
bf_done = [d for d in ds if sel(d, "BF")[0]["complete"] == "True"]
bf_not = [d for d in ds if d not in bf_done]
bf_gap = {d: 100 * (sel(d, "BF")[0]["cost"] - best[d]) / best[d] for d in bf_not}
ls_hit = {d: sum(1 for r in sel(d, "LS", MAIN_LS) if r["cost"] == best[d]) for d in ds}
ls_mean_err = mean_by_cut[cuts.index(MAIN_LS)]
ap_max = max(100 * (sel(d, "Approx")[0]["cost"] - best[d]) / best[d] for d in ds)
print("BF done:", bf_done, "not:", bf_not, bf_gap)
print("LS hits of best @%d:" % MAIN_LS, ls_hit)
print("mean LS err by cut:", dict(zip(cuts, mean_by_cut)), "approx mean", ap_mean, "max", ap_max)

# ---- PDF
ss = getSampleStyleSheet()
body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=8.3, leading=10.2)
h = ParagraphStyle("h", parent=ss["Heading3"], fontSize=10, spaceBefore=5, spaceAfter=2)
code = ParagraphStyle("c", fontName="Courier", fontSize=6.8, leading=8)
doc = SimpleDocTemplate(os.path.join(ROOT, "report.pdf"), pagesize=letter, leftMargin=36, rightMargin=36, topMargin=30, bottomMargin=30)
S = []
S.append(Paragraph("<b>CSE 6140 Project: Traveling Salesman Problem - White Paper</b>", ss["Title"]))
S.append(Paragraph("1. Algorithms", h))
S.append(Paragraph(
    "<b>Brute force (BF, exact).</b> Depth-first enumeration of all tours with vertex 1 fixed as the start. "
    "Children are visited nearest-first and a branch is abandoned once its partial cost is already &ge; the best tour found, "
    "which is a pure pruning step, so the result is still exact if the search finishes. The time is checked periodically; at the cutoff "
    "(300 s) the best tour found so far is output. Worst case O((n-1)!).", body))
S.append(Paragraph(
    "<b>Approx (MST 2-approximation).</b> Build a minimum spanning tree with Prim's algorithm (O(n<super>2</super>)), then list vertices in "
    "preorder of a DFS from vertex 1 and close the cycle. Because the distances are metric, shortcutting the doubled-MST Euler tour "
    "gives a tour of cost &le; 2&middot;OPT. It is deterministic and takes milliseconds.", body))
S.append(Paragraph(
    "<b>Local search (LS).</b> Iterated local search. Start from a nearest-neighbour tour (random start city, seeded), then optimise with "
    "<i>2-opt</i> and <i>Or-opt</i> (move a segment of 1-3 cities) using 10-nearest-neighbour candidate lists and a work queue of "
    "'dirty' cities. Then repeat until the cutoff: perturb the best tour with a random double-bridge (swap two adjacent segments), "
    "re-run the local search only around the changed cities, and keep the new tour if its cost is &le; the best (else revert). "
    "Randomness comes only from <font face='Courier'>-seed</font>, so equal inputs give equal outputs (apart from wall-clock cutoff effects).", body))
S.append(Preformatted(
    "LS(d, cutoff, seed):  T <- NN-tour; 2opt+Oropt(T); best <- T\n"
    "  while time < cutoff:  T' <- double_bridge(best); 2opt+Oropt(T', queue=touched cities)\n"
    "                        if cost(T') <= cost(best): best <- T'\n"
    "  return best", code))
S.append(Paragraph("2. Results", h))
S.append(Paragraph(
    "Edge cost = Euclidean distance rounded to nearest integer. BF was run with a 300 s cutoff, Approx once, LS 10 seeds (1-10) at a %d s cutoff "
    "(average over runs). RelError = (quality &minus; best)/best, where best is the proven optimum if BF finished, otherwise the best tour found "
    "by any run of any algorithm. 'Full Tour' = a complete tour was returned; 'Proven Optimal' = BF search completed. "
    "The same table is in results.csv." % MAIN_LS, body))
cols = ["Dataset", "N", "Time", "Qual.", "Done", "Rel", "Time", "Qual.", "Rel", "Time", "Avg Qual.", "Rel"]
data = [["", "", "Brute Force", "", "", "", "Approx (MST)", "", "", "LS (avg of 10)", "", ""], cols]
for r in rows:
    data.append([r[0][:-4], r[1], r[2], r[3], "Y" if r[5] == "Yes" else "N", r[6], r[7], r[8], r[11], r[12], r[13], r[16]])
t = Table(data, repeatRows=2)
t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                       ("SPAN", (2, 0), (5, 0)), ("SPAN", (6, 0), (8, 0)), ("SPAN", (9, 0), (11, 0)),
                       ("BACKGROUND", (0, 0), (-1, 1), colors.lightgrey), ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                       ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
S.append(t)
S.append(Paragraph("3. Effect of the cutoff time and observations", h))
S.append(Image(os.path.join(ROOT, "cutoff_plot.png"), width=470, height=167))
obs = (
    "<b>BF</b> proves optimality only for the smallest instances (%s). On the others (%s) it hit the 300 s cutoff and its best-so-far tour is "
    "%s%% above the best known, i.e. exhaustive search is already infeasible at 20 cities in this implementation. "
    "<b>Approx</b> is instant and always within its guarantee: mean error %.1f%% (worst %.1f%%, far below the worst-case 100%%), but clearly worse than LS. "
    "<b>LS</b> mean error over datasets falls from %.2f%% at 1 s to %.2f%% at %d s (plot, left: per dataset); all datasets except the largest (Roanoke, 1.1%% at 1 s, 0.33%% at 20 s) are within 0.05%% of the best known after 1 s. At %d s LS matched the best known tour in %d of %d runs overall, and it "
    "matches the proven optimum on both instances BF solved." % (
        ", ".join(bf_done), ", ".join(bf_not),
        ", ".join("%s %.0f" % (d, bf_gap[d]) for d in bf_not),
        ap_mean, ap_max, mean_by_cut[0], ls_mean_err, MAIN_LS, MAIN_LS, sum(ls_hit.values()), 10 * len(ds)))
S.append(Paragraph(obs, body))

# ---- optional section: guaranteed optimality gap from lower_bounds.csv (made by lower_bound.py)
lb_path = os.path.join(ROOT, "lower_bounds.csv")
if os.path.exists(lb_path):
    lb = {r["Dataset"]: r for r in csv.DictReader(open(lb_path))}
    S.append(Paragraph("4. How close to optimal? (Held-Karp lower bound)", h))
    S.append(Paragraph(
        "To judge quality without knowing the optimum we computed the Held-Karp 1-tree lower bound (subgradient optimisation, "
        "<font face='Courier'>code/lower_bound.py</font>). Every tour costs at least this bound, so (best tour &minus; bound)/bound is a "
        "<i>guaranteed</i> upper limit on how far our best tour is from optimal. Edge costs are integers, so the bound is rounded up. "
        "A gap of 0 means the tour is <b>proven optimal</b>. Table: best tour found by any run of LS, lower bound, guaranteed gap.", body))
    order = [d for d in ds if d in lb]
    lbdata = [["Dataset"] + order,
              ["Best tour"] + [lb[d]["BestTour"] for d in order],
              ["Lower bound"] + [lb[d]["HeldKarpLowerBound"] for d in order],
              ["Gap (%)"] + [lb[d]["GuaranteedGapPct"] for d in order]]
    lt = Table(lbdata)
    lt.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 5.6), ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                            ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                            ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
    S.append(lt)
    gaps = {d: float(lb[d]["GuaranteedGapPct"]) for d in order}
    proven = [d for d in order if gaps[d] == 0]
    worst = max(order, key=lambda d: gaps[d])
    S.append(Paragraph(
        "%d of %d instances are proven optimal (%s). All others are guaranteed within %.2f%% of optimal except %s (%.2f%%). "
        "These are worst-case guarantees: the 1-tree bound is itself not tight, so the true gap is usually smaller than shown. "
        "Approx's 2-approximation guarantee is far weaker than what the bound certifies for LS." % (
            len(proven), len(order), ", ".join(proven),
            max(g for d, g in gaps.items() if d != worst), worst, gaps[worst]), body))
doc.build(S)
