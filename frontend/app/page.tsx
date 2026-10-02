"use client";
import {useEffect,useState} from "react";
import {EmissionTiles, ProvenanceTable} from "../components/CarbonQ";
const API=process.env.NEXT_PUBLIC_API||"http://localhost:8000";
export default function Home(){
  const [d,setD]=useState<any>(null);
  useEffect(()=>{fetch(`${API}/api/v1/emissions/calculate`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:"demo",calculation_date:"2026-10-02",context:{ambient_temp_c:34,congestion_index:1.35,co_occupants:1}})}).then(r=>r.json()).then(setD).catch(()=>setD(null))},[]);
  if(!d) return <p>Loading live hybrid estimate…</p>;
  return(<><h1>Enterprise Carbon Overview</h1><EmissionTiles data={d} />
  <h3>Category breakdown (kg)</h3><ul>{Object.entries(d.category_breakdown).map(([k,v]:any)=>(<li key={k}>{k}: {v.co2e} ({v.percentage}%)</li>))}</ul>
  <h3>SHAP drivers</h3><ul>{d.shap_drivers.map((s:any)=>(<li key={s.feature}>{s.feature}: {s.attribution_kg>0?"+":""}{s.attribution_kg} kg</li>))}</ul>
  <h3>Provenance</h3><ProvenanceTable rows={d.provenance||[]} /></>);
}
