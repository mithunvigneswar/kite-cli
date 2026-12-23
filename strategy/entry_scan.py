"""Entry scanner for the strike-picker band, CE and PE.

Tracks the middle CE and the middle PE of the picker band (middle = candidate whose
LTP is closest to the band midpoint). Applies the same confirmation rule to each
option's own candles:
  15m (confirmation): last 2 closed HA candles red, last closed HA candle green,
                      no lower wick on it, volume above its 20-bar average.
  5m  (early warning, NOT confirmed): last closed 5m HA green.
Read-only. Only kite CLI reads.
Usage: python3 -I entry_scan.py [--min 20] [--max 40] [--window 1000]
"""
import argparse, datetime, importlib.util, json, os, subprocess

KITE = os.path.expanduser("~/.local/bin/kite")
HERE = os.path.dirname(os.path.abspath(__file__))
INSTR = os.path.join(HERE, "nfo_all.json")

def load_picker():
    spec = importlib.util.spec_from_file_location("sp", os.path.join(HERE, "strike_picker.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def candles(token, interval):
    res = subprocess.run([KITE, "--json", "historical", "candles", "--instrument-token", str(token),
                          "--interval", interval, "--from", "2026-12-23 09:15:00",
                          "--to", "2026-12-23 15:30:00"], capture_output=True, text=True, check=True)
    return json.loads(res.stdout)["candles"]

def closed_only(rows, minutes, now):
    """Keep only bars that have finished: a bar starting at t is closed once now >= t + minutes."""
    out = []
    for r in rows:
        t = datetime.datetime.strptime(r[0], "%Y-%m-%dT%H:%M:%S%z")
        if now >= t + datetime.timedelta(minutes=minutes):
            out.append(r)
    return out

def heikin(rows):
    out, po, pc = [], None, None
    for r in rows:
        t, o, h, l, c, v = r[0], r[1], r[2], r[3], r[4], r[5]
        hc = (o + h + l + c) / 4
        ho = (o + c) / 2 if po is None else (po + pc) / 2
        out.append({"t": t[11:16], "o": ho, "h": max(h, ho, hc), "l": min(l, ho, hc),
                    "c": hc, "vol": v})
        po, pc = ho, hc
    return out

def classify(rows15, rows5):
    if len(rows15) < 3:
        return False, "not enough closed bars"
    h15 = heikin(rows15)
    last, p1, p2 = h15[-1], h15[-2], h15[-3]
    red2 = p1["c"] < p1["o"] and p2["c"] < p2["o"]
    green = last["c"] > last["o"]
    no_lower = (last["o"] - last["l"]) <= 0.5
    window = rows15[-20:]
    avg20 = sum(r[5] for r in window) / len(window)
    vol_ok = last["vol"] > avg20
    confirmed = red2 and green and vol_ok  # signal candle may have a lower wick
    txt = (f"15m {last['t']} {'GREEN' if green else 'RED'}, "
           f"prior 2 {'RED' if red2 else 'mixed'}, lower wick {'none' if no_lower else 'yes'}, "
           f"vol {last['vol']:,.0f} vs avg {avg20:,.0f} ({'above' if vol_ok else 'below'})")
    if rows5:
        h5 = heikin(rows5)[-1]
        e5 = "5m GREEN" if h5["c"] > h5["o"] else "5m RED"
    else:
        e5 = "5m n/a"
    return confirmed, txt + " | " + e5

def rsi14(closes):
    """Wilder RSI(14) on a list of closes; None if not enough data."""
    n = 14
    if len(closes) <= n:
        return None
    g = l = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        g += max(d, 0); l += max(-d, 0)
    ag, al = g / n, l / n
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
    return 100.0 if al == 0 else 100 - 100 / (1 + ag / al)

def candle_tag(c):
    col = "G" if c["c"] > c["o"] else "R"
    lw = (c["o"] - c["l"]) if col == "G" else (c["c"] - c["l"])
    return f"{col} wick {lw:.2f}"

def five_min_strip(rows_all, n_closed):
    """Last 3 closed 5m HA candles plus the forming one, as one string."""
    h = heikin(rows_all)
    closed = h[:n_closed]
    forming = h[n_closed:]
    last3 = closed[-3:]
    parts = [f"{c['t']} {candle_tag(c)}" for c in last3]
    parts += [f"{c['t']} {candle_tag(c)} (forming)" for c in forming[:1]]
    return " | ".join(parts)

def five_min_strong(rows5):
    """Discretionary early-entry flag: last 3 closed 5m HA candles all green with no lower wick."""
    if len(rows5) < 3:
        return False, "5m strong: n/a"
    h5 = heikin(rows5)[-3:]
    ok = all(c["c"] > c["o"] and (c["o"] - c["l"]) <= 0.5 for c in h5)
    times = ", ".join(c["t"] for c in h5)
    return ok, f"5m 3x green no-lower-wick ({times}): {'YES' if ok else 'no'}"

def forming_status(all_rows, closed_rows):
    """Status of the candle still forming (info only; never used for decisions)."""
    if len(all_rows) <= len(closed_rows):
        return "no forming candle"
    f = heikin(all_rows)[-1]
    colour = "GREEN" if f["c"] > f["o"] else "RED"
    return f"forming {f['t']} {colour} (close {f['c']:.2f}, vol so far {all_rows[-1][5]:,.0f})"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--min", type=float, default=20.0)
    p.add_argument("--max", type=float, default=40.0)
    p.add_argument("--window", type=float, default=1000.0)
    p.add_argument("--min-otm", type=float, default=200.0)
    a = p.parse_args()
    sp = load_picker()
    now = datetime.datetime.now().astimezone()
    recs = json.load(open(INSTR))
    recs = recs["records"] if isinstance(recs, dict) and "records" in recs else recs
    opts = [r for r in recs if r.get("name") == "NIFTY" and r.get("exchange") == "NFO"
            and r.get("instrument_type") in ("CE", "PE")]
    expiry = sp.pick_expiry({r["expiry"] for r in opts}, now.date())
    spot = list(sp.ltp(["NSE:NIFTY 50"]).values())[0]
    band = [r for r in opts if r["expiry"] == expiry and abs(r["strike"] - spot) <= a.window]
    band = [r for r in band if (r["instrument_type"] == "CE" and r["strike"] >= spot + a.min_otm) or (r["instrument_type"] == "PE" and r["strike"] <= spot - a.min_otm)]
    prices = sp.ltp([f"NFO:{r['tradingsymbol']}" for r in band])
    cands = []
    for r in band:
        px = prices.get(f"NFO:{r['tradingsymbol']}")
        if px is not None and a.min <= px <= a.max:
            cands.append({**r, "ltp": px})
    mid = (a.min + a.max) / 2
    tracked = []
    for side in ("CE", "PE"):
        pool = [c for c in cands if c["instrument_type"] == side]
        if pool:
            tracked.append(min(pool, key=lambda c: abs(c["ltp"] - mid)))
    hm = now.strftime("%H:%M")
    window = "new trades allowed" if "09:45" <= hm <= "15:15" else "outside trade window"
    print(f"# Entry scan {now:%H:%M} IST ({window}) | spot {spot:,.2f} | expiry {expiry} | band {a.min:g}-{a.max:g}")
    print("tracked (middle of band per side): " + (", ".join(t["tradingsymbol"] for t in tracked) or "none"))
    for c in tracked:
        all15 = candles(c["instrument_token"], "15minute")
        all5 = candles(c["instrument_token"], "5minute")
        r15 = closed_only(all15, 15, now)
        r5 = closed_only(all5, 5, now)
        ok, txt = classify(r15, r5)
        # Entry = closed 15m green signal AND the next 15m candle forming green (confirmation).
        fwd_green = False
        if len(all15) > len(r15):
            fh = heikin(all15)[-1]
            fwd_green = fh["c"] > fh["o"]
            fwd_clean = (fh["o"] - fh["l"]) <= 0.5  # preferred: confirmation candle with no lower wick
        # After 14:45 the forming confirmation candle must also be on volume pace.
        pace_txt, pace_ok = "", True
        if len(all15) > len(r15) and now.strftime("%H:%M") >= "14:45":
            f_row = all15[-1]
            t0 = datetime.datetime.strptime(f_row[0], "%Y-%m-%dT%H:%M:%S%z")
            elapsed = max((now - t0).total_seconds() / 60, 1.0)
            avg = sum(r[5] for r in r15[-20:]) / len(r15[-20:])
            pace = (f_row[5] / elapsed) * 15
            pace_ok = pace >= avg
            pace_txt = f" | pace {pace:,.0f} vs avg {avg:,.0f} ({'on pace' if pace_ok else 'below pace'})"
        clean_txt = " (preferred: no lower wick)" if fwd_green and fwd_clean else (" (lower wick on confirmation)" if fwd_green else "")
        if ok and fwd_green and pace_ok:
            flag = "ENTRY SIGNAL - 15m green close + next 15m forming green" + clean_txt + pace_txt
        elif ok and fwd_green and not pace_ok:
            flag = "15m green close + next 15m green, BUT volume pace below avg after 14:45 - no entry" + pace_txt
        elif ok:
            flag = "15m green close - waiting for next 15m to form green"
        else:
            flag = "no entry"
        r = rsi14([x[4] for x in r15])
        r_prev = rsi14([x[4] for x in r15[:-1]]) if len(r15) > 15 else None
        if r is not None and r_prev is not None:
            rtxt = f"RSI14 15m {r:.1f} (slope {r - r_prev:+.1f} vs prior candle)"
        else:
            rtxt = f"RSI14 15m {r:.1f}" if r is not None else "RSI14 n/a"
        strong, stxt = five_min_strong(r5)
        strip = five_min_strip(all5, len(r5))
        print(f"    5m last 3 closed + forming: {strip}")
        print(f"- {c['instrument_type']} {c['tradingsymbol']} LTP {c['ltp']:.2f} | {flag} | {rtxt} | {txt}")
        print(f"    {stxt}" + (" -> discretionary early-entry candidate (your call; default rule still 15m green)" if strong else ""))
        print(f"    info: 5m {forming_status(all5, r5)} | 15m {forming_status(all15, r15)}")
    idx5_all = candles(256265, "5minute")
    idx5_closed = closed_only(idx5_all, 5, now)
    print(f"index 5m last 3 closed + forming: {five_min_strip(idx5_all, len(idx5_closed))}")
    print("all band candidates (* = tracked):")
    for c in sorted(cands, key=lambda x: (x["instrument_type"], x["strike"])):
        mark = "*" if any(c["tradingsymbol"] == t["tradingsymbol"] for t in tracked) else " "
        print(f" {mark} {c['instrument_type']} {c['tradingsymbol']} {c['ltp']:.2f}")

if __name__ == "__main__":
    main()
