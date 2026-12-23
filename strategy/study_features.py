"""Build one row per signal (all 29 Dec strikes, Nov 2 to Dec 23) with features and outcome.
Signal (HA base only): signal candle HA green, two prior closed HA red, next candle HA green (entry at its close),
signal time 09:45-15:15. Premium band and OTM distance are features, not filters.
Outcome: +25% target / -25% stop of entry, trailing stop to closed green candle lows, EOD at 15:15 close.
Each signal simulated independently (overlaps allowed) so the sample is larger.
Writes signals.json.
"""
import json, math, importlib.util, os, datetime
from collections import defaultdict
spec=importlib.util.spec_from_file_location("es","/tmp/kite-ind/entry_scan.py"); es=importlib.util.module_from_spec(spec); spec.loader.exec_module(es)
TP, SLP, OTM = 0.25, 0.25, 200.0
strikes=json.load(open("all_strikes_15m.json"))
idx=json.load(open("idx_full.json"))["candles"]
daily=json.load(open("nifty_daily.json"))["candles"]
# index features
idx_t=[r[0][:16] for r in idx]
idx_close={r[0][:16]:r[4] for r in idx}
ih=es.heikin(idx)
ic=[r[4] for r in idx]
ema=[None]*len(ic); a=2/51
for i in range(len(ic)):
    ema[i]=ic[i] if i==0 else a*ic[i]+(1-a)*ema[i-1]
ema_at={idx_t[i]:(ema[i],i) for i in range(len(idx))}
irsi={}
def rsi_series(cl,n=14):
    out=[None]*len(cl)
    if len(cl)<=n: return out
    g=l=0
    for i in range(1,n+1):
        d=cl[i]-cl[i-1]; g+=max(d,0); l+=max(-d,0)
    ag,al=g/n,l/n; out[n]=100-100/(1+ag/al) if al else 100
    for i in range(n+1,len(cl)):
        d=cl[i]-cl[i-1]; ag=(ag*(n-1)+max(d,0))/n; al=(al*(n-1)+max(-d,0))/n
        out[i]=100-100/(1+ag/al) if al else 100
    return out
iR=rsi_series(ic)
for i,t in enumerate(idx_t): irsi[t]=(iR[i], ih[i])
# CPR per day from previous daily candle
cpr={}
dl=[(d[0][:10],d[2],d[3],d[4]) for d in daily]
for k,(day,h,l,c) in enumerate(dl):
    if k==0: continue
    ph,pl,pc=dl[k-1][1],dl[k-1][2],dl[k-1][3]
    piv=(ph+pl+pc)/3; bc=(ph+pl)/2; tc=2*piv-bc
    cpr[day]=(max(tc,bc),min(tc,bc),piv)
rows_out=[]
def bbs(cl):
    out=[None]*len(cl)
    for i in range(19,len(cl)):
        w=cl[i-19:i+1]; m=sum(w)/20; sd=math.sqrt(sum((x-m)**2 for x in w)/20); out[i]=(m+2*sd,m,m-2*sd)
    return out
for sym,info in strikes.items():
    full=info["candles"]; cl=[r[4] for r in full]
    B=bbs(cl); R=rsi_series(cl)
    days=defaultdict(list)
    for i,r in enumerate(full): days[r[0][:10]].append(i)
    for day,ids in days.items():
        rows=[full[i] for i in ids]; h=es.heikin(rows); v=[r[5] for r in rows]
        # session VWAP (typical price x volume)
        cum_pv=cum_v=0; vwap=[]
        for r in rows:
            tp=(r[2]+r[3]+r[4])/3; cum_pv+=tp*r[5]; cum_v+=r[5]; vwap.append(cum_pv/cum_v if cum_v else r[4])
        g=lambda k: h[k]["c"]>h[k]["o"]
        for k in range(2,len(rows)-1):
            t=rows[k][0][11:16]
            if not (g(k) and g(k+1)): continue
            if g(k-1) or g(k-2): continue
            if not ("09:45"<=t<="15:15"): continue
            sig_close=rows[k][4]
            key=rows[k][0][:16]
            sp=idx_close.get(key)
            if sp is None: continue
            kk=info["strike"]
            dist=(kk-sp) if info["type"]=="CE" else (sp-kk)  # positive = OTM
            # features
            fi=ids[k]
            avg=sum(v[max(0,k-19):k+1])/len(v[max(0,k-19):k+1])
            b=B[fi]; rv=R[fi]
            rsi_slope=(R[fi]-R[fi-1]) if R[fi] is not None and R[fi-1] is not None else None
            rng=max(rows[k][2]-rows[k][3],1e-6)
            body=abs(rows[k][4]-rows[k][1])/rng
            lw=(min(rows[k][1],rows[k][4])-rows[k][3])/rng
            f={"type":info["type"],"day":day,"time":t,"tkey":key,"strike":kk,
               "vol_ratio":v[k]/avg,"rsi":rv,"rsi_slope":rsi_slope,
               "vwap_above":rows[k][4]>vwap[k],
               "bb_above_mid": (b and rows[k][4]>b[1]),
               "bb_touch_mid": bool(b and rows[k][3]<=b[1]),
               "bb_touch_lower": bool(b and rows[k][3]<=b[2]),
               "bb_width_pct": ((b[0]-b[2])/b[1]*100) if b else None,
               "body_ratio":body,"premium_sig":sig_close,"otm_points":dist,"lower_wick_ratio":lw,
               "prior_green_count": 0,
               "time_bucket": "am" if t<"11:00" else ("mid" if t<"13:30" else "pm"),"premium_band":("20-40" if 20<=sig_close<=40 else ("<20" if sig_close<20 else ">40")),"otm_bucket":("<200" if dist<200 else ("200-400" if dist<400 else ">=400"))}
            # index context at signal candle
            ie=irsi.get(key)
            if ie: 
                f["idx_rsi"]=ie[0]; f["idx_ha_green"]=ie[1]["c"]>ie[1]["o"]
            ei=ema_at.get(key)
            if ei:
                ev,ii=ei
                slope=ev-ema[ii-8] if ii>=8 else 0
                f["idx_above_ema"]=idx_close[key]>ev
                f["idx_ema_slope_up"]=slope>0
                f["regime"]=("bull" if (idx_close[key]>ev and slope>0) else ("bear" if (idx_close[key]<ev and slope<0) else "chop"))
            cp=cpr.get(day)
            if cp:
                tc,bc,piv=cp
                f["cpr_width_pct"]=(tc-bc)/sp*100
                f["idx_vs_cpr"]="above" if sp>tc else ("below" if sp<bc else "inside")
            # outcome, entry at confirmation close
            e=k+1; entry=rows[e][4]; stop=entry*(1-SLP); target=entry*(1+TP)
            reason,px="EOD",rows[-1][4]
            for j in range(e+1,len(rows)):
                if rows[j][3]<=stop: reason,px="SL",stop; break
                if rows[j][2]>=target: reason,px="TARGET",target; break
                if h[j]["c"]>h[j]["o"]: stop=max(stop,rows[j][3])
            f.update({"entry":entry,"outcome":reason,"pnl_pct":(px-entry)/entry*100,"entry_time":rows[e][0][11:16]})
            rows_out.append(f)
json.dump(rows_out,open("signals.json","w"))
from collections import Counter
print("signals",len(rows_out), Counter(r["outcome"] for r in rows_out))
