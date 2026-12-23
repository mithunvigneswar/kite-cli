"""Ablation with Bollinger Bands as the base condition.
HA: signal candle closed green, two prior closed red, confirmation (next candle) green; entry at confirmation close.
BB (option 15m, 20 close SMA, 2 sd; continuous series per strike):
  M = reclaim of the middle band: prior candle low at or below mid, signal candle closes above mid.
  L = lower-band recovery: prior candle closed below lower band or touched it, signal closes above mid.
  none = no BB condition.
Other filters: V volume above 20-bar avg, B premium 20-40, O 200-pt OTM, T time window 09:45-15:15.
Exits: +25% / -25% of entry, trailing stop to closed green candle lows, one position, 15:15 cutoff.
"""
import json, importlib.util, os, itertools, math
from collections import defaultdict
spec = importlib.util.spec_from_file_location("es", os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry_scan.py"))
es = importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT, OTM, TP, SLP = 65, 200.0, 0.25, 0.25
strikes = json.load(open("all_strikes_15m.json"))
spot = {r[0][:16]: r[4] for r in json.load(open("idx_full.json"))["candles"]}
data = {}
for sym, info in strikes.items():
    full = info["candles"]
    cl = [r[4] for r in full]
    bb = [None]*len(full)
    for i in range(19, len(full)):
        w = cl[i-19:i+1]; m = sum(w)/20; sd = math.sqrt(sum((x-m)**2 for x in w)/20)
        bb[i] = (m+2*sd, m, m-2*sd)
    d = defaultdict(list)
    for i, r in enumerate(full): d[r[0][:10]].append(i)
    for day, idxs in d.items():
        rows = [full[i] for i in idxs]
        bbs = [bb[i] for i in idxs]
        data[(sym, day)] = (rows, es.heikin(rows), info, bbs)

def signals(flags, bbmode):
    V, B, O, P, T = flags
    out = []
    for (sym, day), (rows, h, info, bbs) in data.items():
        v = [r[5] for r in rows]
        for i in range(2, len(rows) - 1):
            t = rows[i][0][11:16]
            g = lambda k: h[k]["c"] > h[k]["o"]
            if not (g(i) and g(i+1)): continue
            if P and not (not g(i-1) and not g(i-2)): continue
            if T and not ("09:45" <= t <= "15:15"): continue
            if B and not (20.0 <= rows[i][4] <= 40.0): continue
            if V:
                avg = sum(v[max(0,i-19):i+1]) / len(v[max(0,i-19):i+1])
                if not v[i] > avg: continue
            if O:
                sp = spot.get(rows[i][0][:16])
                if sp is None: continue
                k = info["strike"]
                if info["type"] == "CE" and not (k >= sp + OTM): continue
                if info["type"] == "PE" and not (k <= sp - OTM): continue
            if bbmode != "none":
                if bbs[i] is None or bbs[i-1] is None: continue
                up, mid, lo = bbs[i]; pup, pmid, plo = bbs[i-1]
                closes_above_mid = rows[i][4] > mid
                if not closes_above_mid: continue
                M = rows[i-1][3] <= pmid
                L = (rows[i-1][4] < plo) or (rows[i-1][3] <= plo)
                if bbmode == "M" and not M: continue
                if bbmode == "L" and not L: continue
                if bbmode == "M|L" and not (M or L): continue
            out.append((rows[i][0][:16], abs(rows[i][4] - 30.0), sym, day, i + 1))
    best = {}
    for c in out:
        if c[0] not in best or c[1] < best[c[0]][1]: best[c[0]] = c
    return sorted(best.values(), key=lambda c: c[0])

def simulate(chosen):
    trades = []; busy = ""
    for tkey, _, sym, day, e in chosen:
        if tkey <= busy: continue
        rows, h, _, _ = data[(sym, day)]
        if rows[e][0][11:16] > "15:15": continue
        entry = rows[e][4]; stop = entry*(1-SLP); target = entry*(1+TP)
        reason, px, j_exit = "EOD", rows[-1][4], len(rows)-1
        for j in range(e+1, len(rows)):
            if rows[j][3] <= stop: reason, px, j_exit = "SL", stop, j; break
            if rows[j][2] >= target: reason, px, j_exit = "TARGET", target, j; break
            if h[j]["c"] > h[j]["o"]: stop = max(stop, rows[j][3])
        trades.append((reason, (px-entry)*LOT))
        busy = rows[j_exit][0][:16]
    return trades

names = "VBOPT"; res = []
for flags in itertools.product([False, True], repeat=5):
    for bbm in ["none", "M", "L", "M|L"]:
        tr = simulate(signals(flags, bbm))
        w = sum(1 for r,_ in tr if r=="TARGET"); l = sum(1 for r,_ in tr if r=="SL")
        label = "+".join(n for n,f in zip(names,flags) if f) or "none"
        res.append((w/max(1,w+l), len(tr), w, l, round(sum(p for _,p in tr)), f"{label} | BB={bbm}"))
res = [r for r in res if r[1] >= 5]
res.sort(key=lambda x: (-x[0], -x[1]))
print(f"{'conditions':<26}{'trades':>7}{'wins':>6}{'losses':>8}{'win%':>7}{'net P&L':>10}")
for wr, n, w, l, net, label in res[:20]:
    print(f"{label:<26}{n:>7}{w:>6}{l:>8}{wr*100:>6.0f}%{net:>+10}")
