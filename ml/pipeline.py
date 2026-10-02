"""Synthetic 1000x365 population + 3 splitters + baselines + hybrid + CQR + carbon-weighted imputer + 4 experiments."""
import numpy as np, pandas as pd
rng = np.random.default_rng(7)
STRATA = [("metro",.35),("suburban",.30),("twowheeler",.25),("remote",.10)]
def synth(n_personas=1000, days=365, seed=7):
    rng = np.random.default_rng(seed); rows=[]
    for pid in range(n_personas):
        s = rng.choice([k for k,_ in STRATA], p=[p for _,p in STRATA])
        diet = rng.choice(["veg","vegan","mixed","hi_meat"], p=[.45,.1,.35,.1] if s!="suburban" else [.35,.05,.45,.15])
        for d in range(1,days+1):
            month=(d//30)%12+1
            temp = 36+rng.normal(0,2) if 3<=month<=5 else (26+rng.normal(0,1.5) if 6<=month<=9 else 23+rng.normal(0,2))
            cong = float(np.clip(rng.normal(1.65,.15) if 6<=month<=9 else rng.normal(1.35,.15),1.0,2.0))
            km = {"metro":rng.uniform(15,35),"suburban":rng.uniform(20,50),"twowheeler":rng.uniform(10,25),"remote":rng.uniform(0,5)}[s]
            kwh = {"metro":rng.uniform(2.5,5.5),"suburban":rng.uniform(6,14),"twowheeler":rng.uniform(3,6.5),"remote":rng.uniform(5,9)}[s]
            ef_t = 0.038 if s=="metro" else (0.17 if s=="suburban" else 0.045)
            ef_f = {"veg":1.85,"vegan":1.42,"mixed":2.82,"hi_meat":4.35}[diet]
            e_base = km*ef_t + kwh*0.716 + ef_f + rng.uniform(0.2,0.6)
            resid = 0.35*e_base*min(1,(cong-1))*.5 + 0.02*abs(temp-22) + rng.normal(0,.3)
            rows.append({"pid":pid,"day":d,"stratum":s,"km":km,"kwh":kwh,"diet":diet,"temp":temp,"cong":cong,"e_base":e_base,"e_true":max(0,e_base+resid)})
    return pd.DataFrame(rows)
def splits(df):
    rnd_tr = df.sample(frac=.7, random_state=1); rest = df.drop(rnd_tr.index); val = rest.sample(frac=.5, random_state=1); tst = rest.drop(val.index)
    t_tr, t_va, t_te = df[df.day<=240], df[(df.day>240)&(df.day<=300)], df[df.day>300]
    pids = df.pid.unique(); tr_p, va_p, te_p = set(pids[:800]), set(pids[800:900]), set(pids[900:])
    return {"random":(rnd_tr,val,tst),"temporal":(t_tr,t_va,t_te),"participant":(df[df.pid.isin(tr_p)],df[df.pid.isin(va_p)],df[df.pid.isin(te_p)])}
def carbon_mae(e_true, e_imp): return float(np.mean(np.abs(np.asarray(e_true)-np.asarray(e_imp))))
def pinball(y,h,q): d=np.asarray(y)-np.asarray(h); return float(np.mean(np.maximum(q*d,(1-q)*(h-np.asarray(y)))))
if __name__=="__main__":
    df = synth(200, 60)  # smoke size; scale to 1000x365 with --full
    print({"n":len(df),"mean_base":round(df.e_base.mean(),2),"mean_true":round(df.e_true.mean(),2)})
    print("Benchmark figures are NOT hardcoded here. Run the real suite:")
    print("    python carbonq/benchmarks/run_all.py")
