"""Rule backtest across all 29 Dec NIFTY CE/PE strikes, portfolio-level (one trade at a time).

Signal (per strike, HA recomputed each session from 09:15):
  - signal candle closed HA green, prior two closed HA red, option volume > 20-bar average,
    option close inside 20-40 premium band, time 09:45-15:15.
  - OTM filter at the signal time: CE strike >= spot + 200, PE strike <= spot - 200 (index close of that candle).
  - confirmation: next candle HA green; entry at its close.
Selection when several strikes signal at the same candle: the one whose premium is closest to 30.
Exit (percent of entry): stop -25%, target +25%. Trail: after each closed HA green candle the stop
  rises to that candle's low if higher (never lowered). Same-candle stop and target: stop first.
  Session end: exit at the 15:15 close. One position at a time across all strikes.
Usage: python3 -I backtest_rules.py
"""
import json, importlib.util, os, datetime
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("es", os.path.join(HERE, "entry_scan.py"))
es = importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT, OTM, TP, SLP = 65, 200.0, 0.25, 0.25

strikes = json.load(open("all_strikes_15m.json"))
idx = json.load(open("idx_full.json"))["candles"]
spot = {r[0][:16]: r[4] for r in idx}

def sessions(candles):
    d = defaultdict(list)
    for r in candles: d[r[0][:10]].append(r)
    return d

cands = []   # (time_key, premium, sym, type, strike, day, entry_idx, rows_for_day, h_for_day)
per_strike_day = {}
for sym, info in strikes.items():
    for day, rows in sessions(info["candles"]).items():
        h = es.heikin(rows); v = [r[5] for r in rows]
        per_strike_day[(sym, day)] = (rows, h)
        for i in range(2, len(rows) - 1):
            t = rows[i][0][11:16]
            if not ("09:45" <= t <= "15:15"): continue
            g = lambda k: h[k]["c"] > h[k]["o"]
            if not (g(i) and not g(i-1) and not g(i-2)): continue
            if not (20.0 <= rows[i][4] <= 40.0): continue
            avg = sum(v[max(0, i-19):i+1]) / len(v[max(0, i-19):i+1])
            if not v[i] > avg: continue
            if not g(i+1): continue
            sp = spot.get(rows[i][0][:16])
            if sp is None: continue
            k = info["strike"]
            if info["type"] == "CE" and not (k >= sp + OTM): continue
            if info["type"] == "PE" and not (k <= sp - OTM): continue
            cands.append((rows[i][0][:16], abs(rows[i][4] - 30.0), sym, info["type"], k, day, i + 1))

# one candidate per timestamp: closest premium to 30
best = {}
for c in cands:
    if c[0] not in best or c[1] < best[c[0]][1]: best[c[0]] = c
chosen = sorted(best.values(), key=lambda c: c[0])

def rows_time_after_cutoff(strikes, sym, day, e):
    rows, _ = per_strike_day[(sym, day)]
    return rows[e][0][11:16] > "15:15"


trades = []; busy_until = ""   # timestamp string of the last exit
for tkey, _, sym, typ, k, day, e in chosen:
    if tkey <= busy_until: continue
    if rows_time_after_cutoff(strikes, sym, day, e): continue
    rows, h = per_strike_day[(sym, day)]
    entry = rows[e][4]; stop = entry * (1 - SLP); target = entry * (1 + TP)
    reason, exit_px, exit_j = "EOD", rows[-1][4], len(rows) - 1
    for j in range(e + 1, len(rows)):
        if rows[j][3] <= stop: reason, exit_px, exit_j = "SL", stop, j; break
        if rows[j][2] >= target: reason, exit_px, exit_j = "TARGET", target, j; break
        if h[j]["c"] > h[j]["o"]: stop = max(stop, rows[j][3])
    pnl = (exit_px - entry) * LOT
    trades.append((day, rows[e][0][11:16], sym, typ, k, round(entry, 2), rows[exit_j][0][11:16],
                   round(exit_px, 2), reason, round(pnl, 0)))
    busy_until = rows[exit_j][0][:16]

wins = [t for t in trades if t[8] == "TARGET"]; losses = [t for t in trades if t[8] == "SL"]; eods = [t for t in trades if t[8] == "EOD"]
print(f"trades {len(trades)} | TARGET {len(wins)} | SL {len(losses)} | EOD {len(eods)}")
decided = len(wins) + len(losses)
print(f"win rate (TARGET / (TARGET+SL)) {len(wins)/max(1,decided):.0%} | net P&L {sum(t[9] for t in trades):+,.0f} on {LOT} lots")
print(f"avg win {sum(t[9] for t in wins)/max(1,len(wins)):+,.0f} | avg loss {sum(t[9] for t in losses)/max(1,len(losses)):+,.0f}")
for t in trades: print("  ", t)
