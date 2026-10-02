"use client";
import {useState} from "react";
import {GuardrailBadge} from "../../components/CarbonQ";
const API=process.env.NEXT_PUBLIC_API||"http://localhost:8000";
export default function Asst(){
  const [q,setQ]=useState("Why are my emissions so high today?"); const [a,setA]=useState(""); const [g,setG]=useState("");
  const ask=async()=>{
    const calc=await(await fetch(`${API}/api/v1/emissions/calculate`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({user_id:"demo",calculation_date:"2026-10-02",context:{}})}).json());
    const res=await(await fetch(`${API}/api/v1/assistant/chat`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({calculation_id:calc.computation_id,user_message:q})}).json());
    setA(res.response_text); setG(res.guardrail_status);
  };
  return(<><h1>Guardrailed AI Auditor</h1><input value={q} onChange={e=>setQ(e.target.value)} style={{width:"100%",padding:10,borderRadius:8}}/><br/><br/><button onClick={ask} style={{padding:"10px 18px",borderRadius:8}}>Ask</button>{g&&<p><GuardrailBadge status={g} /></p>}<p>{a}</p></>);
}
