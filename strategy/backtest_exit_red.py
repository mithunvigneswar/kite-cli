"""Exit study on option 15m candles (HA base), all 29 Dec strikes, one position at a time, 09:45-15:15 entries.
Entry: HA green signal candle, two prior red, confirmation green; entry at confirmation close.
Entry types: BASE (any), MB (middle-band touch and bounce), BRK (middle-band breakout), LB (lower-band bounce).
Stop variants:
  SLP   = entry x (1 - 25%)  with trailing to closed green candle lows
  SIG   = low of the signal candle (the candle before confirmation)
Exit variants:
  TGT25  = +25% target
  BAND   = band target (LB -> middle band; MB/BRK -> upper band), +25% if the band is not above entry
  RED    = exit at the close of the first HA red candle after entry (forming candle turns red)
  BAND+RED = band target or first red candle, whichever first
Results: n, win% (TARGET vs SL), expectancy (per trade, 65 lots), split by train (2-10 Dec) and test (11-23 Dec).
"""
import json, math, importlib.util, os
from collections import defaultdict
spec=importlib.util.spec_from_file_location("es",os.path.join(os.path.dirname(os.path.abspath(__file__)),"entry_scan.py")); es=importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT=65
strikes=json.load(open("all_strikes_15m.json"))
data={}
for sym,info in strikes.items():
    full=info["candles"]; cl=[r[4] for r in full]
    B=[None]*len(full)
    for i in range(19,len(full)):
        w=cl[i-19:i+1]; m=sum(w)/20; sd=math.sqrt(sum((x-m)**2 for x in w)/20); B[i]=(m+2*sd,m,m-2*sd)
    d=defaultdict(list)
    for i,r in enumerate(full): d[r[0][:10]].append(i)
    for day,ids in d.items():
        rows=[full[i] for i in ids]; bbs=[B[i] for i in ids]
        data[(sym,day)]=(rows,es.heikin(rows),bbs)
def signals(kind):
    out=[]
    for (sym,day),(rows,h,bbs) in data.items():
        g=lambda k: h[k]["c"]>h[k]["o"]
        for i in range(2,len(rows)-1):
            t=rows[i][0][11:16]
            if not (g(i) and g(i+1) and not g(i-1) and not g(i-2)): continue
            if not ("09:45"<=t<="15:15"): continue
            if bbs[i] is None or bbs[i-1] is None: continue
            up,mid,lo=bbs[i]; pup,pmid,plo=bbs[i-1]
            lo_b=rows[i][3]<=lo and rows[i][4]>lo
            mb=rows[i][3]<=mid and rows[i][4]>mid
            brk=rows[i-1][4]<=pmid and rows[i][4]>mid
            if kind=="LB" and not lo_b: continue
            if kind=="MB" and not mb: continue
            if kind=="BRK" and not brk: continue
            tgt=("mid" if lo_b else "up") if (lo_b or mb or brk) else None
            out.append((rows[i][0][:16],sym,day,i+1,tgt if kind!="BASE" else tgt))
    best={}
    for c in out:
        if c[0] not in best: best[c[0]]=c
    return sorted(best.values(),key=lambda c:c[0])
def run(sig, stop_mode, exit_mode):
    res=[]
    for tkey,sym,day,e,tgt in sig:
        rows,h,bbs=data[(sym,day)]
        if rows[e][0][11:16]>"15:15": continue
        entry=rows[e][4]
        if stop_mode=="SLP": stop=entry*0.75
        elif stop_mode=="SIG": stop=rows[e-1][3]
        else:  # LRED: low of the last red HA candle before the signal candle
            k=e-2
            while k>0 and h[k]["c"]>h[k]["o"]: k-=1
            stop=rows[k][3] if k>=0 else rows[e-1][3]
        target=entry*1.25
        if exit_mode.startswith("BAND") and tgt and bbs[e] is not None:
            bt=bbs[e][1] if tgt=="mid" else bbs[e][0]
            if bt>entry: target=bt
        use_target = exit_mode in ("TGT25","BAND","BAND+RED","BAND+REDOPEN")
        use_red = exit_mode in ("RED","BAND+RED","BAND+REDOPEN")
        reason,px,jx="EOD",rows[-1][4],len(rows)-1
        for j in range(e+1,len(rows)):
            if rows[j][3]<=stop: reason,px,jx="SL",stop,j; break
            if use_target and rows[j][2]>=target: reason,px,jx="TARGET",target,j; break
            if use_red and not (h[j]["c"]>h[j]["o"]):
                reason,px,jx=("RED",rows[j][1],j) if exit_mode.endswith("OPEN") else ("RED",rows[j][4],j); break
            if stop_mode=="SLP" and h[j]["c"]>h[j]["o"]: stop=max(stop,rows[j][3])
        res.append((day,tkey,reason,(px-entry)*LOT))
    out=[]; busy=""
    for r in sorted(res,key=lambda x:x[1]):
        if r[1]<=busy: continue
        out.append(r); busy=r[1]
    return out
def st(tr):
    if not tr: return "n=0"
    n=len(tr); w=sum(1 for r in tr if r[2]=="TARGET"); l=sum(1 for r in tr if r[2]=="SL")
    return f"n={n:<4} win%={w/max(1,w+l)*100:5.1f} exp={sum(r[3] for r in tr)/n:+7.0f} net={sum(r[3] for r in tr):+8.0f}"
cache={k:signals(k) for k in ["BASE","MB","BRK","LB"]}
cache["BASE"]=[c for c in signals("MB")+signals("BRK")+signals("LB")]
for entry_kind in ["MB","BRK","LB"]:
    sig=cache[entry_kind]
    print(f"== entries: {entry_kind} ({len(sig)} signals)")
    for stop_mode in ["SIG","LRED"]:
        for exit_mode in ["BAND","BAND+RED","BAND+REDOPEN"]:
            tr=run(sig,stop_mode,exit_mode)
            tr1=[x for x in tr if x[0]<="2026-12-10"]; tr2=[x for x in tr if x[0]>"2026-12-10"]
            print(f"  stop {stop_mode:<4} exit {exit_mode:<10} all: {st(tr)} | train: {st(tr1)} | test: {st(tr2)}")
