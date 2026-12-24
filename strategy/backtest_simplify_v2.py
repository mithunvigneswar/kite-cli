"""v2 (fixed): one signal per timestamp and strike; no overlapping trades.
Ablation of the full rule set. Win = profitable trade. Fixed stop (LRED), red exit at 5m open, band targets.
Components: P prior two 15m HA red, C confirmation candle green, V volume above 20-bar avg (signal candle),
T time window 09:45-15:15, E entry type: LB, MB, BRK, or ANY (union of the three).
Target: LB -> middle band; MB/BRK -> upper band (skip if not above entry).
Usage: python3 -I backtest_simplify.py
"""
import json, math, importlib.util, os, itertools
from collections import defaultdict
spec=importlib.util.spec_from_file_location("es",os.path.join(os.path.dirname(os.path.abspath(__file__)),"entry_scan.py")); es=importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT=65
s15=json.load(open("all_strikes_15m.json")); s5=json.load(open("all_strikes_5m.json"))
D15={}; D5={}
for sym,info in s15.items():
    full=info["candles"]; cl=[r[4] for r in full]; vol=[r[5] for r in full]
    B=[None]*len(full)
    for i in range(19,len(full)):
        w=cl[i-19:i+1]; m=sum(w)/20; sd=math.sqrt(sum((x-m)**2 for x in w)/20); B[i]=(m+2*sd,m,m-2*sd)
    d=defaultdict(list)
    for i,r in enumerate(full): d[r[0][:10]].append(i)
    for day,ids in d.items():
        rows=[full[i] for i in ids]; bbs=[B[i] for i in ids]; vv=[vol[i] for i in ids]
        D15[(sym,day)]=(rows,es.heikin(rows),bbs,vv)
for sym,info in s5.items():
    d=defaultdict(list)
    for r in info["candles"]: d[r[0][:10]].append(r)
    for day,rows in d.items(): D5[(sym,day)]=(rows,es.heikin(rows))
def sig_list(comps, etype):
    P,C,V,T=("P" in comps),("C" in comps),("V" in comps),("T" in comps)
    out=[]
    for (sym,day),(rows,h,bbs,vv) in D15.items():
        g=lambda k: h[k]["c"]>h[k]["o"]
        for i in range(2,len(rows)-1):
            t=rows[i][0][11:16]
            if not g(i): continue
            if C and not g(i+1): continue
            if not C and i+1>=len(rows): continue
            if P and (g(i-1) or g(i-2)): continue
            if T and not ("09:45"<=t<="15:15"): continue
            if bbs[i] is None or bbs[i-1] is None: continue
            up,mid,lo=bbs[i]; pup,pmid,plo=bbs[i-1]
            lo_b=rows[i][3]<=lo and rows[i][4]>lo
            mb=rows[i][3]<=mid and rows[i][4]>mid
            brk=rows[i-1][4]<=pmid and rows[i][4]>mid
            kind=None
            if lo_b and etype in ("LB","ANY"): kind="LB"
            elif mb and etype in ("MB","ANY"): kind="MB"
            elif brk and etype in ("BRK","ANY"): kind="BRK"
            if kind is None: continue
            if V:
                avg=sum(vv[max(0,i-19):i+1])/len(vv[max(0,i-19):i+1])
                if not vv[i]>avg: continue
            out.append((rows[i][0][:16],sym,day,i,kind))
    best={}
    for c in out:
        best.setdefault((c[0],c[1]),c)
    return sorted(best.values(),key=lambda c:(c[0],c[1]))
def trade(rec):
    tkey,sym,day,i,kind=rec
    rows,h,bbs,_=D15[(sym,day)]
    e=i+1
    entry=rows[e][4]
    be=bbs[e]
    if be is None: return None
    tgt=be[1] if kind=="LB" else be[0]
    if tgt<=entry: return None
    k=i-1
    while k>0 and h[k]["c"]>h[k]["o"]: k-=1
    stop=rows[k][3]
    if stop>=entry: return None
    r5,h5=D5.get((sym,day),([],[]))
    start=[j for j,r in enumerate(r5) if r[0][:16]>=rows[e][0][:16]]
    if not start: return None
    exit_px=None; reason="EOD"; exit_ts="%s 15:15"%day
    for j in start:
        cur=r5[j]
        if cur[0][11:16]>"15:15": break
        exit_ts=cur[0][:16]
        if cur[3]<=stop: reason,exit_px="SL",stop; break
        if cur[2]>=tgt: reason,exit_px="TARGET",tgt; break
        if h5[j]["c"]<h5[j]["o"]: reason,exit_px="RED",cur[1]; break
    if exit_px is None:
        last=[r for r in r5 if r[0][11:16]<="15:15"]
        exit_px=last[-1][4] if last else entry
    return (day,tkey,reason,(exit_px-entry)*LOT,exit_ts)
def run(sig):
    out=[]; busy=""
    for s in sig:
        if s[0]<busy: continue
        t=trade(s)
        if t is None: continue
        out.append(t[:4]); busy=t[4]
    return out
def stats(tr):
    if not tr: return "n=0"
    n=len(tr); w=sum(1 for r in tr if r[3]>0)
    return f"n={n:<4} profit%={w/n*100:5.1f} exp={sum(r[3] for r in tr)/n:+6.0f} net={sum(r[3] for r in tr):+8.0f}"
def report(comps,etype):
    tr=run(sig_list(comps,etype))
    t1=[r for r in tr if r[0]<="2026-12-10"]; t2=[r for r in tr if r[0]>"2026-12-10"]
    return stats(tr), stats(t1), stats(t2)
if __name__=="__main__":
    print("entry comps          | all | train | test")
    for etype in ["LB","MB","BRK","ANY"]:
        for comps in ["PCVT","PCV","PCT","PC","PVT","CVT","PCT"]:
            a,b,c=report(comps,etype)
            print(f"{etype:<5} {comps:<8} | {a} | {b} | {c}")
