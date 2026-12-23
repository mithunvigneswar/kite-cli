"""Ablation of entry conditions on the rule backtest (all 29 Dec strikes, 2 Nov to 23 Dec).
Conditions: V volume > 20-bar avg, B premium 20-40 band, O 200-pt out-of-the-money,
P two red candles before the signal, T time window 09:45-15:15 (signal candle).
Confirmation (next candle green) is always required. Exits: +25% / -25% of entry, trailing, one position.
"""
import json, importlib.util, os, itertools
from collections import defaultdict
spec = importlib.util.spec_from_file_location("es", os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry_scan.py"))
es = importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT, OTM, TP, SLP = 65, 200.0, 0.25, 0.25
strikes = json.load(open("all_strikes_15m.json"))
spot = {r[0][:16]: r[4] for r in json.load(open("idx_full.json"))["candles"]}
data = {}
for sym, info in strikes.items():
    d = defaultdict(list)
    for r in info["candles"]: d[r[0][:10]].append(r)
    for day, rows in d.items():
        data[(sym, day)] = (rows, es.heikin(rows), info)

def signals(flags):
    V, B, O, P, T = flags
    out = []
    for (sym, day), (rows, h, info) in data.items():
        v = [r[5] for r in rows]
        for i in range(2, len(rows) - 1):
            t = rows[i][0][11:16]
            g = lambda k: h[k]["c"] > h[k]["o"]
            if not g(i+1): continue
            if not g(i): continue
            if P and not (not g(i-1) and not g(i-2)): continue
            if T and not ("09:45" <= t <= "15:15"): continue
            if B and not (20.0 <= rows[i][4] <= 40.0): continue
            if V:
                avg = sum(v[max(0, i-19):i+1]) / len(v[max(0, i-19):i+1])
                if not v[i] > avg: continue
            if O:
                sp = spot.get(rows[i][0][:16])
                if sp is None: continue
                k = info["strike"]
                if info["type"] == "CE" and not (k >= sp + OTM): continue
                if info["type"] == "PE" and not (k <= sp - OTM): continue
            out.append((rows[i][0][:16], abs(rows[i][4] - 30.0), sym, day, i + 1))
    best = {}
    for c in out:
        if c[0] not in best or c[1] < best[c[0]][1]: best[c[0]] = c
    return sorted(best.values(), key=lambda c: c[0])

def simulate(chosen):
    trades = []; busy = ""
    for tkey, _, sym, day, e in chosen:
        if tkey <= busy: continue
        rows, h, _ = data[(sym, day)]
        if rows[e][0][11:16] > "15:15": continue
        entry = rows[e][4]; stop = entry * (1 - SLP); target = entry * (1 + TP)
        reason, px, j_exit = "EOD", rows[-1][4], len(rows) - 1
        for j in range(e + 1, len(rows)):
            if rows[j][3] <= stop: reason, px, j_exit = "SL", stop, j; break
            if rows[j][2] >= target: reason, px, j_exit = "TARGET", target, j; break
            if h[j]["c"] > h[j]["o"]: stop = max(stop, rows[j][3])
        trades.append((reason, (px - entry) * LOT))
        busy = rows[j_exit][0][:16]
    return trades

names = "VBOPT"
results = []
for flags in itertools.product([False, True], repeat=5):
    tr = simulate(signals(flags))
    w = sum(1 for r, _ in tr if r == "TARGET"); l = sum(1 for r, _ in tr if r == "SL")
    net = sum(p for _, p in tr)
    label = "+".join(n for n, f in zip(names, flags) if f) or "none"
    results.append((w / max(1, w + l), len(tr), w, l, round(net), label))
results.sort(key=lambda x: (-x[0], -x[1]))
print(f"{'conditions':<14}{'trades':>7}{'wins':>6}{'losses':>8}{'win%':>7}{'net P&L':>10}")
for wr, n, w, l, net, label in results:
    print(f"{label:<14}{n:>7}{w:>6}{l:>8}{wr*100:>6.0f}%{net:>+10}")
