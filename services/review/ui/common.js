export const el=id=>document.getElementById(id);
export const states={open:'Pendiente',checking:'En revisión',field:'En la calle',archived:'Archivado'};
export const sides={even:'Pares',odd:'Impares',unknown:'Acera sin identificar'};
export const answers={hours:'Indica horas',absent:'Ese día no aparece',unclear:'No se puede interpretar',missing:'Falta la señal',temporary:'Hay una restricción temporal'};
export const reports={temporary:'Restricción temporal u obras',missing:'Falta la señal',side:'Lado incorrecto',space:'Plaza inexistente',schedule:'Horario distinto',tariff:'Tarifa distinta'};
export const stamp=t=>t?new Date(t).toLocaleString('es-ES',{dateStyle:'short',timeStyle:'short',timeZone:'Europe/Madrid'}):'Sin fecha';
export const date=t=>t?t.slice(0,10).split('-').reverse().join('/'):'Sin fecha';
export function add(parent,tag,text='',cls=''){
 const e=document.createElement(tag);e.className=cls;e.textContent=text;parent.append(e);return e;
}
// Municipal DUM labels start with an inventory code. Keep the source and house numbers intact.
export function showAddress(node,raw){
 const address=raw||'';
 node.textContent=address.replace(/^\s*\d+\s*\.\s*-\s*(?=\S)/,'');
 if(node.textContent!==address)node.title=address;
 else node.removeAttribute('title');
}
export function describe(r){
 const h=JSON.parse(r.hours);
 const time=h.length?h.slice(0,2).join('–')+(h.length===4?' y '+h.slice(2).join('–'):''):'';
 return [sides[r.side],time||answers[r.answer]||reports[r.answer]].join(' · ');
}
export async function api(route,body){
 const r=await fetch('/api/'+route,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
 const data=await r.json();
 if(!r.ok)throw Error(data.error);
 return data;
}
export function notice(text,fail=false){
 el('feedback').textContent=text;
 el('feedback').className=fail?'error':'';
 if(text)el('feedback').scrollIntoView({block:'nearest'});
}
export function error(e){notice(e.message||'Operación no disponible',true)}

export function setupMenu(){
 const toggle=el('menu');
 toggle.onclick=()=>toggle.setAttribute('aria-expanded',String(toggle.getAttribute('aria-expanded')!=='true'));
 toggle.closest('header').addEventListener('keydown',e=>{
   if(e.key==='Escape'&&toggle.getAttribute('aria-expanded')==='true'){
     toggle.setAttribute('aria-expanded','false');
     toggle.focus();
   }
 });
}
