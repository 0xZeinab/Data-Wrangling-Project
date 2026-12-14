'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const labels={pop:'Population',temp:'Temperature',rain:'Precipitation',elev:'Elevation',high:'Maximum temperature',low:'Minimum temperature'};
const colors={pop:'var(--a)',temp:'var(--b)',rain:'var(--c)',elev:'var(--d)'};
const metrics=['pop','temp','rain','elev'], climate=['temp','rain','high','low'];
const months='January February March April May June July August September October November December'.split(' ');
const countries=[...new Set(cities.map(c=>c.country))].sort();
const byName=name=>cities.find(c=>c.name===name);
const cityNames=cities.map(c=>c.name).sort();
const st={view:'rows',country:'',month:0,layer:'temp',rank:'pop',sort:'pop',asc:false,query:'',trend:'temp',x:'elev',y:'temp',compare:['Cairo','Baghdad','Riyadh'],comparison:'temp'};
const github='https://github.com/0xZeinab/Data-Wrangling-Project';
let page='overview',mapView=null;
const main=$('#main'),modal=$('#modal'),detail=$('#detail'),tip=$('#tooltip');
const icon=name=>`<i data-lucide="${name}"></i>`;
function icons(){lucide.createIcons({attrs:{'aria-hidden':true,'stroke-width':1.8}})}
const flag=c=>`<img class="flag" src="assets/flags/${c.code.toLowerCase()}.svg" alt="${c.country}">`;
const value=(c,k)=>st.month&&climate.includes(k)?c.months[st.month-1][k]:c[k];
const unit=k=>k==='rain'?' mm':k==='elev'?' m':k==='pop'?'':'°C';
const fmt=(n,k,full=false)=>k==='pop'?(full?n.toLocaleString('en-US'):+(n/1e6).toFixed(2)+'M'):(k==='elev'?Math.round(n).toLocaleString('en-US'):n.toFixed(full&&k!=='rain'?2:1))+unit(k);
const metricName=k=>k==='high'?(st.month?'Avg. daily high':'Annual high'):k==='low'?(st.month?'Avg. daily low':'Annual low'):labels[k];
const period=()=>st.month?months[st.month-1]+' 2025':'Full year 2025';
const filtered=()=>cities.filter(c=>!st.country||c.country===st.country);
const closeBtn=`<button class="icon" data-close aria-label="Close">${icon('x')}</button>`;
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;').replaceAll('>','&gt;');
function pick(key,title,options,selected=st[key],symbol=''){
 const entries=options.map(x=>Array.isArray(x)?x:[x,metricName(x)||x]);
 return `<label class="pick">${symbol?icon(symbol):''}<span>${esc(entries.find(([v])=>v===selected)?.[1])}</span>${icon('chevron-down')}<select data-key="${key}" aria-label="${title}">${entries.map(([v,l])=>`<option value="${esc(v)}" ${v===selected?'selected':''}>${esc(l)}</option>`).join('')}</select></label>`;
}
function filters(){
 return `<div class="filters">${st.month||st.country?`<button class="icon reset" aria-label="Reset filters" title="Reset filters" data-reset>${icon('rotate-ccw')}</button>`:''}
 ${pick('country','Country',[['','All countries'],...countries],st.country,'globe-2')}
 ${periodPick()}</div>`;
}
const periodPick=()=>pick('month','Time period',[[0,'Full year 2025'],...months.map((m,i)=>[i+1,m+' 2025'])],st.month,'calendar-days');
const intro=(h,sub,action='')=>`<div class="intro"><div><div class="eyebrow">Arab world &nbsp; / &nbsp; 2025</div><h1>${h}</h1><p>${sub}</p></div>${action}</div>`;
function summary(rows){
 const names=['Total population','Avg. temperature','Avg. precipitation','Avg. elevation'],symbols=['users','thermometer','cloud-rain','mountain'];
 return `<div class="stats">${metrics.map((k,i)=>{
 const val=rows.reduce((sum,c)=>sum+value(c,k),0)/(i?rows.length:1);
 const num=i===0?(val/1e6).toFixed(2):i===3?Math.round(val).toLocaleString('en-US'):val.toFixed(1);
 return `<article class="stat" style="--ink:${colors[k]}"><img src="assets/${k}.svg" alt=""><div>${icon(symbols[i])}${names[i]}</div><strong>${num}<span>${i?unit(k):'M'}</span></strong></article>`;
 }).join('')}</div>`;
}
function rankings(rows){
 const k=st.rank,sorted=[...rows].sort((a,b)=>value(b,k)-value(a,k));
 const max=Math.max(0,...sorted.map(c=>value(c,k)))||1;
 const avg=arr=>arr.reduce((s,c)=>s+value(c,k),0)/arr.length;
 const context=rows.length>3?'':`<div class="bench"><h3>Average ${labels[k].toLowerCase()} per city</h3>${[[st.country,rows],['All 46 cities',cities]].map(([title,list])=>`<div><span>${title}</span><b>${fmt(avg(list),k)}</b></div>`).join('')}</div>`;
 return `<section class="panel ranks"><div class="head"><h2>${icon('list-ordered')}City rankings</h2>${pick('rank','Rank cities by',metrics)}</div>
 <div class="ranklist ${context?'few':''}" style="--ink:${colors[k]}">${sorted.slice(0,6).map((c,i)=>`<button class="rank" data-city="${c.id}"><span class="place">${i+1}</span>${flag(c)}<span class="rname">${c.name}</span><b>${fmt(value(c,k),k)}</b><span class="track"><span style="width:${Math.max(0,value(c,k)/max*100)}%"></span></span></button>`).join('')}</div>
 ${context}<button class="all" data-all>${icon('list-ordered')}View all ${rows.length===1?'city data':rows.length+' cities'}</button></section>`;
}
function overview(){
 let rows=filtered(),n=new Set(rows.map(c=>c.country)).size;
 let caption=`Explore climate and population ${rows.length===1?'for one city':'across '+rows.length+' cities'} in ${n===1?st.country:n+' countries'}.`;
 return intro('Climate overview',caption,filters())+summary(rows)+`<div class="layout">
 <section class="panel mapPanel"><div class="head"><h2>${icon('map')}City map</h2><div class="group">${pick('layer','Map metric',metrics)}<button class="icon outline" aria-label="Expand map" data-expand title="Expand map">${icon('maximize-2')}</button></div></div>
 <div id="map" aria-label="Interactive map of Arab cities"><div id="tiles"></div><div id="pins"></div><div class="zoom"><button data-zoom="1" aria-label="Zoom in">${icon('plus')}</button><button data-zoom="-1" aria-label="Zoom out">${icon('minus')}</button><button data-zoom="0" aria-label="Fit cities" title="Fit cities">${icon('scan')}</button></div><div id="scale"></div><small>Natural Earth</small></div></section>
 ${rankings(rows)}</div>
 <div class="chartgrid">
 <section class="panel graph"><div class="head"><h2>${icon('chart-line')}Monthly trends</h2>${pick('trend','Monthly metric',['temp','rain'])}</div><div id="trend"></div></section>
 <section class="panel graph"><div class="head"><h2>${icon('chart-scatter')}Climate correlations</h2><button class="icon" aria-label="About the correlation" data-info>${icon('info')}</button></div>
 <div class="group axes">${pick('x','Horizontal axis',['elev','pop'])}<span>vs.</span>${pick('y','Vertical axis',climate)}</div><div id="scatter"></div></section>
 </div>`;
}
function comparison(){
 return intro('Compare cities','Choose up to four cities to compare their climate and geography.',`<div class="filters">${periodPick()}</div>`)+cityPanels()+`<section class="panel graph"><div class="head"><h2>${icon('chart-line')}Monthly comparison</h2>${pick('comparison','Comparison metric',['temp','rain'])}</div><div id="compareChart"></div></section>
 <section class="panel gap"><div class="head"><h2>${icon('columns-2')}${period()}</h2></div><div class="scroll"><table><thead><tr><th>Measure</th>${st.compare.map(n=>`<th><button data-city="${byName(n).id}">${n}</button></th>`).join('')}</tr></thead>
 <tbody>${['country',...metrics,'high','low'].map(k=>`<tr><td>${metricName(k)||'Country'}</td>${st.compare.map(n=>`<td>${k==='country'?byName(n).country:fmt(value(byName(n),k),k,true)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`;
}
function dataRows(){
 let q=st.query.toLowerCase().trim(),k=st.sort;
 return filtered().filter(c=>(c.name+' '+c.country+' '+c.code).toLowerCase().includes(q)).sort((a,b)=>(typeof a[k]==='string'?a[k].localeCompare(b[k]):value(a,k)-value(b,k))*(st.asc?1:-1));
}
function dataset(){
 return intro('Data explorer','Search and sort the city records. Select a city for its monthly profile.',filters())+`<section class="panel records"><div class="head"><label class="search">${icon('search')}<input type="search" id="query" placeholder="Search by city or country" aria-label="Search by city or country" value="${esc(st.query)}"></label><span id="count"></span>${dataModes()}</div><div id="key"></div><div class="scroll"><table id="dataTable" class="${st.view}"></table></div></section>`;
}
function table(){
 let rows=dataRows();
 $('#count').textContent=rows.length+(rows.length===1?' city':' cities');
 if(st.view!=='rows')return climateGrid(rows);
 $('#dataTable').innerHTML=`<thead><tr>${['name','country',...metrics,'high','low'].map(k=>`<th ${st.sort===k?`aria-sort="${st.asc?'ascending':'descending'}"`:''}><button data-sort="${k}">${metricName(k)||(k==='name'?'City':'Country')}${icon(st.sort===k?st.asc?'chevron-up':'chevron-down':'chevrons-up-down')}</button></th>`).join('')}</tr></thead>
 <tbody>${rows.map(c=>`<tr data-city="${c.id}"><td><button>${flag(c)}${c.name}</button></td><td>${c.country}</td>${[...metrics,'high','low'].map(k=>`<td class="measure ${k}"><span>${fmt(value(c,k),k,true)}</span>${k==='pop'?`<i style="width:${100*c.pop/Math.max(...cities.map(x=>x.pop))}%"></i>`:''}</td>`).join('')}</tr>`).join('')||'<tr><td colspan="8">No matching cities. Try a different search or country.</td></tr>'}</tbody>`;icons();
}
function method(){
 const source=github+'/tree/03f7cc2cc9bef13fb0caf0511c2eaf5db3fc2162';
 return intro('Methodology','How the Arab World Cities dataset was assembled and verified.',`<a class="outline btn" href="${source}" target="_blank" rel="noopener">${icon('github')}Project repository</a>`)+`${methodStrip()}<div class="method">
 <section class="panel"><h2>From source files to city records</h2>
 <h3>City names and elevation</h3><p>The project filtered 34,248 GeoNames entries to 1,538 places in the Arab region. A digital elevation model filled gaps in reported elevations after invalid values were removed.</p>
 <h3>Population and matching</h3><p>The team matched all 46 cities from Wikipedia to GeoNames within their respective countries. It checked alternative spellings, including Mecca and Makkah. Population figures mix metro areas and city limits, and census years vary by country. The total covers only the selected cities.</p>
 <h3>Weather and dates</h3><p>Open-Meteo supplied 365 daily records for each city in 2025. Grouping 16,790 records by local calendar month produced 552 city-month summaries. Regional weather grids may miss local conditions, and a single year cannot establish a long-term climate trend.</p></section>
 <section class="panel"><h2>Reading the numbers</h2>
 <p>Larger map markers indicate more populous cities. Color shows the selected measure. Monthly trends follow the five largest cities in the selection, or all cities if fewer are available. Each city has equal weight in the averages. Precipitation is the mean of city totals for the selected period. Population and elevation stay fixed across months.</p><p>Annual highs and lows show the most extreme individual days. Monthly highs and lows average the daily maximum and minimum temperatures.</p>
 <h3>Globe coverage</h3><p>The 46 city records come from the original project. In other regions, the globe marks a single reference point inside the boundary. Egypt uses daily <a href="https://open-meteo.com/en/docs/historical-weather-api">Open-Meteo</a> estimates. Other regions use <a href="https://power.larc.nasa.gov/docs/services/api/temporal/monthly/">NASA POWER</a> monthly temperatures and precipitation rates multiplied by the days in each month. Model elevations refer to the corresponding grid. Values for a single point can differ from conditions elsewhere in the region.</p><p>The globe uses <a href="https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-1-states-provinces/">Natural Earth</a> reference divisions. Names and borders can differ from current official boundaries. Area estimates use spherical geometry. Earth imagery and lights are illustrative textures from ThreeGlobe, with clouds from Three.js.</p><h3>Quality checks</h3><p>The project reports 18 successful checks, including unique IDs, complete coordinates and consistent temperature ranges.</p>
 <div class="links"><a href="${source}/reports/validation_report.md" target="_blank" rel="noopener">Validation report</a><a href="${source}/data/final" target="_blank" rel="noopener">Original CSV files</a><a href="${source}/reports/visualization_notes.md" target="_blank" rel="noopener">Visualization notes</a></div>
 <p class="credit">External source links require internet access. Data from <a href="https://www.geonames.org/">GeoNames</a>, Wikipedia and <a href="https://open-meteo.com/">Open-Meteo</a>, via the <a href="${github}">Data Wrangling Project</a>. Map terrain and reference boundaries from <a href="https://www.naturalearthdata.com/">Natural Earth</a>.</p></section></div>`;
}
function render(){
 leaveGlobe();
 document.body.classList.toggle('space',page==='globe');
 hideTip(); if($('.expanded'))expandMap(); mapView=null;
 $$('nav a').forEach(a=>a.getAttribute('href')==='#'+page?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
 main.innerHTML=({globe,overview,compare:comparison,data:dataset,method})[page]();
 if(page==='globe')enterGlobe();
 if(page==='data')table();
 if(page==='method')methodCards();
 if(page==='overview')initMap();
 drawCharts();icons();
}
function route(){
 if(detail.open)detail.close();if(modal.open)modal.close();
 page=['overview','compare','data','method'].includes(location.hash.slice(1))?location.hash.slice(1):'globe';
 render();window.scrollTo(0,0);
}
function dialog(el,heading,contents){
 hideTip();
 el.innerHTML=`<div class="head"><h2>${heading}</h2>${closeBtn}</div><div class="inside">${contents}</div>`;
 el.setAttribute('aria-label',el.querySelector('h2').textContent);
 el.showModal();icons();
}
function profile(c){
 dialog(detail,`${flag(c)}${c.name}`,`<p>${c.country} · ${c.lat.toFixed(2)}° N, ${Math.abs(c.lng).toFixed(2)}° ${c.lng>=0?'E':'W'}</p>
 <h3>${period()}</h3><div class="mini">${[...metrics,'high','low'].map(k=>`<div>${metricName(k)}<strong>${fmt(value(c,k),k,true)}</strong></div>`).join('')}</div>
 <h3>Monthly temperature · 2025</h3><div id="single"></div>
 <div class="profile-actions">${page!=='globe'?`<button class="btn outline" data-locate="${c.id}">${icon('orbit')}View on globe</button>`:''}<button class="primary" data-compare="${c.id}">${icon('columns-2')}Compare ${c.name}</button></div>`);
 lineChart($('#single'),[c],'temp');
}
function showTip(e,html){
 if(detail.open)detail.append(tip);else document.body.append(tip);
 tip.innerHTML=html;tip.hidden=false;
 let rect=e.currentTarget.getBoundingClientRect(),x=e.clientX||rect.x+rect.width/2,y=e.clientY||rect.y;
 tip.style.left=Math.max(6,Math.min(innerWidth-tip.offsetWidth-8,x+14))+'px';
 tip.style.top=Math.max(6,y+tip.offsetHeight+20>innerHeight?y-tip.offsetHeight-10:y+14)+'px';
}
function hideTip(){tip.hidden=true;if(tip.parentElement!==document.body)document.body.append(tip)}
function cityHover(el,c,k,other){
 const show=e=>showTip(e,`<strong>${c.name}, ${c.country}</strong>${[k,other].filter(Boolean).map(a=>`<div>${metricName(a)} <b>${fmt(value(c,a),a,true)}</b></div>`).join('')}`);
 el.onpointerenter=el.onpointermove=el.onfocus=show;el.onpointerleave=el.onblur=hideTip;
}
document.addEventListener('change',e=>{
 const key=e.target.dataset.key;if(!key)return;
 const val=e.target.value;
 if(key.startsWith('city'))st.compare[Number(key.slice(4))]=val;
 else if(key==='add'){if(val)st.compare.push(val)}
 else st[key]=key==='month'?Number(val):val;
 if(key==='layer'){
 e.target.parentElement.querySelector('span').textContent=labels[val];drawMap();return;
 }
 if(key==='rank'){
 $('.ranks').outerHTML=rankings(filtered());icons();return;
 }
 if(key==='comparison'){render();return}
 if(['trend','x','y'].includes(key)){
 e.target.parentElement.querySelector('span').textContent=metricName(val);
 drawCharts();return;
 }
 render();
});
document.addEventListener('input',e=>{if(e.target.id==='query'){st.query=e.target.value;table()}});
document.addEventListener('click',e=>{
 let b=e.target.closest('button,[data-city]');if(!b)return;
 const d=b.dataset,city=b.closest('[data-city]');
 if(city){if(!mapView?.suppress)profile(cities.find(c=>c.id===city.dataset.city));return}
 if('close' in d)b.closest('dialog').close();
 if('reset' in d){st.country='';st.month=0;render()}
 if('expand' in d)expandMap();
 if('zoom' in d)zoom(Number(d.zoom));
 if('all' in d){st.view='rows';st.query='';st.sort=st.rank;st.asc=false;location.hash='data'}
 if('sort' in d){st.asc=st.sort===d.sort?!st.asc:['name','country'].includes(d.sort);st.sort=d.sort;table()}
 if('remove' in d){st.compare.splice(+d.remove,1);render()}
 if('compare' in d){
 let name=cities.find(c=>c.id===d.compare).name;
 detail.close();
 st.compare=[name,...st.compare.filter(n=>n!==name)].slice(0,4);
 if(st.compare.length===1)st.compare.push(name==='Cairo'?'Baghdad':'Cairo');
 if(page!=='compare')location.hash='compare';else {render();window.scrollTo(0,0)}
 }
 if('info' in d)dialog(modal,'Climate correlations',`<p>Each dot represents a city. The dashed line shows the least-squares fit. Pearson’s r measures the direction and strength of a linear relationship, from −1 to +1.</p><p>Use the menus to test how population or elevation relates to climate. An association alone does not establish cause.</p>`);
});
for(const el of [modal,detail]){
 el.addEventListener('close',hideTip);
 el.onclick=e=>{if(e.target===el){let r=el.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)el.close()}};
}
window.addEventListener('hashchange',route);
window.addEventListener('scroll',hideTip,true);
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&!modal.open&&!detail.open&&$('.expanded'))expandMap()});
let timer;
window.addEventListener('resize',()=>{clearTimeout(timer);timer=setTimeout(()=>{hideTip();if(page==='overview')fitMap();drawCharts()},100)});
window.addEventListener('DOMContentLoaded',route);
