export const today = (d=new Date())=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Sao_Paulo'}).format(d)
export function summary(entries){
  let water=0,meals=0,calories=0,protein=0,known=false,partial=false
  for(const {kind,details:d} of entries){
    if(kind==='water') water+=Number(d.volume_ml)*Number(d.quantidade)
    if(kind!=='meal'||d.sem_refeicao)continue
    meals++
    const n=d.nutrition
    if(!n?.complete)partial=true
    if(!n?.items?.some(i=>i.food_id && i.grams>0) || !Number.isFinite(n.totals?.kcal)||!Number.isFinite(n.totals?.protein_g))continue
    known=true
    calories+=n.totals.kcal
    protein+=n.totals.protein_g
  }
  return {water,meals,calories:known?calories:null,protein:known?protein:null,partial}
}
export async function unlock(library){
  if(!library)return null
  const key=await crypto.subtle.importKey('raw',Uint8Array.from(atob(library.key),c=>c.charCodeAt(0)),{name:'AES-GCM'},false,['decrypt'])
  const r=await fetch('/'+library.name)
  if(!r.ok)throw Error()
  const bytes=new Uint8Array(await r.arrayBuffer())
  return crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(0,12)},key,bytes.slice(12))
}
