"""Option-premium backtest of the 15m Heikin Ashi entry framework on one strike.

Entry (per session, HA recomputed each day from 09:15):
  - signal candle: closed HA green, prior two closed HA red, option volume > 20-bar average,
    close inside the 20-40 premium band, time 09:45-15:15.
  - confirmation: next candle is HA green; entry at its close. Lower wick on the confirmation is recorded.
Exit (user rules): stop = entry x 0.75, target = entry x 1.25.
  - Trail: after each closed HA green candle, stop = max(stop, that candle's low). Never lowered.
  - Same candle hit: stop first. Session end: exit at the 15:15 close.
  - One trade at a time per strike.
Usage: python3 -I backtest_option.py opt_<strike>.json
"""
import json, sys, importlib.util, os
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("es", os.path.join(HERE, "entry_scan.py"))
es = importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT = 65

def run(path, lo=20.0, hi=40.0):
    c = json.load(open(path))["candles"]
    days = defaultdict(list)
    for r in c: days[r[0][:10]].append(r)
    trades = []
    for day in sorted(days):
        rows = days[day]; h = es.heikin(rows); v = [r[5] for r in rows]
        busy = -1
        for i in range(2, len(rows) - 1):
            t = rows[i][0][11:16]
            if i <= busy or not ("09:45" <= t <= "15:15"): continue
            g = lambda k: h[k]["c"] > h[k]["o"]
            avg = sum(v[max(0, i-19):i+1]) / len(v[max(0, i-19):i+1])
            if not (g(i) and not g(i-1) and not g(i-2)): continue
            if not (lo <= rows[i][4] <= hi): continue
            if not v[i] > avg: continue
            if not g(i+1): continue
            e = i + 1
            entry = rows[e][4]; stop = entry * 0.75; target = entry * 1.25
            exit_px, reason, exit_idx = rows[-1][4], "EOD", len(rows) - 1
            for j in range(e + 1, len(rows)):
                if rows[j][3] <= stop:
                    exit_px, reason, exit_idx = stop, "SL", j; break
                if rows[j][2] >= target:
                    exit_px, reason, exit_idx = target, "TARGET", j; break
                if h[j]["c"] > h[j]["o"]:
                    stop = max(stop, rows[j][3])
            conf_wick = round(h[e]["o"] - h[e]["l"], 2)
            trades.append((day, t, rows[e][0][11:16], round(entry, 2), rows[exit_idx][0][11:16],
                           round(exit_px, 2), reason, round((exit_px - entry) * LOT, 0), conf_wick))
            busy = exit_idx
    return trades

if __name__ == "__main__":
    path = sys.argv[1]
    tr = run(path)
    wins = [t for t in tr if t[6] == "TARGET"]; sl = [t for t in tr if t[6] == "SL"]; eod = [t for t in tr if t[6] == "EOD"]
    print(f"{os.path.basename(path)}: {len(tr)} trades | TARGET {len(wins)} | SL {len(sl)} | EOD {len(eod)} | net P&L {sum(t[7] for t in tr):+,.0f} on {LOT} lots")
    for t in tr: print("  ", t)
