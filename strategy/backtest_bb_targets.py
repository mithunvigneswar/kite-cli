"""Band-based targets on option 15m Bollinger Bands (20,2), HA base, one position at a time, all 29 Dec strikes.
Entry types (signal = HA green, prior two red, confirmation HA green, entry at confirmation close, 09:45-15:15):
  LB  lower-band touch and bounce (signal low <= lower band, close > lower)   -> target = middle band
  MB  middle-band touch and bounce (signal low <= mid, close > mid)           -> target = upper band
  BRK middle-band breakout (prior close <= mid, signal close > mid)           -> target = upper band
  BASE no band condition                                                       -> target = +25%
Stop -25% of entry, trailing to closed green candle lows. Expectancy = mean net P&L per trade (65 lots, no costs).
"""
import json, math, importlib.util, os
from collections import defaultdict
spec=importlib.util.spec_from_file_location("es",os.path.join(os.path.dirname(os.path.abspath(__file__)),"entry_scan.py")); es=importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT = 65
SLP = float(os.environ.get('SLP', '0.25'))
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
            lo_b = rows[i][3]<=lo and rows[i][4]>lo
            mb = rows[i][3]<=mid and rows[i][4]>mid
            brk = rows[i-1][4]<=pmid and rows[i][4]>mid
            if kind=="LB" and not lo_b: continue
            if kind=="MB" and not mb: continue
            if kind=="BRK" and not brk: continue
            if kind=="ANY" and not (lo_b or mb or brk): continue
            tgt=("mid" if kind=="LB" else "up") if kind in ("LB","MB","BRK") else ("mid" if lo_b else ("up" if (mb or brk) else "pct"))
            out.append((rows[i][0][:16],sym,day,i+1,tgt))
    best={}
    for c in out:
        if c[0] not in best: best[c[0]]=c
    return list(best.values())
def run(sig, use_band_target):
    res=[]
    for tkey,sym,day,e,tgt in sig:
        rows,h,bbs=data[(sym,day)]
        if rows[e][0][11:16]>"15:15": continue
        entry=rows[e][4]; stop=entry*(1-SLP)
        if use_band_target and tgt!="pct":
            be=bbs[e]
            if be is None: continue
            target=be[1] if tgt=="mid" else be[0]
        else:
            target=entry*1.25
        if target<=entry: continue
        reason,px,jx="EOD",rows[-1][4],len(rows)-1
        for j in range(e+1,len(rows)):
            if rows[j][3]<=stop: reason,px,jx="SL",stop,j; break
            if rows[j][2]>=target: reason,px,jx="TARGET",target,j; break
            if h[j]["c"]>h[j]["o"]: stop=max(stop,rows[j][3])
        res.append((day,tkey,reason,(px-entry)*LOT))
    # one position at a time
    out=[]; busy=""
    for r in sorted(res,key=lambda x:x[1]):
        if r[1]<=busy: continue
        out.append(r); busy=r[1]
    return out
def stats(tr):
    if not tr: return "no trades"
    w=[p for _,_,r,p in tr if r=="TARGET"]; l=[p for _,_,r,p in tr if r=="SL"]; n=len(tr)
    exp=sum(p for *_,p in tr)/n
    wr=len(w)/max(1,len(w)+len(l))*100
    return f"n={n:<4} win%={wr:5.1f} avgwin={(sum(w)/len(w) if w else 0):+7.0f} avgloss={(sum(l)/len(l) if l else 0):+7.0f} expectancy/trade={exp:+7.1f} net={sum(p for *_,p in tr):+8.0f}"
print("target rule          | results (all sessions)")
rows=[]
for kind in ["BASE","LB","MB","BRK","ANY"]:
    sig=signals(kind) if kind!="BASE" else signals("ANY")
    for use in [False,True]:
        if kind=="BASE" and use: continue
        tr=run(sig, use)
        label=f"{kind} {'band-target' if use else '+25%'}"
        print(f"{label:<22}| {stats(tr)}")
        # halves
        tr1=[x for x in tr if x[0]<="2026-12-10"]; tr2=[x for x in tr if x[0]>"2026-12-10"]
        print(f"{'':<22}| train {stats(tr1)}")
        print(f"{'':<22}| test  {stats(tr2)}")
