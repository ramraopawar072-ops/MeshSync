"use strict";
const $=id=>document.getElementById(id);
const icons={grid:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",database:"M4 6c0-4 16-4 16 0v12c0 4-16 4-16 0z M4 6c0 4 16 4 16 0 M4 12c0 4 16 4 16 0",pulse:"M2 12h5l3-8 4 16 3-8h5",settings:"M4 6h16 M4 12h16 M4 18h16 M8 3v6 M16 9v6 M10 15v6",play:"M8 5l12 7-12 7z"};
document.querySelectorAll("[data-icon]").forEach(el=>{el.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+icons[el.dataset.icon]+'"/></svg>';});
let state=null,selected=0,busy=false,page="overview",simpleMode=false;
const names={overview:"Overview",sensors:"Sensor data",diagnostics:"Diagnostics",settings:"Experiment settings"};
const nodeName=i=>"N"+String(i).padStart(2,"0");
const safe=x=>String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt=x=>x==null?"—":Number(x).toLocaleString("en-US",{maximumFractionDigits:1});
const percent=x=>x==null?"—":fmt(x)+"%";
function pageTo(next){if(!names[next])return;page=next;document.querySelectorAll(".page").forEach(el=>el.hidden=el.id!==next);document.querySelectorAll(".nav").forEach(el=>{const active=el.dataset.page===next;el.classList.toggle("active",active);if(active)el.setAttribute("aria-current","page");else el.removeAttribute("aria-current");});$("crumb").textContent=names[next];window.scrollTo(0,0);}
function metric(label,value,caption,good=false){return '<div class="metric"><div class="metric-label">'+safe(label)+'</div><div class="metric-value'+(good?' good':'')+'">'+safe(value)+'</div><div class="metric-caption">'+safe(caption)+'</div></div>';}
function status(){const m=state.metrics,n=state.nodes.length;
 if(!m.nodes_online)return ["warning","All nodes offline","Recover a node to resume collecting readings."];
 if(state.components>1)return ["warning","Network disconnected","Online devices can exchange readings only within their connected group."];
 if(m.nodes_online<n)return ["warning","Node offline","Bring offline devices back before synchronizing."];
 if(m.all_replicas_converged)return ["success","Fully synchronized","Every device has the same data."];
 if(!state.total)return ["","Ready to collect","Generate readings to begin, or run the full demo."];
 return ["","Data exchange in progress","Synchronize to exchange readings and reconcile replica state."];
}
let target=4,showTraffic=true,showRoute=false,selectedLink="";
function routeBetween(source,destination){
 if(source===destination||!state.nodes[source]?.online||!state.nodes[destination]?.online)return [];
 const queue=[[source]],seen=new Set([source]);
 while(queue.length){const path=queue.shift(),last=path[path.length-1];if(last===destination)return path;
  const neighbors=state.edges.filter(e=>e.active&&(e.a===last||e.b===last)).map(e=>e.a===last?e.b:e.a).sort((a,b)=>a-b);
  for(const next of neighbors){if(!seen.has(next)){seen.add(next);queue.push([...path,next]);}}
 }return [];
}
function map(){
 const ns=state.nodes,half=Math.floor(ns.length/2),w=660,h=450;
 const count=ns.length,web=state.config.topology==="web",mesh=state.config.topology==="mesh";
 const small=simpleMode&&(ns.length===4||ns.length===6),four=ns.length===4;
 const points=ns.map(n=>{
  if(small){
   const layout=four?(state.split?[[130,155],[130,310],[530,310],[530,155]]:[[90,225],[330,90],[570,225],[330,360]]):(state.split?[[95,225],[235,110],[235,340],[425,340],[425,110],[565,225]]:[[90,225],[245,90],[245,360],[415,360],[415,90],[570,225]]);
   return {x:layout[n.id][0],y:layout[n.id][1]};
  }
  if(state.split){
   const left=n.id<half,ids=ns.filter(m=>(m.id<half)===left),index=ids.findIndex(m=>m.id===n.id);
   const angle=-Math.PI/2+index*2*Math.PI/ids.length;
   return {x:(left?165:495)+106*Math.cos(angle),y:247+140*Math.sin(angle)};
  }
  if(web&&state.positions){const [x,y]=state.positions[n.id];return {x,y};}
  if(!mesh){const angle=-Math.PI/2+n.id*2*Math.PI/count;return {x:330+236*Math.cos(angle),y:237+169*Math.sin(angle)};}
  const outer=n.id<half,number=outer?half:count-half,index=outer?n.id:count-1-n.id;
  const angle=-Math.PI/2+(index*2*Math.PI/number)+(outer?0:Math.PI/number*.72);
  return {x:330+(outer?240:111)*Math.cos(angle),y:237+(outer?169:82)*Math.sin(angle)};
 });
 const groupColors=["#252528","#3d6bb6","#805ca7","#986619"];
 const divided=state.components>1||state.split;
 const routing=(!simpleMode||state.guided)?state.routing:null;
 const previewPath=showRoute&&!simpleMode?routeBetween(selected,target):[];
 const path=routing?routing.path:previewPath;
 const routeEdges=new Set(path.slice(1).map((id,i)=>[path[i],id].sort((a,b)=>a-b).join("-")));
 const edgeKey=(a,b)=>[a,b].sort((a,b)=>a-b).join("-");
 let parts='<defs><marker id="trafficArrow" markerUnits="userSpaceOnUse" viewBox="0 0 7 7" markerWidth="8" markerHeight="8" refX="6" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7Z" fill="#4674cf"/></marker><marker id="routeArrow" markerUnits="userSpaceOnUse" viewBox="0 0 6 6" markerWidth="12" markerHeight="12" refX="5" refY="3" orient="auto"><path d="M0 0 L6 3 L0 6Z" fill="#ad7627"/></marker></defs>';
 if(state.split){
  parts+='<rect x="18" y="16" width="294" height="418" rx="12" fill="#f1f1f3" stroke="#d3d3d8"/><rect x="348" y="16" width="294" height="418" rx="12" fill="#edf3fb" stroke="#d4e2f7"/><path d="M330 55 V420" stroke="#bd6570" stroke-width="1.5" stroke-dasharray="4 7"/><text x="165" y="43" text-anchor="middle" class="map-heading">Group 1</text><text x="495" y="43" text-anchor="middle" class="map-heading">Group 2</text>';
 }else{
  parts+='<text x="24" y="26" class="map-heading">'+(divided?"Network has isolated groups":web?"Interconnected web":mesh?"Ladder mesh":"Ring topology")+'</text><text x="636" y="26" text-anchor="end" class="map-heading map-count">'+state.edges.filter(e=>e.active).length+' active links</text>';
 }
 for(const e of state.edges){
  const p=points[e.a],q=points[e.b],key=edgeKey(e.a,e.b),active=e.active,highlight=routeEdges.has(key);
  parts+='<line data-link="'+e.a+'-'+e.b+'" x1="'+p.x+'" y1="'+p.y+'" x2="'+q.x+'" y2="'+q.y+'" stroke="'+(!active?'#c26772':highlight?(small?"#4674cf":"#ad7627"):'#99999e')+'" stroke-width="'+(highlight?(small?6:4):small?4:2)+'" '+(active?'':'stroke-dasharray="5 6" opacity=".66"')+'/>';
  if(!active&&!state.split){const x=(p.x+q.x)/2,y=(p.y+q.y)/2;parts+='<circle cx="'+x+'" cy="'+y+'" r="10" fill="#fff5f5" stroke="#c26772"/><path d="M'+(x-3.5)+' '+(y-3.5)+' l7 7 M'+(x+3.5)+' '+(y-3.5)+' l-7 7" stroke="#b44955" stroke-width="2" stroke-linecap="round"/>';}
 }
 if(showTraffic&&!routing&&!simpleMode){const counts=new Map();for(const {a,b} of state.in_flight){if(!state.edges.some(e=>e.active&&edgeKey(e.a,e.b)===edgeKey(a,b)))continue;const k=a+"-"+b;counts.set(k,(counts.get(k)||0)+1);}
 for(const [key,count] of counts){const [a,b]=key.split("-").map(Number),p=points[a],q=points[b],dx=q.x-p.x,dy=q.y-p.y,len=Math.hypot(dx,dy),ox=-dy/len*3.5,oy=dx/len*3.5;
  const x=p.x+dx*.42+ox,y=p.y+dy*.42+oy,ex=p.x+dx*.58+ox,ey=p.y+dy*.58+oy;
  parts+='<g class="packet-flow"><title>'+count+' queued message(s): '+nodeName(a)+' to '+nodeName(b)+'</title><line x1="'+x+'" y1="'+y+'" x2="'+ex+'" y2="'+ey+'" stroke="#4674cf" stroke-width="1.6" marker-end="url(#trafficArrow)"/></g>';
 }}
 if((showRoute||routing)&&path.length&&!routing){for(let i=1;i<path.length;i++){const p=points[path[i-1]],q=points[path[i]],dx=q.x-p.x,dy=q.y-p.y;parts+='<line x1="'+(p.x+dx*.3)+'" y1="'+(p.y+dy*.3)+'" x2="'+(p.x+dx*.7)+'" y2="'+(p.y+dy*.7)+'" stroke="#ad7627" stroke-width="3.5" marker-end="url(#routeArrow)"/>';}}
 if(routing){
  const trace=routing.trace||[],arrivals=trace.filter(e=>e.status==="arrived"),last=trace[trace.length-1];
  for(const e of (routing.phase==="failed"&&routing.original_dropped?[]:arrivals)){const p=points[e.a],q=points[e.b];parts+='<line x1="'+p.x+'" y1="'+p.y+'" x2="'+q.x+'" y2="'+q.y+'" stroke="#24603c" stroke-width="4.5" stroke-linecap="round"/>';}
  if(last&&last.status==="queued"&&!["ready_fail","failed","blocked"].includes(routing.phase)){const p=points[last.a],q=points[last.b],dx=q.x-p.x,dy=q.y-p.y;parts+='<line x1="'+(p.x+dx*.25)+'" y1="'+(p.y+dy*.25)+'" x2="'+(p.x+dx*.75)+'" y2="'+(p.y+dy*.75)+'" stroke="#4674cf" stroke-width="4" marker-end="url(#trafficArrow)"/><circle class="tracked-packet" cx="'+(p.x+dx*.5)+'" cy="'+(p.y+dy*.5)+'" r="8" fill="#4674cf" stroke="white" stroke-width="2">'+(!window.matchMedia("(prefers-reduced-motion: reduce)").matches?'<animate attributeName="cx" from="'+(p.x+dx*.18)+'" to="'+(p.x+dx*.82)+'" dur=".75s" fill="freeze"/><animate attributeName="cy" from="'+(p.y+dy*.18)+'" to="'+(p.y+dy*.82)+'" dur=".75s" fill="freeze"/>':'')+'</circle>';}
 }
 for(const n of ns){
  const p=points[n.id],color=n.online?groupColors[n.group%groupColors.length]:"#b44955",isSelected=selected===n.id,isTarget=routing?(routing.target===n.id||routing.source===n.id):showRoute&&target===n.id,onPath=path.includes(n.id);
  const label=small?(four?["A","B","D","C"][n.id]:String.fromCharCode(65+n.id)):simpleMode?String(n.id+1):nodeName(n.id),sub=n.online?n.known+" / "+state.total:n.known+" saved",r=simpleMode?(small?(four?35:29):ns.length>14?16:26):ns.length>14?14:20,progress=state.total?Math.min(1,n.known/state.total):0,circumference=2*Math.PI*(r+5),accent=onPath?"#ad7627":color;
  parts+='<g class="node" role="'+(simpleMode?"img":"button")+'" tabindex="'+(simpleMode?-1:0)+'" data-node="'+n.id+'" aria-label="'+label+', '+(n.online?"online":"offline")+', '+n.known+' readings" aria-pressed="'+isSelected+'"><title>'+label+' · '+(n.online?"Online":"Offline")+' · '+sub+' readings</title>';
  if(!simpleMode&&(isSelected||isTarget))parts+='<circle cx="'+p.x+'" cy="'+p.y+'" r="'+(r+9)+'" fill="none" stroke="'+accent+'" stroke-width="1.5" stroke-dasharray="3 4"/>';
  if(!simpleMode)parts+='<circle cx="'+p.x+'" cy="'+p.y+'" r="'+(r+5)+'" fill="none" stroke="#dcdce0" stroke-width="2.5"/>';
  if(progress>0&&!simpleMode)parts+='<circle cx="'+p.x+'" cy="'+p.y+'" r="'+(r+5)+'" fill="none" stroke="'+color+'" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="'+(circumference*progress)+' '+circumference+'" transform="rotate(-90 '+p.x+' '+p.y+')"/>';
  parts+='<circle class="node-shape" cx="'+p.x+'" cy="'+p.y+'" r="'+r+'" fill="'+(n.online?color:"#fff1f1")+'" stroke="'+(n.online?"#ffffff":color)+'" stroke-width="2"/><text x="'+p.x+'" y="'+(p.y+4)+'" text-anchor="middle" font-size="'+(small?24:simpleMode?18:ns.length>14?10:12)+'" font-weight="750" fill="'+(n.online?"white":color)+'" pointer-events="none">'+label+'</text>';
  parts+='<rect class="reading-label-bg" x="'+(p.x-30)+'" y="'+(p.y+r+8)+'" width="60" height="17" rx="5" fill="#ffffff" fill-opacity=".95"/><text x="'+p.x+'" y="'+(p.y+r+20)+'" text-anchor="middle" class="web-reading" pointer-events="none">'+sub+'</text>';
  if(simpleMode){
   const role=(!state.partition_demo&&(!state.guided||state.guided.stage<=5))?(!n.online?"Broken":n.id===0?"Sender":n.id===(small?(four?2:5):8)?"Receiver":""):"";
   if(role)parts+='<text class="simple-node-role" x="'+p.x+'" y="'+(p.y+r+15)+'" text-anchor="middle" fill="'+(!n.online?"#b44955":"#37373b")+'" font-size="13" font-weight="700">'+role+'</text>';
  }
  if(routing?.phase==="ready_fail"&&n.id===routing.relay)parts+='<circle cx="'+(p.x+25)+'" cy="'+(p.y-25)+'" r="10" fill="#4674cf" stroke="white" stroke-width="3"/>';
  if(!n.online)parts+='<circle cx="'+(p.x+r-1)+'" cy="'+(p.y-r+1)+'" r="6" fill="#b44955" stroke="white" stroke-width="1.5"><title>Offline</title></circle>';
  parts+='</g>';
 }
 $("topology").classList.toggle("dense",ns.length>12);
 $("topology").innerHTML='<svg viewBox="0 0 '+w+' '+h+'" role="group" aria-label="Interactive network topology with local reading counts">'+parts+'</svg>';
 $("group-label").textContent=(web?"Web":mesh?"Ladder mesh":"Ring")+" · "+state.edges.filter(e=>e.active).length+"/"+state.edges.length+" links";
 const opts=state.edges;
 if(!opts.some(e=>e.a+"-"+e.b===selectedLink))selectedLink=opts[0].a+"-"+opts[0].b;
 $("link-select").innerHTML=opts.map(e=>'<option value="'+e.a+'-'+e.b+'" '+(selectedLink===e.a+"-"+e.b?"selected":"")+'>'+nodeName(e.a)+' ↔ '+nodeName(e.b)+(e.disabled?" · disabled":!e.active?" · unavailable":"")+'</option>').join("");
 const chosen=opts.find(e=>e.a+"-"+e.b===selectedLink);
 $("link-action").textContent=chosen.disabled?"Restore connection":"Disable connection";
 $("link-explanation").textContent=state.components>1?"The network contains "+state.components+" isolated groups.":state.config.topology!=="ring"?"Multiple peer links provide alternate routes if a connection fails.":"The ring can route in either direction.";
 const missing=ns.filter(n=>!n.online).length;
 $("mesh-explanation").textContent=state.split?"Dashed red lines are broken connections. Each group can still collect data.":state.components>1?"Some nodes are isolated by failures. Nodes in the same connected group can still exchange information.":missing?"Offline nodes cannot send or receive. Other connected nodes continue working.":state.edges.some(e=>e.disabled)?"A connection is disabled. Explore a route to see how traffic can use the remaining links.":state.metrics.all_replicas_converged?"All devices now hold the same readings.":state.total?"Numbers under nodes show readings stored / total. The outer ring shows progress.":"Each sensor stores its own readings. Add a step to see messages move along the links.";
 if(!ns.some(n=>n.id===target)||target===selected)target=ns.find(n=>n.id!==selected)?.id??0;
 $("route-target").innerHTML=ns.filter(n=>n.id!==selected).map(n=>'<option value="'+n.id+'" '+(n.id===target?"selected":"")+'>'+nodeName(n.id)+(n.online?"":" (offline)")+'</option>').join("");
 $("route-target").disabled=!showRoute;
 $("route-info").hidden=!showRoute;
 $("route-info").innerHTML=!showRoute?"":previewPath.length?'<strong>'+previewPath.map(nodeName).join(" → ")+'</strong><span>'+ (previewPath.length-1)+' hops · preview of a reachable path, not a sent packet.</span>':'<strong>No available path · '+nodeName(selected)+' → '+nodeName(target)+'</strong><span>Restore offline nodes or broken connections to reach the destination.</span>';
}
function eventList(events){if(!events.length)return '<p class="empty">No events yet. Add a step to begin.</p>';return events.slice().reverse().map(([t,msg])=>'<div class="event"><i class="'+(/drop|offline|partition/i.test(msg)?"warn":"")+'"></i><span>'+safe(msg)+'</span><time>STEP '+t+'</time></div>').join("");}
function chart(){const rows=state.history,w=530,h=210,l=40,r=16,t=15,b=28,dx=w-l-r,dy=h-t-b,max=Math.max(1,...rows.map(x=>x.tick));const x=i=>l+i/max*dx,y=v=>t+(100-v)/100*dy;let out="";
 for(const v of [0,25,50,75,100])out+='<line x1="'+l+'" y1="'+y(v)+'" x2="'+(w-r)+'" y2="'+y(v)+'" stroke="#e5e5e8" stroke-dasharray="'+(v===100?"4 4":"0")+'"/><text x="'+(l-8)+'" y="'+(y(v)+3)+'" text-anchor="end" font-size="10" fill="#64646b">'+v+'%</text>';
 for(let i=0;i<=4;i++){const v=Math.round(max*i/4);if(i&&v===Math.round(max*(i-1)/4))continue;out+='<text x="'+x(v)+'" y="'+(h-8)+'" text-anchor="middle" font-size="10" fill="#64646b">'+v+'</text>';}
 const path=rows.map((v,i)=>(i?"L":"M")+x(v.tick)+" "+y(v.coverage)).join(" ");if(rows.length>1)out+='<path d="'+path+' L'+x(rows[rows.length-1].tick)+' '+y(0)+' L'+x(rows[0].tick)+' '+y(0)+' Z" fill="#eeeeef"/><path d="'+path+'" fill="none" stroke="#252528" stroke-width="2.5" stroke-linejoin="round"/>';
 const last=rows[rows.length-1];if(last)out+='<circle cx="'+x(last.tick)+'" cy="'+y(last.coverage)+'" r="4" fill="#252528" stroke="white" stroke-width="1.5"/>';
 state.events.filter(e=>e[1]==="Network partitioned"||e[1]==="Network reconnected").slice(-4).forEach(([tick,msg])=>{out+='<line x1="'+x(tick)+'" y1="'+t+'" x2="'+x(tick)+'" y2="'+y(0)+'" stroke="#b87b24" stroke-dasharray="4 4"/><text x="'+Math.min(x(tick)+5,w-67)+'" y="'+(t+13)+'" font-size="9" fill="#85571b">'+(msg==="Network partitioned"?"Split":"Reconnected")+'</text>';});
 $("chart").innerHTML='<svg viewBox="0 0 '+w+' '+h+'" role="img" aria-label="Reading coverage over simulation steps">'+out+'</svg>';
 $("chart-value").textContent=state.total?percent(state.metrics.coverage_percent):"—";
}
function selectNode(id){if(!state.nodes.some(n=>n.id===id))return;selected=id;if(target===selected)target=state.nodes.find(n=>n.id!==selected).id;map();renderSelected();renderReadings();renderRouting();}
function renderSelected(){const n=state.nodes.find(n=>n.id===selected);$("node-inspect").innerHTML='<div><strong>'+nodeName(n.id)+' · '+(n.online?"Online":"Offline")+'</strong><small>Temperature '+(n.temperature==null?"—":fmt(n.temperature)+" °C")+' · Battery '+percent(n.battery)+'</small></div><div class="node-count">'+n.known+' / '+state.total+'<small>readings stored</small></div>';
 $("node-action").textContent=n.online?"Take "+nodeName(n.id)+" offline":"Recover "+nodeName(n.id);$("sensor-select").value=String(selected);$("node-fail-select").value=String(selected);}
function renderReadings(){const n=state.nodes.find(n=>n.id===selected);$("readings-title").textContent="Local readings · "+nodeName(n.id);$("reading-table").innerHTML=n.readings.length?n.readings.slice().reverse().map(r=>'<tr><td>'+nodeName(r[0])+'</td><td>'+r[1]+'</td><td>'+fmt(r[2])+' °C</td><td>'+percent(r[3])+'</td><td>'+percent(r[4])+'</td></tr>').join(""):'<tr><td colspan="5">No readings stored yet.</td></tr>';}
const presentationStages=[
 {title:"Normal operation",short:"Connected",explain:"Each node has local storage. The devices exchange readings through the web of connections.",say:"Our network does not need a central synchronization server. Each sensor stores its own data and shares it with neighboring devices.",next:"Simulate network failure"},
 {title:"Network failure",short:"Disconnected",explain:"The web splits into two isolated groups. One sensor goes offline. The remaining devices continue collecting data.",say:"Even when communication fails, working nodes continue to collect and store data. The groups now have different copies of the information.",next:"Restore connections"},
 {title:"Reconnection",short:"Reconnected",explain:"The broken connections and offline device are restored. Previously saved data is retained, but missing updates still need to be exchanged.",say:"Restoring the network does not automatically make the data identical. We now use CRDT merging to reconcile the missing readings.",next:"Synchronize using CRDTs"},
 {title:"Synchronization result",short:"Synchronized",explain:"Nodes exchange their stored states without generating additional readings. CRDT rules merge updates deterministically.",say:"Our experiment shows how data can converge without a central conflict-resolution authority when connectivity and message delivery allow it.",next:""}
];
let hopTimer=null;
function renderRouting(){
 const r=state.routing,live=r?.mode==="interactive";
 $("routing-panel").hidden=!live;$("routing-trace").hidden=!live;
 $("routing-start").textContent=live?"Node simulation active":"Node simulation";
 $("routing-start").disabled=busy||live;
 if(!live)return;
 const opts=state.nodes.map(n=>'<option value="'+n.id+'">'+nodeName(n.id)+(n.online?"":" · Offline")+'</option>').join("");
 for(const [id,v] of [["live-source",r.source],["live-target",r.target],["live-node",selected]]){
  $(id).innerHTML=opts;$(id).value=String(v);
  $(id).disabled=busy||(id!=="live-node"&&r.phase==="sending");
 }
 const node=state.nodes.find(n=>n.id===selected);
 $("live-toggle").textContent=(node.online?"Take ":"Restore ")+nodeName(node.id)+(node.online?" offline":"");
 $("live-toggle").disabled=busy;
 $("live-restore-all").disabled=busy||state.nodes.every(n=>n.online);
 $("live-send").disabled=busy||r.phase==="sending"||!r.available_path.length;
 $("live-send").textContent=r.phase==="sending"?"Message travelling…":"Send message";
 const name=p=>p.length?p.map(nodeName).join(" → "):"No available route";
 const changed=r.previous_path.length&&r.previous_path.join(",")!==r.available_path.join(",");
 $("live-route").innerHTML='<span>AVAILABLE ROUTE</span><strong>'+safe(name(r.available_path))+'</strong><small>'+ (r.available_path.length?(r.available_path.length-1)+" hops":"Restore a node to reconnect")+'</small>';
 $("live-status").textContent=state.notice;
 const trace=r.trace||[],hops=trace.filter(e=>e.status==="arrived").length;
 $("routing-trace").innerHTML=(changed?'<div><strong>Previous route</strong><span>'+safe(name(r.previous_path))+'</span></div>':'')+'<div><strong>Available route</strong><span>'+safe(name(r.available_path))+'</span></div><div><strong>Message</strong><span>'+safe(r.phase==="sending"?hops+" hops completed":r.phase==="delivered"?"Delivered":r.phase==="dropped"?"Dropped":r.phase==="blocked"?"Unreachable":"Ready")+'</span></div>';
}
function scheduleHop(){
 clearTimeout(hopTimer);
 if(state?.routing?.mode==="interactive"&&state.routing.phase==="sending"){
  hopTimer=setTimeout(()=>{if(busy){scheduleHop();return;}request({action:"interactive_next"});},900);
 }
}
function renderGroupComparison(){
 const pd=state.partition_demo,c=state.comparison,stage=pd?.stage||"ready";
 $("partition-state").textContent={ready:"Ready",normal:"Connected",split:"Disconnected",reconnected:"Connected · data differs",merged:state.metrics.all_replicas_converged?"Synchronized":"Incomplete"}[stage];
 const blocked=busy||!!state.presentation;
 const routingInProgress=state.routing&&(state.routing.mode==="interactive"||!["delivered","recovered"].includes(state.routing.phase));
 const allowed={normal:state.routing?.mode!=="interactive",split:!state.split&&!routingInProgress,reconnect:stage==="split",merge:stage==="reconnected"};
 document.querySelectorAll("[data-partition]").forEach(b=>{
  const action=b.dataset.partition;
  b.disabled=blocked||!allowed[action];
  b.classList.toggle("primary",action===({ready:"normal",normal:"split",split:"reconnect",reconnected:"merge",merged:"normal"}[stage])&&!b.disabled);
 });
 const name=ids=>ids.map(i=>simpleMode?String.fromCharCode(65+i):nodeName(i)).join(", ");
 function group(title,ids,count,only,samples,color){
  const examples=samples.map(x=>'<span class="sample-chip">'+safe(x)+'</span>').join("");
  return '<div class="group-data '+color+'"><div class="group-heading"><strong>'+title+'</strong><span>Nodes '+name(ids)+'</span></div><div class="group-count">'+count+' <small>readings</small></div><div class="group-bar"><span class="common-segment" data-count="'+c.shared+'"></span><span class="unique-segment" data-count="'+only+'"></span></div><p>'+c.shared+' shared · '+only+' only in this group</p>'+(examples?'<div class="sample-list">'+examples+'</div>':'')+'</div>';
 }
 $("group-comparison").innerHTML=group("Group 1",c.left_nodes,c.left,c.left_only,c.left_samples,"group-one")+group("Group 2",c.right_nodes,c.right,c.right_only,c.right_samples,"group-two");
 document.querySelectorAll(".group-bar span").forEach(el=>{el.style.flexGrow=Number(el.dataset.count);el.hidden=Number(el.dataset.count)===0;});
 $("partition-explain").textContent=stage==="split"?"Each group keeps its own new readings. The exclusive counts show how many readings have yet to cross the split.":stage==="reconnected"?"The links are back, but the readings are still different. Merge data to exchange the missing readings.":stage==="merged"?(state.metrics.all_replicas_converged?"Every node now contains all "+state.total+" unique readings. CRDT merging preserved both groups’ data.":"Full agreement has not yet been reached."):stage==="normal"?(pd.baseline_converged?"Both groups know the same initial readings. Split them to see independent updates.":"Initial synchronization did not reach full agreement. Check packet loss and latency settings."):"Group totals count unique readings stored by the nodes in each half of the network. Start a baseline to compare group totals before and after a split.";
}
function renderPresentation(){
 const p=state.presentation,active=!!p;
 $("presentation-panel").hidden=!active;
 $("manual-controls").hidden=active||!!state.routing;
 $("presentation-progress").hidden=!active;
 $("presentation-results").hidden=!active;
 $("presentation-start").textContent=active?"Restart presentation":"Start presentation";
 if(!active)return;
 const stage=p.stage,info=presentationStages[stage-1],latest=p.snapshots[p.snapshots.length-1];
 $("presentation-progress").innerHTML=presentationStages.map((s,i)=>'<div class="presentation-step '+(i+1===stage?"current":i+1<stage?"done":"")+'"><span>'+(i+1)+'</span><strong>'+safe(i===3&&stage===4&&!latest.converged?"Result":s.short)+'</strong></div>').join("");
 $("presentation-kicker").textContent="STAGE "+stage+" OF 4";
 $("presentation-title").textContent=info.title;
 $("presentation-explain").textContent=info.explain;
 $("presentation-say").textContent=stage===4?(latest.converged?"All nodes now have identical CRDT states. Compare the unchanged reading count with the coverage gained after reconnection.":"The recovery attempt reached its time limit. Convergence needs enough successful message exchanges after the network is restored."):info.say;
 const values=latest.known,min=Math.min(...values),max=Math.max(...values);
 $("presentation-evidence").innerHTML='<span>OBSERVED IN THIS RUN</span><strong>'+latest.online+'/'+state.nodes.length+' devices online</strong><strong>'+percent(latest.coverage)+' data coverage</strong><small>'+min+'–'+max+' readings per device · '+latest.total+' unique readings</small>';
 $("presentation-next").hidden=stage===4;
 $("presentation-next").textContent=info.next;
 const columns=p.snapshots.map(x=>'<div><span>'+safe(x.stage===4&&!x.converged?"Incomplete":presentationStages[x.stage-1].short)+'</span><strong>'+percent(x.coverage)+'</strong><small>'+x.online+'/'+state.nodes.length+' online · '+x.total+' readings</small></div>').join("");
 $("presentation-results").innerHTML='<div class="panel-head"><div><h2>Experiment results</h2><p>Actual measurements from each completed stage. Coverage is the average data known by online nodes.</p></div></div><div class="presentation-comparison">'+columns+'</div>'+(stage===4?'<p class="presentation-conclusion">'+(latest.converged?'Full CRDT convergence in '+p.recovery_ticks+' simulation steps after reconnection.':'Full convergence was not reached within 100 simulation steps.')+'</p>':'');
}
function render(){if(!state)return;const m=state.metrics,ns=state.nodes;if(!ns.some(n=>n.id===selected))selected=0;
 $("step").textContent="STEP "+String(m.ticks).padStart(2,"0");$("connection").innerHTML="<i></i> Local engine";
 const [cl,title,detail]=status();$("alert").className="status-strip "+cl;$("alert").innerHTML='<strong>'+safe(title)+'</strong><span class="status-detail">'+safe(detail)+'</span>';
 $("alert").title=state.notice;
 $("metrics").innerHTML=metric("Nodes online",m.nodes_online+" / "+ns.length,"Devices available")+metric("Total readings",fmt(state.total),"Unique readings across all devices")+metric("Data shared",state.total?percent(m.coverage_percent):"—","Average data known by online devices",m.all_replicas_converged);
 if(target===selected||!ns.some(n=>n.id===target))target=ns.find(n=>n.id!==selected).id;map();$("partition").textContent=state.split?"Reconnect groups":"Disconnect groups";$("sync").disabled=m.nodes_online!==ns.length||state.components!==1||busy;
 $("sync-hint").textContent=m.nodes_online!==ns.length?"Recover offline nodes first.":state.components!==1?"Reconnect the network first.":m.all_replicas_converged?"All devices have matching data.":state.total?"Exchange existing readings without generating new ones.":"Ready when readings are available.";
 $("node-fail-select").innerHTML=ns.map(n=>'<option value="'+n.id+'">'+nodeName(n.id)+(n.online?" · Online":" · Offline")+'</option>').join("");
 $("sensor-select").innerHTML=ns.map(n=>'<option value="'+n.id+'">'+nodeName(n.id)+'</option>').join("");renderSelected();chart();$("activity").innerHTML=eventList(state.events.slice(-6));$("event-log").innerHTML=eventList(state.events);
 $("demo-result").hidden=!state.result;if(state.result){const d=state.result;$("demo-result").innerHTML='<h2>Guided demo · experiment summary</h2><div class="demo-grid"><div><strong>01 / Collect</strong><p>Nodes generated and exchanged readings for four steps.</p></div><div><strong>02 / Disconnect</strong><p>Two groups split and a node failed. Coverage was '+percent(d.before)+'.</p></div><div><strong>03 / Recover</strong><p>'+(d.ticks==null?"Full agreement was not reached within the limit.":"All replicas converged in "+d.ticks+" steps.")+'</p></div></div>';}
 $("sensor-table").innerHTML=ns.map(n=>'<tr><td><button class="table-select" data-inspect="'+n.id+'">'+nodeName(n.id)+'</button></td><td><span class="pill-status '+(n.online?"":"off")+'"><i class="dot '+(n.online?"green":"red")+'"></i>'+(n.online?"Online":"Offline")+'</span></td><td>'+n.known+'</td><td>'+percent(state.total?100*n.known/state.total:null)+'</td><td>'+(n.temperature==null?"—":fmt(n.temperature)+" °C")+'</td><td>'+percent(n.humidity)+'</td><td>'+percent(n.battery)+'</td></tr>').join("");
 renderReadings();$("diagnostic-metrics").innerHTML=metric("Multi-hop deliveries",fmt(m.multihop_deliveries),"Reached through relay nodes")+metric("Route discoveries",fmt(m.route_discoveries),"Paths found or attempted")+metric("Dropped messages",fmt(m.messages_dropped),"Failed during transmission")+metric("Average latency",m.average_delivery_ticks==null?"—":fmt(m.average_delivery_ticks)+" steps","Successful messages");
 $("crdt-table").innerHTML=ns.map(n=>'<tr><td>'+nodeName(n.id)+'</td><td>'+n.clock+'</td><td>'+n.counter+'</td><td>'+n.members+'</td></tr>').join("");
 $("routes").innerHTML=state.paths.length?state.paths.map(p=>'<div class="event"><i></i><span>'+p.map(nodeName).join(" → ")+'</span><time>'+(p.length-1)+' HOPS</time></div>').join(""):'<p class="empty">No routes scheduled yet.</p>';
 $("all-metrics").innerHTML=Object.entries(m).map(([k,v])=>'<div><span>'+safe(k.replaceAll("_"," "))+'</span><strong>'+safe(v==null?"—":typeof v==="boolean"?(v?"Yes":"No"):fmt(v))+'</strong></div>').join("");
 renderPresentation();renderRouting();renderGroupComparison();
}
function setBusy(value){busy=value;document.body.classList.toggle("busy",value);document.querySelectorAll("[data-action], #settings-form button, #node-fail-select").forEach(b=>b.disabled=value);if(!value&&state)$("sync").disabled=state.metrics.nodes_online!==state.nodes.length||state.components!==1;if(state){renderRouting();renderGroupComparison();}}
function feedback(message, warning = false, retry = false) {
 const panel = $("request-feedback");
 panel.hidden = !message;
 $("request-message").textContent = message;
 $("refresh-state").hidden = !retry;
 panel.classList.toggle("warning", warning);
}

async function request(data) {
 if (busy) return false;
 setBusy(true);
 let received = false;
 let updated = false;
 try {
  const options = data ? {
   method: "POST",
   headers: {"Content-Type": "application/json", "X-MeshSync": "1"},
   body: JSON.stringify(data)
  } : {};
  const response = await fetch(data ? "/api/action" : "/api/state", options);
  const next = await response.json();
  received = response.ok || response.status === 400;
  if (!response.ok) throw Error(next.error || "Request failed.");
  if (!state || data?.config || Object.keys(next.config).some(key => next.config[key] !== state.config[key])) {
   const form = $("settings-form");
   for (const [key, value] of Object.entries(next.config)) form.elements[key].value = value;
  }
  state = next;
  render();
  $("export").disabled = false;
  feedback(data?.config ? "Settings applied. Your new experiment is ready on the Network page." : "");
  updated = true;
  return true;
 } catch (error) {
  feedback(received ? error.message : "Could not load the experiment. Check that the local server is running, then refresh.", true, !received);
  if (!received) {
   $("connection").textContent = "Disconnected";
   $("alert").className = "status-strip warning";
   $("alert").textContent = state ? "Showing the last loaded experiment." : "Waiting for the local engine.";
  }
  return false;
 } finally {
  setBusy(false);
  if (updated || received) scheduleHop();
  else clearTimeout(hopTimer);
 }
}
$("refresh-state").addEventListener("click", () => request());
document.addEventListener("click",e=>{const el=e.target.closest("[data-page],[data-action],[data-node],[data-inspect]");if(!el)return;if(el.dataset.page){pageTo(el.dataset.page);return;}if(el.dataset.node!=null){if(!simpleMode)selectNode(Number(el.dataset.node));return;}if(el.dataset.inspect!=null){selectNode(Number(el.dataset.inspect));return;}if(el.disabled)return;const action=el.dataset.action;request({action,...(action==="advance"?{count:Number(el.dataset.count)}:(action==="node"||action==="interactive_toggle")?{node:selected}:action==="link"?{a:Number(selectedLink.split("-")[0]),b:Number(selectedLink.split("-")[1])}:{})});});
document.addEventListener("keydown",e=>{const el=e.target.closest("[data-node]");if(!simpleMode&&el&&(e.key==="Enter"||e.key===" ")){e.preventDefault();selectNode(Number(el.dataset.node));document.querySelector('[data-node="'+selected+'"]').focus();}});
document.querySelectorAll("[data-partition]").forEach(b=>b.addEventListener("click",()=>request({action:"partition_demo_"+b.dataset.partition})));
$("live-node").addEventListener("change",e=>selectNode(Number(e.target.value)));
for(const id of ["live-source","live-target"])$(id).addEventListener("change",()=>{
 let source=Number($("live-source").value),target=Number($("live-target").value);
 if(source===target){const old=state.routing;if(id==="live-source")target=old.source;else source=old.target;}
 request({action:"interactive_select",source,target});
});
$("node-fail-select").addEventListener("change",e=>selectNode(Number(e.target.value)));
$("traffic-toggle").addEventListener("change",e=>{showTraffic=e.target.checked;if(state)map();});
$("route-toggle").addEventListener("change",e=>{showRoute=e.target.checked;if(state)map();});
$("link-select").addEventListener("change",e=>{selectedLink=e.target.value;if(state)map();});
$("route-target").addEventListener("change",e=>{target=Number(e.target.value);if(state)map();});
$("sensor-select").addEventListener("change",e=>selectNode(Number(e.target.value)));
$("settings-form").addEventListener("submit",e=>{e.preventDefault();const config=Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,k==="topology"?v:Number(v)]));request({action:"reset",config});});
$("export").addEventListener("click",()=>{if(!state)return;const url=URL.createObjectURL(new Blob([JSON.stringify(state.metrics,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="meshsync-metrics.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
request();
