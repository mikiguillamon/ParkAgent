import {el,api,add,date,stamp,notice,error,states,describe} from './common.js';
const signals={single:'Una observación',agreement:'Respuestas coincidentes',conflict:'Respuestas contradictorias',different_sides:'Acera distinta o desconocida',unclear:'Respuesta inconcluyente'};
const kinds={different:'Los horarios difieren',tentative:'Posible diferencia con minutos mal formados',format:'Posible error de formato',unknown:'Texto sin interpretar'};
const reasons={left:'La primera fuente coincide',right:'La segunda fuente coincide',format:'Diferencia de formato',absent:'Ya no aparece en la fuente',uncertain:'Evidencia insuficiente',verified:'Comprobación interna completada',discarded:'Aviso descartado'};
const events={opened:'Detectado',changed:'Cambió la evidencia',absent:'Ausente en el corte',returned:'Detectado de nuevo',received:'Nueva observación',withdrawn:'Observación retirada',expired:'Observación caducada',review_due:'Revisión periódica',request_expired:'Pregunta caducada',request:'Pregunta disponible',take:'En revisión interna',archive:'Archivado',reopen:'Reabierto'};
const who={import:'Inventario',community:'Comunidad',clock:'Sistema',desk:'Equipo local',field:'Comprobación de campo'};
const clean=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
let rows=[],status='',current=decodeURIComponent(location.hash.slice(1)),sequence=0;
function link(node,text,url){
 const a=add(node,'a',text);a.href=url;return a;
}
function badge(node,row){add(node,'span',states[row.state],'badge '+row.state)}
function stats(){
 const box=el('counts');box.replaceChildren();
 for(const [key,text] of Object.entries({'':'Todos',...states})){
   const b=add(box,'button');
   add(b,'span',text);add(b,'strong',String(key?rows.filter(r=>r.state===key).length:rows.length));
   b.setAttribute('aria-pressed',String(status===key));
   b.onclick=()=>{status=key;notice('');stats();draw()};
 }
}
async function load(id=current){
 const data=await api('queue');rows=data.cases;
 el('stamp').textContent='Barcelona · DUM del '+date(data.snapshot.observed)+' · Uso local';
 const filter=el('filter'),known=new Set([...filter.options].map(o=>o.value));
 for(const r of rows)if(!known.has(r.category)){
   const signs=r.category.startsWith('sign:'),key=signs?'signs':r.category;
   const label={signs:'Señales por acera',norm_conflict:'Conflictos normativos',norm_change:'Cambios documentales'}[key]||r.label;
   if(!known.has(key)){filter.add(new Option(label,key));known.add(key)}
 }
 stats();draw(id);
}
function draw(id=''){
 const query=clean(el('search').value.trim()),type=el('filter').value;
 const filtered=rows.filter(r=>(!status||status===r.state)&&(!type||r.category===type||
    type===r.question?.kind||(type==='eligible'&&r.can_ask)||(type==='community'&&r.signal!=='none')||
    (type==='signs'&&r.category.startsWith('sign:'))||
    (type==='conflict'&&r.signal==='conflict'))&&clean([r.segment,r.area,r.address,r.id].join(' ')).includes(query));
 filtered.sort((a,b)=>Number(clean(b.segment)===query)-Number(clean(a.segment)===query));
 el('number').textContent=filtered.length+' '+(filtered.length===1?'expediente':'expedientes');
 const list=el('list');list.replaceChildren();
 for(const r of filtered){
   const b=add(list,'button','','place');b.dataset.key=r.id;
   const line=add(b,'div','','line');
   add(line,'small',r.label+' · '+r.segment);badge(line,r);
   add(b,'strong',r.address||(r.segment.startsWith('NORM-')?'Barcelona · normativa':'Zona '+r.segment));
   const mins=r.question?.minutes_per_week;
   add(b,'small',signals[r.signal]||(mins?mins+' min distintos por semana':r.area||'Sin barrio asignado'));
   b.onclick=()=>{notice('');select(r.id,true).catch(error)};
 }
 const first=filtered.find(r=>r.id===id)||filtered[0];
 if(first)select(first.id).catch(error);
 else{++sequence;el('detail').textContent='No hay casos con estos filtros.'}
}
async function select(id,scroll=false){
 const seq=++sequence;
 current=id;history.replaceState(null,'','#'+encodeURIComponent(id));
 const list=el('list');
 for(const b of list.children){
   const active=b.dataset.key===id;
   b.setAttribute('aria-current',String(active));
   if(active){
     const y=b.getBoundingClientRect().top-list.getBoundingClientRect().top;
     if(y<0||y+b.offsetHeight>list.clientHeight)list.scrollTop+=y;
   }
 }
 const r=await api('detail?id='+encodeURIComponent(id));
 if(seq!==sequence)return;
 render(r);
 if(scroll&&innerWidth<=820)el('detail').scrollIntoView();
}
function evidence(box,h){
 const pair=add(box,'div','','pair');
 for(const side of [h.issue.left,h.issue.right,...(h.issue.context||[])].filter(Boolean)){
   const panel=add(pair,'article'),meta=h.sources[side.source];
   const title=side.source+' · '+meta.name;
   if(/^https:\/\/(opendata-ajuntament\.barcelona\.cat|ajuntament\.barcelona\.cat|bcnroc\.ajuntament\.barcelona\.cat|w123\.bcn\.cat|www\.boe\.es|bop\.diba\.cat|areaverda\.cat|www\.saba\.es|aparcamentsbsm\.cat)\//.test(meta.url)){
     const a=link(panel,title,meta.url);a.target='_blank';a.rel='noopener noreferrer';
   }else add(panel,'strong',title);
   add(panel,'small',meta.publisher);
   add(panel,'p',side.value??'Sin valor comparable','value');
   add(panel,'small',meta.reference_kind+' · '+date(meta.reference));
   if(meta.retrieved_at)add(panel,'small','Descarga · '+(meta.retrieved_at.length===10?date(meta.retrieved_at):stamp(meta.retrieved_at)));
   if(meta.effective_at)add(panel,'small','Efecto publicado · '+date(meta.effective_at));
   if(meta.first_identical_period)add(panel,'small','CSV idéntico en '+meta.first_identical_period.replace('_',' '));
   if(side.record_id!=null)add(panel,'small','Registro '+side.record_id);
   if(side.registered)add(panel,'small','Alta del registro · '+date(side.registered));
   if(side.updated)add(panel,'small','Estado registrado · '+stamp(side.updated));
   if(side.aligned)add(panel,'small','Alineación a '+side.distance_m+' m · Acera por verificar');
   if(side.source==='BCN-TIP')add(panel,'small','Descripción general del tipo de señal');
   if(side.source==='B04'&&h.issue.issue==='area_sign'){
     const status=side.obsolete?'Código obsoleto o fin de zona':!side.reviewed?'Leyenda pendiente de contraste':!side.value?'Sin leyenda publicada':side.matches?'Coinciden las horas ordinarias con B02':'Horario o uso diferente o ambiguo';
     add(panel,'small',status+' · Tipo '+side.code+' · Soporte '+side.post);
   }
   if(side.alignment){
     const match={both:'Coinciden las horas',B02:'Mismas horas que B02',B08:'Mismas horas que B08',neither:'Horario distinto',unreadable:'Excepción o texto sin interpretar'};
     add(panel,'small',match[side.alignment]+' · '+side.distance_m+' m · Acera por verificar');
   }
   if(side.document){
     const details=add(panel,'details');
     add(details,'summary','Fuente y afirmaciones');
     add(details,'p',JSON.stringify(side.document,null,2));
   }
 }
 if(h.issue.context)add(box,'small','Los registros próximos no identifican el lado ni el alcance del panel.');
 const key=h.issue.newest_reference;
 if(h.issue.newest_download)add(box,'small','Descarga posterior en '+h.issue.newest_download);
 add(box,'small',(key?'Referencia posterior en '+key:'Sin dos referencias comparables')+' · Vigencia sin confirmar');
 if(h.issue.note){
   const result={moved:'Cambió la geometría del tramo',uncertain:'Lectura o contraste incompletos',same_hours:'Coinciden las franjas de ese día',different:'Las franjas de ese día difieren'};
   add(box,'p',result[h.issue.comparison]+' · Comparación del horario principal B02. Falta validar la acera y el alcance de la señal.','note');
 }
}
function render(r){
 const box=el('detail');box.replaceChildren();
 const line=add(box,'div','','line');
 add(line,'span',[r.area,'ID '+r.segment,r.label].filter(Boolean).join(' · '),'label');badge(line,r);
 add(box,'h2',r.address||(r.segment.startsWith('NORM-')?'Barcelona · normativa':'Zona '+r.segment));
 if(!r.present)add(box,'p','La discrepancia no aparece en el último corte. Comprueba el motivo.','note');
 const q=r.question,h=r.history[0];
 if(q)add(box,'p',kinds[q.kind]+(q.day?' · Revisar '+q.days.join(', '):''),'note');
 if(h){
   evidence(box,h);
   const actions=add(box,'div','','links');
   if(r.segment.startsWith('P-')){
     link(actions,'Comunidad · Avisar de un cambio','/comunidad?aviso=1&tramo='+r.segment);
     if(!['parking_access','parking_location'].includes(r.category))link(actions,'Consultar parking','/?tramo='+r.segment);
   }else if(r.category==='season_area'||r.category.startsWith('sign:')){
     link(actions,'Consultar tramo','/?tramo='+r.segment);
   }else if((['area_csv','area_zip'].includes(r.category)&&/^\d+$/.test(r.segment))||['blue_hours_only','dum_reservation','reservation_overlap','area_sign','area_map','area_map_hours'].includes(r.category)){
     link(actions,'Consultar tramo','/?tramo='+r.segment);
   }else if(!/^(AREA|NORM|L|EV|FEST)-/.test(r.segment)){
   link(actions,'Ver en el comparador','/discrepancias.html#'+r.segment);
   if(["la Dreta de l'Eixample","Sant Gervasi - Galvany"].includes(r.area))link(actions,'Ver en el mapa','/mapa.html#'+r.segment);
   }
   if(document.body.hasAttribute('data-signs')&&r.present&&/^\d+$/.test(r.segment))link(actions,'Comprobar señal','/senales?tramo='+r.segment);
 }
 if(r.observations.length){
   add(box,'h3',signals[r.signal]);
   for(const o of r.observations){
     add(box,'strong',describe(o));
     add(box,'small','Comunidad · '+stamp(o.observed)+' · Caduca el '+stamp(o.expires));
   }
 }
 const section=add(box,'section','','steps');
 add(section,'h3','Revisión interna');
 if(r.due)add(section,'p',(r.state==='field'?'Pregunta disponible hasta el ':'Próxima revisión el ')+stamp(r.due));
 if(r.can_ask&&r.state!=='archived'){
   add(section,'p','¿Qué indica la señal de carga y descarga para el '+q.day+'?');
   if(r.state==='field')link(section,'Ver pregunta en Comunidad →','/comunidad?tramo='+r.segment);
 }
 const controls=add(section,'div','','controls');
 function action(name,text,primary=false,reason=null){
   const b=add(controls,'button',text,primary?'primary':'');
   b.onclick=async()=>{
     b.disabled=true;
     try{
       const res=await api('decision',{id:r.id,revision:r.revision,action:name,reason:reason?.value||''});
       await load(res.id);
       notice(name==='request'?'Pregunta disponible en Comunidad durante 7 días. No se envió ningún mensaje.':'Revisión actualizada. Las reglas no han cambiado.');
     }catch(e){b.disabled=false;error(e)}
   };
 }
 if(r.state==='archived')action('reopen','Reabrir',true);
 else{
   if(r.state!=='checking')action('take',r.state==='field'?'Retirar pregunta y revisar':'Empezar revisión',true);
   if(r.state!=='field'&&r.can_ask)action('request','Pedir comprobación local',r.state==='checking');
   if(r.state==='checking'){
     const choice=add(controls,'select');choice.setAttribute('aria-label','Motivo de archivo');
     choice.add(new Option('Motivo de archivo',''));
     for(const [key,text] of Object.entries(reasons)){
       if((key==='left'||key==='right')&&h?.issue[key]?.value==null)continue;
       choice.add(new Option(text,key));
     }
     action('archive','Archivar',false,choice);
   }
 }
 add(section,'small','Las peticiones se muestran solo en Comunidad en este equipo. Archivar no aprueba una regla.');
 const log=add(box,'details');
 add(log,'summary','Historial · '+r.history.length+(r.history.length===1?' contraste':' contrastes')+' · '+r.events.length+(r.events.length===1?' evento':' eventos'));
 for(const e of r.events){
   add(log,'p',[stamp(e.at),who[e.actor],events[e.action]||e.action,reasons[e.reason]||signals[e.reason]||e.reason,'v'+e.generation,e.version?.slice(0,12)].filter(Boolean).join(' · '));
 }
 for(const item of r.history){
   const part=add(log,'details');
   add(part,'summary',(item.issue.note?'Visita '+date(item.issue.note.date):'Corte '+date(item.observed))+' · '+item.version.slice(0,12));
   add(part,'small','Incorporado el '+stamp(item.recorded)+' · '+(item.location[0]||r.segment));
   evidence(part,item);
   for(const [key,source] of Object.entries(item.sources))add(part,'small',key+(source.retrieved_at?' · Descarga '+stamp(source.retrieved_at):' · Apunte local')+' · SHA-256 '+source.sha256);
 }
}
el('refresh').onclick=()=>load().catch(error);
el('filter').onchange=el('search').oninput=()=>{notice('');draw()};
el('clear').onclick=()=>{el('filter').value=el('search').value=status='';stats();notice('');draw()};
window.addEventListener('pageshow',e=>{if(e.persisted)load().catch(error)});
if(current&&!current.includes(':'))el('search').value=current;
load().catch(error);
