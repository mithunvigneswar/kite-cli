"""Usage: python3 -I indicators.py <intraday_15m.json> <last_n_bars> [daily.json] [--ha] [--fut futures_15m.json]
Computes RSI(14, Wilder), Bollinger Bands(20, 2, population stdev), EMA(50),
and CPR (pivot, BC, TC) from the previous trading day's daily H/L/C.
"""
import json, math, sys

def load(path):
    return json.load(open(path))["candles"]

def rsi_wilder(p, n=14):
    out = [None] * len(p)
    if len(p) <= n:
        return out
    g = l = 0.0
    for i in range(1, n + 1):
        d = p[i] - p[i - 1]
        g += max(d, 0); l += max(-d, 0)
    ag, al = g / n, l / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(p)):
        d = p[i] - p[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out

def bbands(p, n=20, k=2.0):
    mid, up, lo = [None] * len(p), [None] * len(p), [None] * len(p)
    for i in range(n - 1, len(p)):
        w = p[i - n + 1 : i + 1]
        m = sum(w) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in w) / n)
        mid[i], up[i], lo[i] = m, m + k * sd, m - k * sd
    return mid, up, lo

def ema(p, n=50):
    out = [None] * len(p)
    if len(p) < n:
        return out
    a = 2 / (n + 1)
    e = sum(p[:n]) / n
    out[n - 1] = e
    for i in range(n, len(p)):
        e = a * p[i] + (1 - a) * e
        out[i] = e
    return out

def cpr(h, l, c):
    piv = (h + l + c) / 3
    bc = (h + l) / 2
    tc = 2 * piv - bc
    return tc, piv, bc

def cpr_for_bars(intraday, daily):
    """CPR for each intraday bar, from the last completed daily candle before its date."""
    days = [(d[0][:10], d[2], d[3], d[4]) for d in daily]  # date, high, low, close
    result = []
    for bar in intraday:
        day = bar[0][:10]
        prev = [d for d in days if d[0] < day]
        if not prev:
            result.append((None, None, None)); continue
        _, h, l, c = prev[-1]
        result.append(cpr(h, l, c))
    return result

def heikin_ashi(candles):
    """candles: list of [time, o, h, l, c, v]. Returns list of (time, ho, hh, hl, hc)."""
    out = []
    prev_ho = prev_hc = None
    for t, o, h, l, c, *_ in candles:
        hc = (o + h + l + c) / 4
        ho = (o + c) / 2 if prev_ho is None else (prev_ho + prev_hc) / 2
        hh = max(h, ho, hc)
        hl = min(l, ho, hc)
        out.append((t, ho, hh, hl, hc))
        prev_ho, prev_hc = ho, hc
    return out

def volume_table(fut_candles):
    """Map bar time -> (volume, 20-bar average) from futures candles (index has no volume)."""
    vols = [c[5] for c in fut_candles]
    out = {}
    for i, c in enumerate(fut_candles):
        w = vols[max(0, i - 19): i + 1]
        out[c[0][:16]] = (c[5], sum(w) / len(w))
    return out

def pe_entry_signal(ha, vol_map):
    """Last HA bar is green, the 2 bars before it were red, its lower wick is ~0
    (pure upward wick), and its volume is above the 20-bar average."""
    if len(ha) < 3:
        return "no data"
    (_, o1, _, _, c1), (_, o2, _, _, c2), (t, o, h, l, c) = ha[-3], ha[-2], ha[-1]
    reds_before = c1 < o1 and c2 < o2
    green = c > o
    pure_upper = (o - l) <= 0.5          # no lower wick
    v = vol_map.get(t[:16])
    vol_ok = v is not None and v[0] > v[1]
    if reds_before and green and pure_upper and vol_ok:
        return "PE WATCH: HA red-red then green, no lower wick, volume above 20-bar avg"
    return "none"

def main():
    use_ha = '--ha' in sys.argv
    fut_path = None
    argv = []
    skip = False
    for i, a in enumerate(sys.argv):
        if skip: skip = False; continue
        if a == '--ha': continue
        if a == '--fut': fut_path = sys.argv[i + 1]; skip = True; continue
        argv.append(a)
    intraday = load(argv[1])
    n_show = int(argv[2]) if len(argv) > 2 else 14
    daily = load(argv[3]) if len(argv) > 3 else None

    if use_ha:
        ha = heikin_ashi(intraday)
        vol_map = volume_table(load(fut_path)) if fut_path else {}
        print(f"{'TIME':<17}{'HA_OPEN':>11}{'HA_HIGH':>11}{'HA_LOW':>11}{'HA_CLOSE':>11}{'FUT_VOL':>11}{'VOL_AVG20':>11}")
        for t, ho, hh, hl, hc in ha[-n_show:]:
            v = vol_map.get(t[:16])
            vs = f"{v[0]:>11,.0f}{v[1]:>11,.0f}" if v else f"{'-':>11}{'-':>11}"
            print(f"{t[:16].replace('T', ' '):<17}{ho:>11.2f}{hh:>11.2f}{hl:>11.2f}{hc:>11.2f}{vs}")
        print("SIGNAL:", pe_entry_signal(ha, vol_map))
        return

    closes = [c[4] for c in intraday]
    times = [c[0][:16].replace("T", " ") for c in intraday]
    rsi = rsi_wilder(closes, 14)
    mid, up, lo = bbands(closes, 20, 2.0)
    e50 = ema(closes, 50)
    cp = cpr_for_bars(intraday, daily) if daily else [(None,) * 3] * len(closes)

    f = lambda v, w, p=2: f"{v:>{w}.{p}f}" if v is not None else f"{'-':>{w}}"
    print(f"{'TIME':<17}{'CLOSE':>10}{'RSI14':>8}{'BB_UP':>11}{'BB_MID':>11}{'BB_LO':>11}{'EMA50':>11}{'TC':>11}{'PIVOT':>11}{'BC':>11}")
    start = max(0, len(closes) - n_show)
    for i in range(start, len(closes)):
        tc, piv, bc = cp[i]
        print(f"{times[i]:<17}{closes[i]:>10.2f}{f(rsi[i],8)}{f(up[i],11)}{f(mid[i],11)}{f(lo[i],11)}{f(e50[i],11)}{f(tc,11)}{f(piv,11)}{f(bc,11)}")

if __name__ == "__main__":
    main()
