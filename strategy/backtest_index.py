"""Index-proxy backtest of the 15m Heikin Ashi entry framework.

Long (CE side): closed HA green signal candle, prior two HA red, futures volume above 20-bar average,
  confirmation = next candle HA green; entry at its close.
Short (PE side): mirror image (red / prior two green / green-to-red confirmation).
Outcome in index points: win if the favourable move reaches TARGET before the adverse move reaches STOP.
Same-candle ties: adverse first. Timeout at the 15:15 candle close.
Usage: python3 -I backtest_index.py idx_<date>.json fut_<date>.json [...]
"""
import json, sys, importlib.util, os
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("es", os.path.join(HERE, "entry_scan.py"))
es = importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
TARGET, STOP = 25.0, 15.0

def session(idx_path, fut_path):
    idx = json.load(open(idx_path))["candles"]
    fut = json.load(open(fut_path))["candles"]
    fv = {r[0][11:16]: r[5] for r in fut}
    h = es.heikin(idx)
    fvol = [fv.get(r[0][11:16], 0) for r in idx]
    out = []
    for i in range(2, len(idx) - 1):
        t = idx[i][0][11:16]
        if not ("09:45" <= t <= "15:15"): continue
        if i < 5: continue
        avg = sum(fvol[max(0, i - 19):i + 1]) / len(fvol[max(0, i - 19):i + 1])
        if fvol[i] <= avg: continue
        g = lambda k: h[k]["c"] > h[k]["o"]
        for side, sig, prior, conf in [("LONG", g(i), (not g(i-1)) and (not g(i-2)), g(i+1)),
                                       ("SHORT", (not g(i)), g(i-1) and g(i-2), not g(i+1))]:
            if sig and prior and conf:
                out.append((side, i + 1))
    # resolve outcomes (one trade at a time within the session)
    res = []
    busy = -1
    last_i = len(idx) - 1
    for side, e in sorted(out, key=lambda x: x[1]):
        if e <= busy: continue
        entry = idx[e][4]
        result, exit_px, exit_t = "TIMEOUT", idx[-1][4], idx[-1][0][11:16]
        for j in range(e + 1, len(idx)):
            hi, lo = idx[j][2], idx[j][3]
            if side == "LONG":
                if lo <= entry - STOP: result, exit_px, exit_t = "LOSS", entry - STOP, idx[j][0][11:16]; break
                if hi >= entry + TARGET: result, exit_px, exit_t = "WIN", entry + TARGET, idx[j][0][11:16]; break
            else:
                if hi >= entry + STOP: result, exit_px, exit_t = "LOSS", entry + STOP, idx[j][0][11:16]; break
                if lo <= entry - TARGET: result, exit_px, exit_t = "WIN", entry - TARGET, idx[j][0][11:16]; break
        pts = (exit_px - entry) if side == "LONG" else (entry - exit_px)
        res.append((idx[e][0][11:16], side, round(entry, 2), exit_t, result, round(pts, 2)))
        busy = next((j for j in range(e, len(idx)) if idx[j][0][11:16] == exit_t), e)
    return res

if __name__ == "__main__":
    args = sys.argv[1:]
    pairs = list(zip(args[0::2], args[1::2]))
    total = {"WIN": 0, "LOSS": 0, "TIMEOUT": 0}; pts_total = 0.0
    for ip, fp in pairs:
        day = ip.replace("idx_", "").replace(".json", "")
        res = session(ip, fp)
        print(f"== {day}: {len(res)} trades")
        for r in res:
            print("  ", r)
            total[r[4]] += 1; pts_total += r[5]
    n = sum(total.values())
    print(f"TOTAL trades {n} | WIN {total['WIN']} LOSS {total['LOSS']} TIMEOUT {total['TIMEOUT']} | win rate (WIN/(WIN+LOSS)) {total['WIN']/max(1,total['WIN']+total['LOSS']):.0%} | net index pts {pts_total:+.1f}")
