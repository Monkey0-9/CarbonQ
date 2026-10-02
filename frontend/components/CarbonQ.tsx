"use client";
export function EmissionTiles({data}:{data:any}){
  const tiles=[
    ["Today's Hybrid Total",`${data.metrics.final_hybrid_co2e} kg CO2e`],
    ["90% Conformal Interval",`[${data.conformal_uncertainty.lower_bound} — ${data.conformal_uncertainty.upper_bound}]`],
    ["Baseline (CEA/ARAI)",`${data.metrics.baseline_co2e} kg CO2e`],
  ];
  return(<div style={{display:"grid",gridTemplateColumns:"repeat(3,1fr)",gap:12}}>
    {tiles.map(([t,v])=>(<div key={t} style={{background:"#111c33",padding:16,borderRadius:12,border:"1px solid #223"}}><small>{t}</small><h2>{v}</h2></div>))}
  </div>);
}
export function GuardrailBadge({status}:{status:string}){
  const ok=status==="passed";
  return(<span style={{background:ok?"#052e16":"#451a03",color:ok?"#86efac":"#fdba74",padding:"4px 10px",borderRadius:20,fontSize:12}}>guardrail: {status}</span>);
}
export function ProvenanceTable({rows}:{rows:any[]}){
  return(<table border={1} cellPadding={8} style={{borderCollapse:"collapse",width:"100%"}}><thead><tr><th>factor_id</th><th>authority</th><th>version</th></tr></thead><tbody>{rows.map((p:any)=>(<tr key={p.factor_id}><td>{p.factor_id}</td><td>{p.authority}</td><td>{p.version}</td></tr>))}</tbody></table>);
}
