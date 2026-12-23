"""Pullback entries on option 15m Bollinger Bands (20, 2), HA base.
Entry types (signal candle closed HA green, prior two HA red, confirmation HA green, entry at confirmation close):
  LB = lower-band touch and bounce: signal low at or below lower band, signal close above lower band.
       Target: middle band at entry.
  MB = middle-band touch and bounce: signal low at or below middle band, signal close above middle band.
       Target: upper band at entry.
  NONE = no band touch (plain +25% exit, baseline).
Stop -25% of entry; trail to closed green candle lows; 15:15 cutoff; one position at a time.
Optional filters: V volume above 20-bar avg, B premium 20-40, O 200-pt OTM.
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
    full = info["candles"]; cl = [r[4] for r in full]
    bb = [None]*len(full)
    for i in range(19, len(full)):
        w = cl[i-19:i+1]; m = sum(w)/20; sd = math.sqrt(sum((x-m)**2 for x in w)/20)
        bb[i] = (m+2*sd, m, m-2*sd)
    d = defaultdict(list)
    for i, r in enumerate(full): d[r[0][:10]].append(i)
    for day, idxs in d.items():
        rows = [full[i] for i in idxs]; bbs = [bb[i] for i in idxs]
        data[(sym, day)] = (rows, es.heikin(rows), info, bbs)

def signals(entry_type, flags):
    V, B, O = flags
    out = []
    for (sym, day), (rows, h, info, bbs) in data.items():
        v = [r[5] for r in rows]
        for i in range(2, len(rows)-1):
            t = rows[i][0][11:16]
            g = lambda k: h[k]["c"] > h[k]["o"]
            if not (g(i) and g(i+1)): continue
            if not (not g(i-1) and not g(i-2)): continue
            if not ("09:45" <= t <= "15:15"): continue
            if bbs[i] is None: continue
            up, mid, lo = bbs[i]
            if entry_type == "LB":
                if not (rows[i][3] <= lo and rows[i][4] > lo): continue
                target_px = mid
            elif entry_type == "MB":
                if not (rows[i][3] <= mid and rows[i][4] > mid): continue
                target_px = up
            else:
                target_px = None
            if B and not (20.0 <= rows[i][4] <= 40.0): continue
            if V:
                avg = sum(v[max(0,i-19):i+1])/len(v[max(0,i-19):i+1])
                if not v[i] > avg: continue
            if O:
                sp = spot.get(rows[i][0][:16])
                if sp is None: continue
                k = info["strike"]
                if info["type"] == "CE" and not (k >= sp+OTM): continue
                if info["type"] == "PE" and not (k <= sp-OTM): continue
            out.append((rows[i][0][:16], abs(rows[i][4]-30.0), sym, day, i+1, target_px))
    best = {}
    for c in out:
        if c[0] not in best or c[1] < best[c[0]][1]: best[c[0]] = c
    return sorted(best.values(), key=lambda c: c[0])

def simulate(chosen):
    trades = []; busy = ""
    for tkey, _, sym, day, e, tgt_px in chosen:
        if tkey <= busy: continue
        rows, h, _, _ = data[(sym, day)]
        if rows[e][0][11:16] > "15:15": continue
        entry = rows[e][4]; stop = entry*(1-SLP)
        target = tgt_px if tgt_px is not None and tgt_px > entry else entry*(1+TP)
        reason, px, j_exit = "EOD", rows[-1][4], len(rows)-1
        for j in range(e+1, len(rows)):
            if rows[j][3] <= stop: reason, px, j_exit = "SL", stop, j; break
            if rows[j][2] >= target: reason, px, j_exit = "TARGET", target, j; break
            if h[j]["c"] > h[j]["o"]: stop = max(stop, rows[j][3])
        trades.append((reason, (px-entry)*LOT))
        busy = rows[j_exit][0][:16]
    return trades

print(f"{'entry':<8}{'filters':<10}{'trades':>7}{'wins':>6}{'losses':>8}{'win%':>7}{'net P&L':>10}")
for et in ["NONE", "LB", "MB"]:
    for flags in [(False,False,False),(True,False,False),(True,True,False),(True,True,True),(False,True,True)]:
        tr = simulate(signals(et, flags))
        w = sum(1 for r,_ in tr if r=="TARGET"); l = sum(1 for r,_ in tr if r=="SL")
        f = "".join(n for n,fl in zip("VBO",flags) if fl) or "-"
        print(f"{et:<8}{f:<10}{len(tr):>7}{w:>6}{l:>8}{(w/max(1,w+l))*100:>6.0f}%{sum(p for _,p in tr):>+10.0f}")
