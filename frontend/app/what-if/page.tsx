"use client";
import {useState} from "react";
const API=process.env.NEXT_PUBLIC_API||"http://localhost:8000";
export default function WhatIf(){
  const [r,setR]=useState<any>(null);
  const run=async()=>{
    const calc=await(await fetch(`${API}/api/v1/emissions/calculate`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:"demo",calculation_date:"2026-10-02",context:{}})}).json());
    const w=await(await fetch(`${API}/api/v1/scenarios/what-if`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({calculation_id:calc.computation_id,modifications:[{original_type:"car_petrol",target_type:"metro",quantity:18,unit:"km"}]})}).json());
    setR(w);
  };
  return(<><h1>What-If Sandbox</h1><p>Swap 18 km petrol car → metro (ARAI 0.170 → BMRCL 0.038).</p><button onClick={run} style={{padding:"10px 18px",borderRadius:8}}>Run counterfactual</button>{r&&<pre style={{background:"#111c33",padding:16,borderRadius:12}}>{JSON.stringify(r,null,2)}</pre>}</>);
}
