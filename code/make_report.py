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

# ---- readable charts and three-page report, using the saved experiments
import json
from statistics import mean
from reportlab.platypus import PageBreak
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
fig, axes = plt.subplots(1, 2, figsize=(10, 3.1), layout="constrained")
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

ss = getSampleStyleSheet()
navy = colors.HexColor("#17344a")
teal = colors.HexColor("#136f83")
body = ParagraphStyle("ReportBody", fontName="Helvetica", fontSize=9, leading=11.5, spaceAfter=5)
small = ParagraphStyle("Small", parent=body, fontSize=8, leading=10, spaceAfter=5)
heading = ParagraphStyle("Section", parent=ss["Heading2"], fontSize=12, leading=15, textColor=navy, spaceBefore=9, spaceAfter=6)
title = ParagraphStyle("ReportTitle", parent=ss["Title"], fontSize=21, leading=24, alignment=0, textColor=navy, spaceAfter=6)
cell = ParagraphStyle("Cell", parent=small, fontSize=7.8, leading=9.5, spaceAfter=0)
S = []
def para(text, style=body):
    S.append(Paragraph(text, style))
def section(text):
    para(text, heading)
def table(data, widths, font=8):
    wrapped = [[Paragraph(str(v), cell) if isinstance(v, str) else v for v in row] for row in data]
    t = Table(wrapped, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3edf2")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7f9")]),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), font),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, 0), .6, teal)]))
    S.append(t)
    S.append(Spacer(1, 5))

para("Traveling Salesman Problem", title)
para("Comparing brute force, MST approximation, and local search", heading)
para(escape(meta["course"]) + " | " + escape(meta["course_title"]) + "<br/>" + escape(meta["institution"]) + " | " + escape(meta["term"]), small)
table([["<b>Team member</b>", "<b>GT email</b>"]] + [[escape(m["name"]), escape(m["email"])] for m in meta["members"]], [240, 288])
section("1. What we set out to do")
para("We compared three ways to find a short round trip that visits every city exactly once and returns to the start. We used 13 supplied datasets with 10 to 230 cities. Each edge cost is the Euclidean distance rounded to the nearest integer, as required by the project. Lower total tour cost means a better solution.")
para(f"<b>Main finding.</b> Local search produced the best observed tour on every dataset across the saved experiments. At a 20-second cutoff, it matched that reference in {hits} of 130 runs. Brute force finished only on the two 10-city inputs. The MST method was much faster, but its tours averaged {ap_mean:.1f}% above the best observed cost.")
section("2. How the algorithms work")
para("<b>Brute force (BF).</b> Fix the first city and explore the possible visit orders. Try nearby cities first, and stop exploring a partial route when its cost already reaches the best complete tour found. This pruning preserves exactness because edge costs are nonnegative. If the search finishes, the answer is optimal; otherwise, return the best complete tour found by the 300-second cutoff. The number of possible orders grows factorially.")
para("<b>MST approximation (Approx).</b> Use Prim's algorithm to build a minimum spanning tree: the cheapest set of edges connecting all cities without a cycle. Visit the tree in preorder, include each city once, and return to the start. This deterministic method takes O(n<super>2</super>) time. For metric distances, its tour is at most twice optimal: an MST costs no more than an optimal tour, doubling the tree permits a closed walk, and shortcutting cannot increase cost.")
para("<b>Local search (LS).</b> Begin at a seeded random city and repeatedly visit the nearest unvisited city. Improve this tour with 2-opt (reconnect two edges by reversing a section) and Or-opt (relocate a block of one to three cities). Restrict candidate moves to nearby cities and revisit cities affected by changes. Then randomly swap two adjacent blocks of the best tour, improve the changed area, and keep the result if it is no worse. Repeat until the time limit. This heuristic aims for short tours but does not prove optimality.")
para("<b>Implementation detail.</b> The block swap is a perturbation, not a standard four-edge double-bridge move. Also, rounding distances can break the triangle inequality: this occurs in 9 of the 13 inputs. The standard metric 2-approximation proof therefore does not directly apply to every rounded instance. The lower bounds on page 3 separately confirm that all saved Approx tours are within twice optimal.", small)

S.append(PageBreak())
section("3. Results: tour quality and running time")
para("We ran BF once per dataset with a 300-second limit, Approx once, and LS with seeds 1-10 at each of 1, 2, 5, 10, and 20 seconds: 676 logged runs in total. Tables 1 and 2 report the 20-second LS averages. All corresponding saved solutions are full tours; we checked their vertex lists and recomputed their costs.")
para("<b>Reading the tables.</b> Gap (%) = 100 x (tour cost - reference) / reference. The reference is the BF optimum when its search finishes; otherwise it is the best cost in the logged experiments. A zero gap means a match to this reference, not necessarily a proof of optimality. Costs are rounded coordinate-distance units, not miles or kilometers. The CSV stores gaps as fractions (0.10 means 10%).", small)
para("<b>Table 1. Tour cost and percentage gap to the reference</b>", small)
quality = [["Dataset (cities)", "BF cost", "Gap %", "Approx cost", "Gap %", "LS mean cost", "Gap %"]]
for d in ds:
    b, a = sel(d, "BF")[0], sel(d, "Approx")[0]
    quality.append([f"{d} ({N[d]})", f"{b['cost']:,}", f"{gap(b['cost'],d):.2f}", f"{a['cost']:,}", f"{gap(a['cost'],d):.2f}", f"{avg(d):,.1f}", f"{gap(avg(d),d):.2f}"])
table(quality, [112, 78, 40, 78, 40, 90, 40])
para("<b>Table 2. Recorded algorithm time and completion status</b>", small)
timing = [["Dataset", "BF seconds", "BF search finished?", "Approx seconds", "LS mean seconds"]]
for d in ds:
    b, a = sel(d, "BF")[0], sel(d, "Approx")[0]
    timing.append([d, f"{b['time']:.2f}", "Yes" if b["complete"] == "True" else "No", "<0.001*" if a["time"] == 0 else f"{a['time']:.3f}", f"{mean(r['time'] for r in sel(d,'LS',MAIN_LS)):.2f}"])
table(timing, [112, 85, 110, 110, 111])
para("*The log rounds time to three decimals; 0.000 is below reporting precision, not zero work. Timing excludes input parsing, the distance matrix, and output writing. The experiment runner allows 14 concurrent solver processes, so these are wall-clock measurements under possible contention. Machine specifications and Python version were not saved with the original runs. BF checks time periodically; LS checks between improvement rounds, so cutoffs are approximate.", small)

S.append(PageBreak())
section("4. What changes when local search gets more time?")
S.append(Image(os.path.join(ROOT, "cutoff_plot.png"), width=528, height=164))
para("<b>Figure 1.</b> Each cutoff is a separate set of 10 seeded runs per dataset. Left: mean percentage gap, weighting each dataset equally. Right: Roanoke's mean and full range across seeds. The shaded area shows variability, not a confidence interval.", small)
para(f"The average gap fell from {means[0]:.3f}% at 1 second to {means[-1]:.3f}% at 20 seconds. Roanoke accounts for most of the remaining difference: its mean gap fell from {rmeans[0]:.2f}% to {rmeans[-1]:.2f}%. At 20 seconds, every run on the other 12 datasets matched the reference. Longer runs helped most on the largest input, but these separate wall-clock runs need not improve monotonically at every cutoff.")
section("5. How close are the best tours to optimal?")
para("A best observed tour is an upper bound on the unknown optimum. We also computed a Held-Karp 1-tree lower bound: a minimum tree on all but one city, plus two edges joining the remaining city, adjusted through vertex penalties. Every tour must cost at least this bound. Because tour costs are integers, the script rounds the bound upward with a small numerical tolerance.")
para("<b>Table 3.</b> Best saved tour U, integer lower bound L, and gap ceiling 100 x (U - L) / L. These bounds concern the best tour, not the mean LS run. A zero gap certifies optimality under the numerical calculation used by the bound script.", small)
bounds = [["Dataset", "Best tour U", "Lower bound L", "Gap ceiling (%)"]]
for d in ds:
    r = lb[d]
    bounds.append([d, f"{int(r['BestTour']):,}", f"{int(r['HeldKarpLowerBound']):,}", f"{float(r['GuaranteedGapPct']):.3f}"])
table(bounds, [138, 130, 130, 130])
para("The bounds match the best tours for Cincinnati, UKansasState, Atlanta, Berlin, and NYC. For the remaining datasets, the maximum gap is 1.169%, except Roanoke at 3.137%. A positive gap leaves uncertainty: it may reflect a better tour still to be found, a loose lower bound, or both. The recorded Approx costs are also all at most twice these lower bounds, which independently establishes a factor-two bound for these particular tours.")
section("6. Conclusion and reproducibility")
para("Local search gave the strongest practical balance of time and tour quality in these experiments. MST approximation gave a quick baseline. Brute force was useful for checking the smallest cases, but it could not finish the larger searches within five minutes. A useful next step is to run benchmarks sequentially on a documented machine and study more seeds on Roanoke.")
para("<b>Project sources:</b> supplied project specification; code/tsp.py; code/run_experiments.py; output/runs.csv; lower_bounds.csv; code/lower_bound.py. From code/, run python make_report.py to rebuild this report, results.csv, and cutoff_plot.png from the saved data. Team details are editable in report_metadata.json. Wall-clock cutoffs mean that a seed alone does not ensure identical results.", small)

def footer(canvas, doc):
    canvas.setStrokeColor(colors.HexColor("#d3dce2"))
    canvas.line(42, 33, 570, 33)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(navy)
    canvas.drawString(42, 21, "CSE 6140 / CX 4140 | Traveling Salesman Problem")
    canvas.drawRightString(570, 21, str(doc.page))

doc = SimpleDocTemplate(os.path.join(ROOT, "report.pdf"), pagesize=letter,
    leftMargin=42, rightMargin=42, topMargin=30, bottomMargin=43,
    title="Traveling Salesman Problem: Algorithm Comparison", author=", ".join(m["name"] for m in meta["members"]))
doc.build(S, onFirstPage=footer, onLaterPages=footer)
print(f"Built report.pdf from {len(runs)} logged runs; LS reference matches: {hits}/130")
