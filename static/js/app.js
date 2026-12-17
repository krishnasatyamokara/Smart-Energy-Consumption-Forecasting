const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const J=(u,o)=>fetch(u,o).then(r=>{if(!r.ok)throw new Error(r.status);return r.json()});
const PAL=['#ffb547','#3ee0c5','#9a8bff','#ff6b81','#60a5fa','#fb923c','#a3e635','#f472b6'];
const charts={},fmtH=h=>String(h).padStart(2,'0')+':00',inr=n=>'₹'+Math.round(n).toLocaleString('en-IN');
let liveTimer=null,cur='overview';

const sm=()=>innerWidth<600;   // phone-sized screen
function theme(){const r=document.documentElement,l=r.dataset.theme==='light',px=parseFloat(getComputedStyle(r).fontSize)||17;
  Chart.defaults.color=l?'#4f5686':'#a2a9dc';Chart.defaults.borderColor=l?'#d5d9f0':'#2a306c';
  Chart.defaults.font.family="Figtree,system-ui,-apple-system,'Segoe UI',sans-serif";Chart.defaults.font.size=Math.round(px*.78);
  const m=document.querySelector('meta[name=theme-color]');if(m)m.content=l?'#f2f4fc':'#0b0e27'}
function mk(id,cfg){charts[id]?.destroy();cfg.options=Object.assign({responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false}},cfg.options);return charts[id]=new Chart($('#'+id),cfg)}
const fill=c=>ctx=>{const a=ctx.chart.chartArea;if(!a)return c+'22';const g=ctx.chart.ctx.createLinearGradient(0,a.top,0,a.bottom);g.addColorStop(0,c+'66');g.addColorStop(1,c+'00');return g};
function count(el,to,dec=0,pre=''){const t0=performance.now();const f=t=>{const p=Math.min(1,(t-t0)/800),e=1-Math.pow(1-p,3);el.textContent=pre+(to*e).toLocaleString('en-IN',{minimumFractionDigits:dec,maximumFractionDigits:dec});if(p<1)requestAnimationFrame(f)};requestAnimationFrame(f)}
function toast(m){const t=$('#toast');t.textContent=m;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2200)}

/* navigation */
const loaders={overview:loadOverview,devices:loadDevices,forecast:loadForecast,models:loadModels,tips:loadTips,live:startLive};
function go(id){if(!loaders[id])id='overview';cur=id;$$('.view').forEach(v=>v.classList.toggle('on',v.id===id));$$('.nav a').forEach(a=>{const on=a.dataset.v===id;a.classList.toggle('on',on);on?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')});
  if(liveTimer){clearInterval(liveTimer);liveTimer=null}history.replaceState(null,'','#'+id);window.scrollTo(0,0);loaders[id]().catch(e=>{console.error(e);toast('Could not load data. Is the Flask server running?')})}
$$('.nav a').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();go(a.dataset.v)}));
$$('.themeBtn').forEach(b=>b.onclick=()=>{const d=document.documentElement;d.dataset.theme=d.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',d.dataset.theme)}catch(e){}theme();go(cur)});

/* overview */
let period='daily',devicesLoaded=false,pendingDev=null;
async function loadOverview(){
  const s=await J('/api/summary');
  count($('#k-kwh'),s.total_kwh,1);count($('#k-cost'),s.cost,0,'₹');count($('#k-daily'),s.avg_daily,2);count($('#k-co2'),s.co2);
  $('#k-peak').textContent=fmtH(s.peak_hour);$('#k-top').textContent=s.top_device;$('#k-share').textContent=s.top_share+'% of usage';
  $('#k-span').textContent=`${s.records.toLocaleString('en-IN')} readings from ${s.circuits} circuits, ${s.span}. ${s.imputed_pct}% of readings were missing and filled in.`;
  $('#k-days').textContent=s.days;$('#k-costnote').textContent='for '+s.days+' days';const c=$('#k-change');if(s.change_pct==null)c.style.display='none';else{c.style.display='';c.className='delta '+(s.change_pct<=0?'down':'up');c.textContent=(s.change_pct<=0?'▼ ':'▲ ')+Math.abs(s.change_pct)+'% vs the previous '+s.days+' days'}
  if(!devicesLoaded){const d=await J('/api/devices');$('#devSel').insertAdjacentHTML('beforeend',d.items.map(i=>`<option>${i.device}</option>`).join('')); devicesLoaded=true}
  if(pendingDev){$('#devSel').value=pendingDev;pendingDev=null}
  await Promise.all([loadCons(),loadDial(),loadHeat()]);
}
async function loadCons(){
  const d=await J(`/api/consumption?period=${period}&device=${encodeURIComponent($('#devSel').value)}`),bar=period==='weekly'||period==='monthly',any=d.partial.some(Boolean);
  mk('cConsumption',{type:bar?'bar':'line',data:{labels:d.labels,datasets:[{label:'kWh',data:d.values,borderColor:PAL[0],backgroundColor:bar?d.partial.map(p=>p?PAL[0]+'55':PAL[0]):fill(PAL[0]),fill:true,tension:.35,borderRadius:8,pointRadius:0,pointHoverRadius:5,borderWidth:2.5,segment:{borderDash:c=>d.partial[c.p0DataIndex]||d.partial[c.p1DataIndex]?[4,4]:undefined}}]},options:{plugins:{legend:{display:false}},scales:{x:{grid:{display:false},ticks:{maxTicksLimit:sm()?5:8}},y:{beginAtZero:true,title:{display:true,text:'kWh'}}}}});
  const u={hourly:'hour',daily:'day',weekly:'week',monthly:'month'}[period];
  $('#consNote').textContent=`Average ${d.avg} kWh per ${u}${any?' (complete periods only)':''}. Highest: ${d.peak} kWh (${d.peak_label}). Total ${d.total} kWh.`+(any?' Lighter bars and dashed lines cover only part of the period.':'');
}
async function loadDial(){
  const h=await J('/api/heatmap'),avg=Array.from({length:24},(_,j)=>h.values.reduce((a,r)=>a+r[j],0)/7),mx=Math.max(...avg);
  mk('cDial',{type:'polarArea',data:{labels:avg.map((_,i)=>fmtH(i)),datasets:[{data:avg,backgroundColor:avg.map(v=>`rgba(255,181,71,${.18+.82*v/mx})`),borderWidth:0}]},
    options:{interaction:{mode:'nearest'},plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>`${c.parsed.r.toFixed(2)} kWh on average`}}},scales:{r:{ticks:{display:false},grid:{color:'rgba(150,160,220,.15)'},pointLabels:{display:true,centerPointLabels:true,callback:(l,i)=>sm()&&i%3?'':l,font:()=>({size:Math.round(Chart.defaults.font.size*.82)})}}},
    onHover:(e,a)=>{if(a.length)$('#dialNote').textContent=`${fmtH(a[0].index)}: ${avg[a[0].index].toFixed(2)} kWh on average`}}});
}
async function loadHeat(){
  const h=await J('/api/heatmap'),mx=Math.max(...h.values.flat()),g=$('#heat');let html='<span></span>'+Array.from({length:24},(_,j)=>`<span class="hx">${j%3===0?j:''}</span>`).join('');
  h.days.forEach((d,i)=>{html+=`<span class="hl">${d}</span>`+h.values[i].map((v,j)=>`<i style="--a:${(v/mx).toFixed(2)}" data-t="${d} ${fmtH(j)}: ${v.toFixed(2)} kWh"></i>`).join('')});
  g.innerHTML=html;g.onmouseover=g.onclick=e=>{if(e.target.dataset.t)$('#heat-info').textContent=e.target.dataset.t};
}
$('#periodTabs').onclick=e=>{const b=e.target.closest('button');if(!b)return;period=b.dataset.p;$$('#periodTabs button').forEach(x=>x.classList.toggle('on',x===b));loadCons()};
$('#devSel').onchange=loadCons;

/* devices */
async function loadDevices(){
  const d=await J('/api/devices'),it=d.items,TOP=7,top=it.slice(0,TOP),rest=it.slice(TOP),REST='#7d86b8',col=k=>k<TOP?PAL[k]:REST;
  $('#dDays').textContent=d.days;
  const rk=rest.reduce((a,i)=>a+i.kwh,0),rp=d.hours.map((_,h)=>rest.reduce((a,i)=>a+d.profile[i.device][h],0)),labels=top.map(i=>i.device).concat(rest.length?['Everything else']:[]);
  mk('cShare',{type:'doughnut',data:{labels,datasets:[{data:top.map(i=>i.kwh).concat(rest.length?[+rk.toFixed(1)]:[]),backgroundColor:labels.map((_,k)=>col(k)),borderWidth:0,hoverOffset:12}]},options:{cutout:'62%',interaction:{mode:'nearest'},plugins:{legend:{position:sm()?'bottom':'right',labels:{boxWidth:12,usePointStyle:true}},tooltip:{callbacks:{label:c=>`${c.label}: ${c.parsed} kWh`}}}}});
  $('#devList').innerHTML=it.map((i,k)=>`<div class="dv" data-d="${i.device}" style="--c:${col(k)}"><b>${i.device}</b><b>${i.kwh} kWh</b><span>${i.room}</span><span>${inr(i.cost)} · ${i.share}%</span><div class="bar"><u data-w="${100*i.share/it[0].share}"></u></div></div>`).join('');
  requestAnimationFrame(()=>$$('#devList u').forEach(u=>u.style.width=Math.min(100,u.dataset.w)+'%'));
  $('#devList').onclick=e=>{const r=e.target.closest('.dv');if(!r)return;pendingDev=r.dataset.d;period='daily';$$('#periodTabs button').forEach(x=>x.classList.toggle('on',x.dataset.p==='daily'));go('overview');toast('Showing '+r.dataset.d)};
  mk('cProfile',{type:'line',data:{labels:d.hours.map(fmtH),datasets:top.map((i,k)=>({label:i.device,data:d.profile[i.device],borderColor:PAL[k],backgroundColor:PAL[k]+'55',fill:true,tension:.4,pointRadius:0,borderWidth:1.5})).concat(rest.length?[{label:'Everything else',data:rp.map(v=>+v.toFixed(3)),borderColor:REST,backgroundColor:REST+'55',fill:true,tension:.4,pointRadius:0,borderWidth:1.5}]:[])},options:{plugins:{legend:{position:'bottom',labels:{usePointStyle:true,boxWidth:8}}},scales:{x:{grid:{display:false}},y:{stacked:true,title:{display:true,text:'Average kWh'}}}}});
  $('#mpl').src='/plot/devices.png?theme='+document.documentElement.dataset.theme+'&t='+Date.now();
}

/* forecast */
let fModels={lr:true,lstm:true},fTimer;
async function loadForecast(){
  const h=$('#fHours').value,f=await J('/api/forecast?hours='+h);
  $('#chipDeep').textContent=f.deep_name;$('#fHoursLbl').textContent=h;$('#fOut').textContent=h+' h';
  const pad=a=>Array(f.history.labels.length-1).fill(null).concat(a),last=f.history.values.at(-1);
  const labels=f.history.labels.concat(f.labels),ds=[{label:'Recorded',data:f.history.values.concat(Array(f.labels.length).fill(null)),borderColor:'#9aa2d6',backgroundColor:fill('#9aa2d6'),fill:true,tension:.3,pointRadius:0,borderWidth:2}];
  if(fModels.lr)ds.push({label:'Linear Regression',data:pad([last,...f.lr]),borderColor:PAL[0],borderDash:[6,4],tension:.3,pointRadius:0,borderWidth:2.5});
  if(fModels.lstm)ds.push({label:f.deep_name,data:pad([last,...f.lstm]),borderColor:PAL[1],tension:.3,pointRadius:0,borderWidth:2.5});
  mk('cForecast',{type:'line',data:{labels,datasets:ds},options:{plugins:{legend:{position:'bottom',labels:{usePointStyle:true}}},scales:{x:{grid:{display:false},ticks:{maxTicksLimit:sm()?5:9}},y:{beginAtZero:true,title:{display:true,text:'kWh per hour'}}}}});
  count($('#f-kwh'),f.total_kwh,1);count($('#f-cost'),f.cost,0,'₹');$('#f-peak').textContent=f.peak_label;$('#f-peakv').textContent=f.peak_kwh+' kWh in that hour';
}
$('#fHours').oninput=()=>{$('#fOut').textContent=$('#fHours').value+' h';clearTimeout(fTimer);fTimer=setTimeout(loadForecast,250)};
$('#fModels').onclick=e=>{const b=e.target.closest('button');if(!b)return;const m=b.dataset.m;if(fModels[m]&&Object.values(fModels).filter(Boolean).length===1)return toast('Keep at least one model on');fModels[m]=!fModels[m];b.classList.toggle('on',fModels[m]);loadForecast()};
$$('#fModels button').forEach((b,i)=>b.style.setProperty('--c',PAL[i]));

/* models */
async function loadModels(){
  const r=await J('/api/models'),names=Object.keys(r.metrics),best=r.best_model;
  $('#mSub').textContent=`Chronological 70/15/15 split. Best model on this test set: ${best}. Trained ${r.trained_at}.`;
  const cols=['MAE','RMSE','R2','Accuracy'],bestOf=c=>names.reduce((a,b)=>(c==='R2'||c==='Accuracy'?r.metrics[b][c]>r.metrics[a][c]:r.metrics[b][c]<r.metrics[a][c])?b:a);
  $('#mTable').innerHTML='<tr><th>Model</th>'+cols.map(c=>`<th>${c==='Accuracy'?'Accuracy %':c==='R2'?'R²':c}</th>`).join('')+'</tr>'+names.map(n=>`<tr><td>${n}</td>`+cols.map(c=>`<td class="${bestOf(c)===n?'win':''}">${r.metrics[n][c]}</td>`).join('')+'</tr>').join('');
  mk('cMetric',{type:'bar',data:{labels:['MAE','RMSE'],datasets:names.map((n,i)=>({label:n,data:[r.metrics[n].MAE,r.metrics[n].RMSE],backgroundColor:PAL[i],borderRadius:8}))},options:{plugins:{legend:{position:'bottom',labels:{usePointStyle:true}}},scales:{x:{grid:{display:false}},y:{beginAtZero:true}}}});
  const L=r.history.loss;mk('cLoss',{type:'line',data:{labels:L.map((_,i)=>i+1),datasets:[{label:'Training',data:L,borderColor:PAL[0],tension:.3,pointRadius:0,borderWidth:2.5},{label:'Validation',data:r.history.val_loss,borderColor:PAL[1],tension:.3,pointRadius:0,borderWidth:2.5}]},options:{plugins:{legend:{position:'bottom',labels:{usePointStyle:true}}},scales:{x:{title:{display:true,text:'Epoch'},grid:{display:false}}}}});
  const p=r.best_params;$('#mParams').textContent=`Settings: ${p.units} units, learning rate ${p.lr}, batch ${p.batch}, up to ${p.epochs} epochs. ${r.tuning.length>1?r.tuning.length+' combinations tried.':'Run python train.py --tune to search more settings.'}`;
  const t=r.test;mk('cTest',{type:'line',data:{labels:t.ts,datasets:[{label:'Actual',data:t.actual,borderColor:'#9aa2d6',backgroundColor:fill('#9aa2d6'),fill:true,pointRadius:0,tension:.3,borderWidth:2},{label:'Linear Regression',data:t.lr,borderColor:PAL[0],pointRadius:0,tension:.3,borderWidth:2,borderDash:[6,4]},{label:r.deep_model,data:t.lstm,borderColor:PAL[1],pointRadius:0,tension:.3,borderWidth:2}]},options:{plugins:{legend:{position:'bottom',labels:{usePointStyle:true}}},scales:{x:{grid:{display:false},ticks:{maxTicksLimit:sm()?5:8}},y:{beginAtZero:true}}}});
}
$('#wHour').oninput=()=>$('#wHourOut').textContent=fmtH($('#wHour').value);
$('#wGo').onclick=async()=>{const r=await J('/api/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({recent_kwh:+$('#wRecent').value,hour:+$('#wHour').value,weekend:$('#wWeekend').checked})});
  $('#wRes').innerHTML=`<div style="--c:${PAL[0]}"><span class="note">Linear Regression</span><br><strong>${r.lr} kWh</strong></div><div style="--c:${PAL[1]}"><span class="note">${(await J('/api/models')).deep_model}</span><br><strong>${r.lstm} kWh</strong></div>`};

/* savings */
async function loadTips(){
  const d=await J('/api/suggestions'),el=$('#tipList');
  el.innerHTML=d.items.map((t,i)=>`<button class="tip" data-i="${i}" data-pr="${t.priority}" aria-pressed="false"><div class="top"><span class="ic">${t.icon}</span><span class="tick">✓</span></div><h3>${t.title}</h3><p>${t.text}</p><div class="meta"><span class="tag">${t.tag}</span><b>Save ${inr(t.inr)}/month</b></div></button>`).join('');
  const upd=()=>{const on=$$('.tip.on',el).map(x=>d.items[x.dataset.i]),k=on.reduce((a,t)=>a+t.kwh,0),m=on.reduce((a,t)=>a+t.inr,0),pct=Math.min(100,100*m/d.bill);
    $('#ring').style.setProperty('--p',pct);$('#sv-inr').textContent=inr(m);$('#sv-kwh').textContent=k.toFixed(1);$('#sv-co2').textContent=Math.round(k*d.co2_per_kwh);
    $('#sv-pct').textContent=m?`That is ${pct.toFixed(0)}% of your ${inr(d.bill)} monthly bill.`:`Your current monthly bill is about ${inr(d.bill)}.`};
  el.onclick=e=>{const b=e.target.closest('.tip');if(!b)return;b.classList.toggle('on');b.setAttribute('aria-pressed',b.classList.contains('on'));upd()};
  $$('.tip',el).slice(0,2).forEach(x=>x.classList.add('on'));upd();
}

/* live */
async function startLive(){
  const hist=[],lab=[];mk('cLive',{type:'line',data:{labels:lab,datasets:[{label:'Watts',data:hist,borderColor:PAL[0],backgroundColor:fill(PAL[0]),fill:true,tension:.35,pointRadius:0,borderWidth:2.5}]},options:{animation:false,plugins:{legend:{display:false}},scales:{x:{grid:{display:false},ticks:{maxTicksLimit:sm()?4:6}},y:{beginAtZero:true}}}});
  const tick=async()=>{const d=await J('/api/live');count($('#lTotal'),d.total_w);$('#lTime').textContent=d.time;hist.push(d.total_w);lab.push(d.time);if(hist.length>40){hist.shift();lab.shift()}charts.cLive.update();
    $('#tiles').innerHTML=d.items.map(i=>`<div class="tile ${i.on?'on':''}"><span><i class="dot"></i>${i.device}</span><strong>${i.watts} W</strong><small>${i.room}</small></div>`).join('')};
  await tick();liveTimer=setInterval(()=>tick().catch(()=>{}),2000);
}
$('#spike').onclick=async()=>{const t=$$('.tile span').map(s=>s.textContent.trim());const dev=t[Math.floor(Math.random()*t.length)];await J('/api/ingest',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({device:dev,watts:800+Math.round(Math.random()*1200)})});toast('Sent a reading for '+dev)};

theme();
let rzT;addEventListener('resize',()=>{clearTimeout(rzT);rzT=setTimeout(()=>{theme();Object.values(charts).forEach(c=>{if(!c.canvas.isConnected)return;if(c.config.type==='doughnut')c.options.plugins.legend.position=sm()?'bottom':'right';c.update('none')})},180)});
go(location.hash.slice(1)||'overview');
