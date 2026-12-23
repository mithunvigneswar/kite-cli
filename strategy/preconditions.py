"""Deterministic pre-condition checklist for the HA entry signal (option premium, 15m candles).

Pre-conditions (from the feature study, 2 Nov to 23 Dec, train 2–10 Dec / test 11–23 Dec):
  P1 time window: signal candle starts 11:00–13:30 (mid-session).
  P2 option RSI(14) on the signal candle below 40.
  P3 put side (PE).
  P4 option volume on the signal candle above its 20-bar average.
Signal: HA green signal candle, two prior closed HA candles red, next candle HA green (confirmation).
Set A = P1 + P2 (largest sample that held in both periods).
Set B = P1 + P3 + P4 (higher win rate in test, small sample).
Usage: python3 -I preconditions.py <option_15m_candles.json> <type CE|PE>
Reports the latest closed signal candle and which pre-conditions it meets.
"""
import json, sys, importlib.util, os
spec=importlib.util.spec_from_file_location("es",os.path.join(os.path.dirname(os.path.abspath(__file__)),"entry_scan.py")); es=importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
def rsi(cl,n=14):
    if len(cl)<=n: return None
    g=l=0
    for i in range(1,n+1):
        d=cl[i]-cl[i-1]; g+=max(d,0); l+=max(-d,0)
    ag,al=g/n,l/n
    for i in range(n+1,len(cl)):
        d=cl[i]-cl[i-1]; ag=(ag*(n-1)+max(d,0))/n; al=(al*(n-1)+max(-d,0))/n
    return 100-100/(1+ag/al) if al else 100
def check(path, side):
    c=json.load(open(path))["candles"]; h=es.heikin(c); v=[r[5] for r in c]; cl=[r[4] for r in c]
    g=lambda k: h[k]["c"]>h[k]["o"]
    found=None
    for k in range(2,len(c)-1):
        if g(k) and g(k+1) and not g(k-1) and not g(k-2):
            found=k
    if found is None: return "no HA signal in data"
    k=found; t=c[k][0][11:16]
    avg=sum(v[max(0,k-19):k+1])/len(v[max(0,k-19):k+1])
    r14=rsi(cl[:k+1])
    P1="11:00"<=t<="13:30"; P2=(r14 is not None and r14<40); P3=(side=="PE"); P4=v[k]>avg
    A=P1 and P2; B=P1 and P3 and P4
    lines=[f"signal candle {c[k][0][:10]} {t} | confirmation {c[k+1][0][11:16]} green: {g(k+1)}",
           f"P1 time 11:00-13:30: {'YES' if P1 else 'no'} ({t})",
           f"P2 option RSI14 below 40: {'YES' if P2 else 'no'} ({r14:.1f})" if r14 is not None else "P2 RSI n/a",
           f"P3 put side: {'YES' if P3 else 'no'}",
           f"P4 volume above 20-bar avg: {'YES' if P4 else 'no'} ({v[k]/avg:.2f}x)",
           f"Set A (P1+P2): {'MET' if A else 'not met'}",
           f"Set B (P1+P3+P4): {'MET' if B else 'not met'}"]
    return "\n".join(lines)
if __name__=="__main__":
    print(check(sys.argv[1], sys.argv[2]))
