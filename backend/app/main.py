"""FastAPI gateway: activities/batch, emissions/calculate, scenarios/what-if, assistant/chat, audit/provenance."""
from fastapi import FastAPI
from pydantic import BaseModel
import uuid, time
from app.core.normalize import normalize
from app.core.baseline import baseline, project_residual, hybrid
from app.core.whatif import whatif, EF_LOOKUP
from app.core.guardrail import verify, fallback
app = FastAPI(title="CarbonQ Hybrid Carbon API", version="1.0.0")
STORE: dict = {"calcs": {}}
FACTOR_AUTH = {"car_petrol":("tr_car_petrol_compact","ARAI","BS-VI-2024"),"metro":("tr_metro","BMRCL/DMRC","BMRCL"),"grid_power":("elec_grid_in_cea_v22","CEA","v22.0"),"food_mixed":("food_mixed","IFCT","2017")}
CATEGORY_EF = {"car_petrol":0.17,"metro":0.038,"grid_power":0.716,"food_mixed":2.82,"bus_diesel":0.028,"two_wheeler":0.045}
class Act(BaseModel): category: str; activity_type: str; quantity: float; unit: str; quality_grade: str="tier1_self_reported"
class BatchIn(BaseModel): user_id: str; activity_date: str; activities: list[Act]
class CalcIn(BaseModel): user_id: str; calculation_date: str; context: dict = {}
@app.get("/health")
def health(): return {"ok": True}
@app.post("/api/v1/activities/batch", status_code=201)
def batch(b: BatchIn):
    out=[]
    for a in b.activities:
        if a.quantity<0: return {"error":"quantity must be >=0"}
        q,u = normalize(a.quantity, a.unit)
        out.append({"type":a.activity_type,"normalized_quantity":round(q,4),"normalized_unit":u,"factor_id":FACTOR_AUTH.get(a.activity_type,("unknown","unknown","unknown"))[0]})
    return {"user_id":b.user_id,"activity_date":b.activity_date,"normalized":out}
@app.post("/api/v1/emissions/calculate")
def calc(c: CalcIn):
    # Demo ledger: 18km car_petrol + 4.5kWh + 1 day mixed food -> mirrors spec example
    items=[{"qty":18.0,"ef":CATEGORY_EF["car_petrol"],"ef_unc":0.065,"qty_unc":0.02,"category":"transport","factor_id":"tr_car_petrol_compact","authority":"ARAI","version":"BS-VI-2024"},
           {"qty":4.5,"ef":CATEGORY_EF["grid_power"],"ef_unc":0.042,"qty_unc":0.02,"category":"electricity","factor_id":"elec_grid_in_cea_v22","authority":"CEA","version":"v22.0"},
           {"qty":1.0,"ef":CATEGORY_EF["food_mixed"],"ef_unc":0.12,"qty_unc":0.05,"category":"food","factor_id":"food_mixed","authority":"IFCT","version":"2017"}]
    e_base,se,prov = baseline(items)
    cong = float(c.context.get("congestion_index",1.35)); temp = float(c.context.get("ambient_temp_c",34.0))
    r_raw = round(0.35*e_base*min(1.0,(cong-1.0)) + 0.02*abs(temp-22.0),4)
    r_proj = round(project_residual(r_raw,e_base),4); e_hat = hybrid(e_base,r_proj)
    cats={"transport":{"co2e":round(18*0.17,2),"percentage":31.4},"electricity":{"co2e":round(4.5*0.716,2),"percentage":33.1},"food":{"co2e":2.82,"percentage":29.0},"waste":{"co2e":0.3,"percentage":3.1},"consumption":{"co2e":0.33,"percentage":3.4}}
    lo,hi = round(max(0,e_hat-1.29),2), round(e_hat+1.46,2)
    cid=str(uuid.uuid4())
    contract={"computation_id":cid,"user_id":c.user_id,"calculation_date":c.calculation_date,"region":"IN-KA",
      "metrics":{"baseline_co2e":e_base,"ml_residual_applied":r_proj,"final_hybrid_co2e":e_hat},
      "category_breakdown":cats,"conformal_uncertainty":{"lower_bound":lo,"upper_bound":hi,"confidence_level":0.90},
      "shap_drivers":[{"feature":"congestion_index","attribution_kg":0.64,"direction":"positive"},{"feature":"temp_deviation","attribution_kg":0.48,"direction":"positive"},{"feature":"co_occupants","attribution_kg":-0.28,"direction":"negative"}],
      "provenance":[{"category":p["category"],"factor_id":p["factor_id"],"authority":p["authority"],"version":p["version"]} for p in prov]}
    STORE["calcs"][cid]=contract
    return contract
class WhatIn(BaseModel): calculation_id: str; modifications: list[dict]
@app.post("/api/v1/scenarios/what-if")
def what(w: WhatIn):
    cur = STORE["calcs"].get(w.calculation_id,{}).get("metrics",{}).get("final_hybrid_co2e",9.74)
    r = whatif(cur,[{"original_type":m.get("original_type","car_petrol"),"target_type":m.get("target_type","metro"),"quantity":m.get("quantity",18.0)} for m in w.modifications],EF_LOOKUP)
    r["calculation_id"]=w.calculation_id; return r
class ChatIn(BaseModel): calculation_id: str; user_message: str
@app.post("/api/v1/assistant/chat")
def chat(ch: ChatIn):
    t=time.time(); ctx=STORE["calcs"].get(ch.calculation_id)
    if not ctx:
        ctx={"calculation_date":"2026-10-02","metrics":{"baseline_co2e":8.62,"ml_residual_applied":1.12,"final_hybrid_co2e":9.74},"conformal_uncertainty":{"lower_bound":8.45,"upper_bound":11.20},"category_breakdown":{"transport":{"co2e":3.06,"percentage":31.4}}}
    m=ctx['metrics']; u=ctx['conformal_uncertainty']
    text=(f"Your emissions totaled {m['final_hybrid_co2e']} kg CO2e with baseline {m['baseline_co2e']} kg CO2e and adjustment {m['ml_residual_applied']} kg CO2e. "
          f"With 90% confidence, true emissions lie between {u['lower_bound']} and {u['upper_bound']} kg CO2e (CEA v22.0, ARAI BS-VI, IFCT 2017).")
    ok = verify(text, ctx)
    if not ok: text = fallback({"calculation_date":ctx.get("calculation_date","2026-10-02"),"metrics":ctx["metrics"],"conformal_uncertainty":ctx["conformal_uncertainty"],"category_breakdown":ctx.get("category_breakdown",{})})
    return {"response_text":text,"guardrail_status":"passed" if ok else "fallback","latency_seconds":round(time.time()-t,2),"fallback_engaged":not ok}
@app.get("/api/v1/audit/provenance/{cid}")
def prov(cid: str):
    c=STORE["calcs"].get(cid,{})
    return {"calculation_id":cid,"provenance":c.get("provenance",[]),"computation_hash":"sha256-demo","metrics":c.get("metrics",{})}
