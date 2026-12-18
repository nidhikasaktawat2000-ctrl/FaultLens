const $ = (id) => document.getElementById(id);
let cached = {targets:[], incidents:[], history:[]};
let chart;

function esc(value){return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function time(value){if(!value)return "—";const d=new Date(value.endsWith("Z")?value:value);return Number.isNaN(d.getTime())?esc(value):d.toLocaleString();}
function shortUrl(url){try{const u=new URL(url);return u.host+u.pathname;}catch{return url;}}
function badge(status){const s=(status||"UNKNOWN").toUpperCase();return `<span class="status-badge ${s==="UP"?"status-up":s==="DOWN"?"status-down":s==="OPEN"?"status-open":"status-resolved"}">${esc(s)}</span>`;}
function notify(message,type="success"){const n=$("notice");n.textContent=message;n.className=`notice show ${type}`;setTimeout(()=>n.className="notice",4200);}
async function api(path,options={}){const response=await fetch(path,{headers:{"Content-Type":"application/json",...(options.headers||{})},...options});let data;try{data=await response.json();}catch{data={detail:"The server returned an invalid response."};}if(!response.ok)throw new Error(data.detail||`Request failed (${response.status})`);return data;}
async function loadAll(){
  $("refreshButton").classList.add("spinning");
  try{
    const [targets,incidents,history,stats]=await Promise.all([api("/targets"),api("/incidents"),api("/history"),api("/stats")]);
    cached={targets:targets.targets||[],incidents:incidents.incidents||[],history:history.history||[]};
    render(stats);
    $("navApiCount").textContent=cached.targets.length;
    $("navIncidentCount").textContent=cached.incidents.filter(x=>x.status==="OPEN").length;
  }catch(error){notify(`Could not load dashboard data: ${error.message}`,"error");}
  finally{$("refreshButton").classList.remove("spinning");}
}
function render(stats){
  const latestByUrl={};
  cached.history.forEach(row=>{if(!latestByUrl[row.url])latestByUrl[row.url]=row;});
  const latest=cached.targets.map(t=>({target:t,check:latestByUrl[t.url]}));
  const up=latest.filter(x=>x.check?.status==="UP").length;
  const down=latest.filter(x=>x.check?.status==="DOWN").length;
  const open=cached.incidents.filter(x=>x.status==="OPEN").length;
  $("totalApis").textContent=cached.targets.length;
  $("upApis").textContent=up;
  $("openIncidents").textContent=open;
  $("availability").textContent=`${Number(stats.availability_percentage||0).toFixed(1)}%`;
  const percent=latest.length?Math.round(up/latest.length*100):0;
  $("healthPercent").textContent=`${percent}%`;
  $("healthCaption").textContent=`${up} operational · ${down} down · ${latest.length} total`;
  $("healthBar").style.width=`${percent}%`;
  $("miniStatusList").innerHTML=latest.length?latest.slice(0,5).map(x=>`<div class="mini-status-item"><span title="${esc(x.target.url)}">${esc(shortUrl(x.target.url))}</span>${badge(x.check?.status||"UNKNOWN")}</div>`).join(""):`<div class="empty-state">No registered APIs yet.</div>`;
  $("overviewTargets").innerHTML=latest.length?latest.slice(0,6).map(x=>`<tr><td class="endpoint" title="${esc(x.target.url)}">${esc(shortUrl(x.target.url))}</td><td>${badge(x.check?.status||"UNKNOWN")}</td><td>${x.check?.response_time_ms==null?"—":`${Number(x.check.response_time_ms).toFixed(0)} ms`}</td><td>${x.target.interval_seconds}s</td></tr>`).join(""):`<tr><td colspan="4" class="empty-state">No APIs registered. Add your first API to begin monitoring.</td></tr>`;
  $("targetsTable").innerHTML=latest.length?latest.map(x=>`<tr><td class="endpoint" title="${esc(x.target.url)}">${esc(x.target.url)}</td><td>${x.target.enabled?'<span class="status-badge status-up">ENABLED</span>':'<span class="status-badge status-down">DISABLED</span>'}</td><td>${x.target.interval_seconds}s</td><td>${badge(x.check?.status||"UNKNOWN")}</td><td>${x.check?.response_time_ms==null?"—":`${Number(x.check.response_time_ms).toFixed(0)} ms`}</td><td><button class="text-button check-now" data-url="${esc(x.target.url)}">Check now</button></td></tr>`).join(""):`<tr><td colspan="6" class="empty-state">No APIs registered yet.</td></tr>`;
  renderIncidents("ALL");
  $("historyCount").textContent=`${cached.history.length} records`;
  $("historyTable").innerHTML=cached.history.length?cached.history.map(x=>`<tr><td>#${x.id}</td><td class="endpoint" title="${esc(x.url)}">${esc(shortUrl(x.url))}</td><td>${badge(x.status)}</td><td>${x.status_code??"—"}</td><td>${x.response_time_ms==null?"—":`${Number(x.response_time_ms).toFixed(0)} ms`}</td><td>${time(x.checked_at)}</td></tr>`).join(""):`<tr><td colspan="6" class="empty-state">No monitoring history recorded yet.</td></tr>`;
  const recentIncidents=cached.incidents.slice(0,5);
  $("overviewIncidents").innerHTML=recentIncidents.length?recentIncidents.map(x=>`<tr><td class="endpoint">${esc(shortUrl(x.url))}</td><td>${badge(x.status)}</td><td>${esc(x.error_message||"—")}</td><td>${time(x.created_at)}</td></tr>`).join(""):`<tr><td colspan="4" class="empty-state">No incidents recorded. Nice and quiet.</td></tr>`;
  renderChart();
  if(window.lucide)lucide.createIcons();
}
function renderIncidents(filter){const rows=filter==="ALL"?cached.incidents:cached.incidents.filter(x=>x.status===filter);$("incidentsTable").innerHTML=rows.length?rows.map(x=>`<tr><td>#${x.id}</td><td class="endpoint" title="${esc(x.url)}">${esc(shortUrl(x.url))}</td><td>${badge(x.status)}</td><td>${esc(x.error_message||"—")}</td><td>${time(x.created_at)}</td><td>${time(x.resolved_at)}</td></tr>`).join(""):`<tr><td colspan="6" class="empty-state">No ${filter==="ALL"?"":filter.toLowerCase()+" "}incidents found.</td></tr>`;}
function renderChart(){
  const rows=[...cached.history].reverse().slice(-20);
  $("chartEmpty").style.display=rows.length?"none":"flex";
  if(!window.Chart)return;
  if(chart)chart.destroy();
  chart=new Chart($("responseChart"),{type:"line",data:{labels:rows.map((x,i)=>`#${x.id}`),datasets:[{label:"Response time",data:rows.map(x=>x.response_time_ms),borderColor:"#2563eb",backgroundColor:"rgba(37,99,235,.10)",fill:true,tension:.35,pointRadius:2,pointHoverRadius:5,borderWidth:2,spanGaps:true}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>`${Number(c.raw).toFixed(0)} ms`}}},scales:{x:{grid:{display:false},ticks:{color:"#94a3b8",font:{size:9}}},y:{beginAtZero:true,grid:{color:"#edf2f8"},ticks:{color:"#94a3b8",font:{size:9},callback:v=>`${v} ms`}}}}});
}
function openModal(){$("apiModal").classList.add("open");$("apiModal").setAttribute("aria-hidden","false");$("apiUrl").focus();}
function closeModal(){$("apiModal").classList.remove("open");$("apiModal").setAttribute("aria-hidden","true");$("apiForm").reset();$("formMessage").textContent="";}
function navigate(view){document.querySelectorAll(".view-panel").forEach(x=>x.classList.remove("active"));$(`view-${view}`).classList.add("active");document.querySelectorAll(".nav-link").forEach(x=>x.classList.toggle("active",x.dataset.view===view));const labels={overview:"Overview",apis:"API Monitoring",incidents:"Incidents",history:"Monitoring History"};$("pageTitle").textContent=labels[view];$("breadcrumbCurrent").textContent=labels[view];$("pageSubtitle").textContent=({overview:"A clear view of your API health and reliability.",apis:"Manage the endpoints FaultLens monitors automatically.",incidents:"Review open and resolved API incidents.",history:"Explore recent health checks and response times."})[view];$("sidebar").classList.remove("open");history.replaceState(null,"",`#${view}`);}
document.querySelectorAll(".nav-link").forEach(a=>a.addEventListener("click",e=>{e.preventDefault();navigate(a.dataset.view);}));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.go)));
$("addApiTop").addEventListener("click",openModal);$("addApiButton").addEventListener("click",openModal);$("modalClose").addEventListener("click",closeModal);$("cancelModal").addEventListener("click",closeModal);
$("apiModal").addEventListener("click",e=>{if(e.target===$("apiModal"))closeModal();});
$("apiForm").addEventListener("submit",async e=>{e.preventDefault();const btn=$("submitApi");btn.disabled=true;btn.textContent="Registering…";$("formMessage").textContent="";try{const result=await api("/targets",{method:"POST",body:JSON.stringify({url:$("apiUrl").value.trim(),interval_seconds:Number($("apiInterval").value)})});closeModal();notify(result.message||"API registered successfully.");await loadAll();navigate("apis");}catch(error){$("formMessage").textContent=error.message;}finally{btn.disabled=false;btn.textContent="Register API";}});
$("refreshButton").addEventListener("click",loadAll);
$("menuToggle").addEventListener("click",()=>$("sidebar").classList.toggle("open"));
document.querySelectorAll(".filter-button").forEach(b=>b.addEventListener("click",()=>{document.querySelectorAll(".filter-button").forEach(x=>x.classList.remove("active"));b.classList.add("active");renderIncidents(b.dataset.filter);}));
document.addEventListener("click",async e=>{const button=e.target.closest(".check-now");if(!button)return;button.disabled=true;button.textContent="Checking…";try{const result=await api("/monitor",{method:"POST",body:JSON.stringify({url:button.dataset.url})});notify(`Check completed: ${result.status} · ${result.response_time_ms??"—"} ms`);await loadAll();}catch(error){notify(error.message,"error");}finally{button.disabled=false;button.textContent="Check now";}});
$("year").textContent=new Date().getFullYear();
if(window.lucide)lucide.createIcons();
navigate(location.hash.replace("#","")||"overview");
loadAll();
setInterval(loadAll,30000);
