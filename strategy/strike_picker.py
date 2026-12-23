"""Pick NIFTY option strikes whose LTP falls within a price band.

Usage:
  python3 -I strike_picker.py [--min 20] [--max 40] [--type CE|PE|both]
                              [--window 1000] [--expiry YYYY-MM-DD]
                              [--instruments /tmp/kite-ind/nfo_all.json]

--window: only strikes within +/- this many points of spot (default 1000).
--expiry: defaults by rule: nearest listed expiry, rolled to the next one if today is in the same Mon-Sun week as that expiry.
--today: test the roll rule with another date.
--use-same-week: turn the roll off and keep the nearest listed expiry.
Read-only: it only reads instruments and quotes.
"""
import argparse, datetime, json, os, subprocess

KITE = os.path.expanduser("~/.local/bin/kite")

def ltp(symbols):
    """Return {symbol: last_price} using the kite CLI (JSON output)."""
    out = {}
    for i in range(0, len(symbols), 500):
        chunk = symbols[i:i + 500]
        res = subprocess.run([KITE, "--json", "market", "ltp", *chunk],
                             capture_output=True, text=True, check=True)
        data = json.loads(res.stdout)
        for sym, rec in data.items():
            out[sym] = rec.get("last_price")
    return out

def pick_expiry(expiries, today, use_same_week=False):
    """Nearest listed expiry on or after today. If that expiry falls in the same
    Mon-Sun week as today, roll to the next listed expiry (e.g. Mon 28 Dec rolls
    the 29 Dec expiry to 5 Jan)."""
    future = sorted(e for e in expiries if e >= today.isoformat())
    if not future:
        raise SystemExit("no future NIFTY expiries in the instrument file")
    nearest = datetime.date.fromisoformat(future[0])
    same_week = nearest.isocalendar()[:2] == today.isocalendar()[:2]
    if same_week and len(future) > 1 and not use_same_week:
        return future[1]
    return future[0]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--min", type=float, default=20.0)
    p.add_argument("--max", type=float, default=40.0)
    p.add_argument("--type", default="both", choices=["CE", "PE", "both"])
    p.add_argument("--window", type=float, default=1000.0)
    p.add_argument("--min-otm", type=float, default=200.0, help="Minimum points out of the money (CE above spot, PE below spot)")
    p.add_argument("--expiry")
    p.add_argument("--use-same-week", action="store_true",
                   help="Do not roll: keep the nearest listed expiry even if today is in its week")
    p.add_argument("--today", help="YYYY-MM-DD override for testing the roll rule")
    p.add_argument("--instruments", default="/tmp/kite-ind/nfo_all.json")
    a = p.parse_args()

    recs = json.load(open(a.instruments))
    recs = recs["records"] if isinstance(recs, dict) and "records" in recs else recs
    opts = [r for r in recs if r.get("name") == "NIFTY" and r.get("exchange") == "NFO"
            and r.get("instrument_type") in ("CE", "PE")]
    today = (datetime.date.fromisoformat(a.today) if a.today else datetime.date.today())
    expiry = a.expiry or pick_expiry({r["expiry"] for r in opts}, today, a.use_same_week)
    opts = [r for r in opts if r["expiry"] == expiry]
    if a.type != "both":
        opts = [r for r in opts if r["instrument_type"] == a.type]

    spot = ltp(["NSE:NIFTY 50"])
    spot_px = list(spot.values())[0]
    opts = [r for r in opts if abs(r["strike"] - spot_px) <= a.window]
    opts = [r for r in opts if (r["instrument_type"] == "CE" and r["strike"] >= spot_px + a.min_otm) or (r["instrument_type"] == "PE" and r["strike"] <= spot_px - a.min_otm)]

    prices = ltp([f"NFO:{r['tradingsymbol']}" for r in opts])
    rows = []
    for r in opts:
        px = prices.get(f"NFO:{r['tradingsymbol']}", prices.get(r["tradingsymbol"]))
        if px is None or not (a.min <= px <= a.max):
            continue
        rows.append((abs(r["strike"] - spot_px), r["tradingsymbol"], r["instrument_type"],
                     r["strike"], px, r["instrument_token"], r["lot_size"]))
    rows.sort()

    print(f"NIFTY spot {spot_px:,.2f} | expiry {expiry} | LTP {a.min:g}-{a.max:g} | window +/-{a.window:g}")
    print(f"{'SYMBOL':<22}{'TYPE':<6}{'STRIKE':>9}{'LTP':>9}{'DIST':>8}{'LOT':>6}{'TOKEN':>12}")
    for dist, sym, t, k, px, tok, lot in rows:
        print(f"{sym:<22}{t:<6}{k:>9,.0f}{px:>9.2f}{dist:>8.0f}{lot:>6}{tok:>12}")
    if not rows:
        print("No strikes in this band right now.")

if __name__ == "__main__":
    main()
