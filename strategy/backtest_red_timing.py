"""Red-candle exits as stop-outs, middle-band target, comparing red-at-open vs red-mid-candle.
Entries (15m HA): signal candle green, two prior red, confirmation green; entry at confirmation close. 09:45-15:15.
  MB = middle-band touch and bounce; BRK = middle-band breakout; LB = lower-band touch and bounce; BASE = all of these.
Target: middle band (15m BB 20,2) at entry. Skipped if the middle band is not above entry.
Stop: SIG = low of the signal candle; LRED = low of the last red 15m candle before the signal.
Red invalidation (5m HA, after entry), counts as a loss:
  NONE = no red exit (stop, target or 15:15 close only)
  OPEN = exit at the open of the first 5m HA red candle after entry (red forms at candle start)
  MID  = exit at the open of the second 5m HA red candle after entry (red forms in the middle of the 15m move)
Fixed stop, no trailing. Expectancy per trade, 65 lots, no costs. Train 2–10 Dec, test 11–23 Dec.
"""
import json, math, importlib.util, os
from collections import defaultdict
spec=importlib.util.spec_from_file_location("es",os.path.join(os.path.dirname(os.path.abspath(__file__)),"entry_scan.py")); es=importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
LOT=65
s15=json.load(open("all_strikes_15m.json")); s5=json.load(open("all_strikes_5m.json"))
D15={}; D5={}
for sym,info in s15.items():
    full=info["candles"]; cl=[r[4] for r in full]
    B=[None]*len(full)
    for i in range(19,len(full)):
        w=cl[i-19:i+1]; m=sum(w)/20; sd=math.sqrt(sum((x-m)**2 for x in w)/20); B[i]=(m+2*sd,m,m-2*sd)
    d=defaultdict(list)
    for i,r in enumerate(full): d[r[0][:10]].append(i)
    for day,ids in d.items():
        rows=[full[i] for i in ids]; bbs=[B[i] for i in ids]
        D15[(sym,day)]=(rows,es.heikin(rows),bbs)
for sym,info in s5.items():
    d=defaultdict(list)
    for r in info["candles"]: d[r[0][:10]].append(r)
    for day,rows in d.items():
        D5[(sym,day)]=(rows,es.heikin(rows))
def signals(kind):
    out=[]
    for (sym,day),(rows,h,bbs) in D15.items():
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
            ok={"MB":mb,"BRK":brk,"LB":lo_b,"BASE":True}[kind]
            if not ok: continue
            out.append((rows[i][0][:16],sym,day,i))
    best={}
    for c in out:
        if c[0] not in best: best[c[0]]=c
    return sorted(best.values(),key=lambda c:c[0])
def trade(sig_rec, stop_mode, red_mode, trail="NONE"):
    tkey,sym,day,i=sig_rec
    rows,h,bbs=D15[(sym,day)]
    e=i+1
    entry=rows[e][4]
    tgt=bbs[e][1] if bbs[e] is not None else None
    if tgt is None or tgt<=entry: return None
    if stop_mode=="SIG": stop=rows[i][3]
    else:
        k=i-1
        while k>0 and h[k]["c"]>h[k]["o"]: k-=1
        stop=rows[k][3]
    if stop>=entry: return None
    r5,h5=D5.get((sym,day),([],[]))
    start=[j for j,r in enumerate(r5) if r[0][:16]>=rows[e][0][:16]]
    if not start: return None
    reds=0; exit_px=None; reason="EOD"; s0=start[0]
    for j in start:
        cur=r5[j]
        if cur[0][11:16]>"15:15": break
        if cur[3]<=stop: reason,exit_px="SL",stop; break
        if cur[2]>=tgt: reason,exit_px="TARGET",tgt; break
        is_red=h5[j]["c"]<h5[j]["o"]
        if is_red and red_mode!="NONE":
            reds+=1
            if (red_mode=="OPEN" and reds==1) or (red_mode=="MID" and reds==2):
                reason,exit_px="RED",cur[1]; break
        # trailing: stop moves up to the low of the last closed candle (LAST) or the one before it (PREV)
        if trail=="LAST": stop=max(stop,cur[3])
        elif trail=="PREV" and j-1>=s0: stop=max(stop,r5[j-1][3])
    if exit_px is None:
        last=[r for r in r5 if r[0][11:16]<="15:15"]
        exit_px=last[-1][4] if last else entry
    return (day,tkey,reason,(exit_px-entry)*LOT)
def run(sig,stop_mode,red_mode,trail="NONE"):
    out=[]; busy=""
    for s in sig:
        if s[0]<=busy: continue
        t=trade(s,stop_mode,red_mode,trail)
        if t is None: continue
        out.append(t); busy=t[1]
    return out
def st(tr):
    if not tr: return "n=0"
    n=len(tr); w=sum(1 for r in tr if r[3]>0)
    return f"n={n:<4} profit%={w/n*100:5.1f} exp={sum(r[3] for r in tr)/n:+6.0f} net={sum(r[3] for r in tr):+8.0f}"
if __name__=="__main__" and os.environ.get("TRAILRUN"):
    for kind in ["LB","BASE"]:
        sig=signals(kind)
        for stop in ["SIG","LRED"]:
            for red in ["NONE","OPEN"]:
                for tr_ in ["NONE","LAST","PREV"]:
                    tr=run(sig,stop,red,tr_)
                    t1=[r for r in tr if r[0]<="2026-12-10"]; t2=[r for r in tr if r[0]>"2026-12-10"]
                    print(f"{kind:<5} stop={stop:<5} red={red:<5} trail={tr_:<5} | {st(tr)} | train {st(t1)} | test {st(t2)}")
if __name__=="__main__" and not os.environ.get("TRAILRUN"):
    print("entry stop  red-exit | all | train | test")
    for kind in ["MB","BRK","LB","BASE"]:
        sig=signals(kind)
        for stop in ["SIG","LRED"]:
            for red in ["NONE","OPEN","MID"]:
                tr=run(sig,stop,red)
                t1=[r for r in tr if r[0]<="2026-12-10"]; t2=[r for r in tr if r[0]>"2026-12-10"]
                print(f"{kind:<5} {stop:<5} {red:<5} | {st(tr)} | {st(t1)} | {st(t2)}")
