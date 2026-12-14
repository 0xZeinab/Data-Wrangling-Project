const root=document.documentElement;
const bright=()=>root.dataset.theme==='light';
function storeSetting(key,value){
 try{localStorage.setItem('madar-'+key,value)}catch{}
}
function readSetting(key){
 try{return localStorage.getItem('madar-'+key)}catch{return null}
}
function syncTheme(){
 $$('#theme button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.appearance===root.dataset.theme)));
}
function setLighting(){
 const explicit=readSetting('lighting');
 sphere.day=explicit?explicit==='day':bright();
 $$('[data-mode]').forEach(btn=>btn.setAttribute('aria-pressed',String(sphere.day===(btn.dataset.mode==='day'))));
}
setLighting();syncTheme();
$('#theme').onclick=e=>{
 const b=e.target.closest('[data-appearance]');if(!b)return;
 const theme=b.dataset.appearance;
 root.dataset.theme=theme;storeSetting('theme',theme);
 syncTheme();setLighting();
 if(page==='globe')sizeGlobe();
};
function citySelector(name,i){
 const c=byName(name),k=st.comparison;
 const series=c.months.map(m=>m[k]);
 const peak=Math.max(...st.compare.flatMap(n=>byName(n).months.map(m=>m[k])),1);
 let points=series.map((v,j)=>[j*110/11,39-35*v/peak]);
 const path='M'+points.map(pair=>pair.join(',')).join('L');
 return `<section class="citypanel panel" style="--chip:${palette[i]}">
 <div class="cityhead">${flag(c)}${pick('city'+i,'City '+(i+1),cityNames.filter(n=>n===name||!st.compare.includes(n)),name)}
 ${st.compare.length>1?`<button aria-label="Remove ${name}" class="icon" data-remove="${i}">${icon('x')}</button>`:''}</div>
 <button class="reading" data-city="${c.id}" title="View ${name} details"><span><small>${k==='temp'?'Avg. temp':'Precipitation'}</small><strong>${fmt(value(c,k),k)}</strong></span>
 <svg viewBox="-2 -2 114 46" aria-hidden="true"><defs><linearGradient x1="0" y1="0" x2="0" y2="1" id="shade${i}"><stop stop-color="currentColor" stop-opacity=".34"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs><path d="${path}L110 44H0Z" fill="url(#shade${i})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>${st.month?`<circle cx="${points[st.month-1][0]}" cy="${points[st.month-1][1]}" r="3" fill="currentColor"/>`:''}</svg></button></section>`;
}
function cityPanels(){
 return `<div class="selectors">${st.compare.map(citySelector).join('')}${st.compare.length<4?pick('add','Add a city',[['','Add city'],...cityNames.filter(n=>!st.compare.includes(n))],'','plus'):''}</div>`;
}
function dataModes(){
 return `<div class="view-switch" aria-label="Data view">${[['rows','table','Records'],['temp','thermometer','Temperature'],['rain','cloud-rain','Precipitation']].map(([key,symbol,title])=>`<button data-view="${key}" aria-pressed="${st.view===key}">${icon(symbol)}${title}</button>`).join('')}</div>`;
}
function climateGrid(rows){
 let k=st.view;
 const levels=k==='temp'?[10,15,20,25,30,35,40]:[1,5,15,30,60,100,150];
 const swatches=k==='temp'?['#246598','#236e9c','#44b6c2','#69d5bc','#ebcf72','#f7a151','#e76449','#b73a45']:['#e2f3f4','#b4e4e3','#76d6d5','#4db2ce','#398dbb','#2165a6','#214a8b','#193467'];
 const band=n=>levels.filter(t=>n>=t).length;
 let unit=k==='temp'?'°C':'mm';
 $('#key').innerHTML=`<span>${k==='temp'?'Monthly mean':'Monthly total'} (${unit})</span><div>${swatches.map((color,i)=>`<span style="--tone:${color}">${i?levels[i-1]+'+':'&lt;'+levels[0]}</span>`).join('')}</div>`;
 $('#dataTable').innerHTML=`<thead><tr><th><button data-sort="name">City ${icon(st.sort==='name'?st.asc?'chevron-up':'chevron-down':'chevrons-up-down')}</button></th>${months.map((m,i)=>`<th class="${i+1===st.month?'selectedMonth':''}">${m.slice(0,3)}</th>`).join('')}</tr></thead>
 <tbody>${rows.map(c=>`<tr data-city="${c.id}"><td><button>${flag(c)}${c.name}</button></td>${c.months.map((a,j)=>{
 const ix=band(+a[k].toFixed(1));let light=k==='temp'?ix>=2&&ix<=6:ix<=4;
 return `<td class="cell ${j+1===st.month?'selectedMonth':''}" title="${c.name} · ${months[j]} · ${fmt(a[k],k,true)}"><span style="background:${swatches[ix]};color:${light?'#072231':'white'}">${a[k].toFixed(1)}</span></td>`;
 }).join('')}</tr>`).join('')||'<tr><td colspan="13">No matching cities.</td></tr>'}</tbody>`;
 icons();
}
function methodStrip(){
 return `<div class="pipeline">${[['map-pinned','46','Project cities'],['calendar-days','16,790','Daily records'],['chart-line','552','Monthly summaries'],['shield-check','19/19','Validation checks']].map(([symbol,n,label])=>`<div>${icon(symbol)}<div><b>${n}</b><small>${label}</small></div></div>`).join('')}</div>`;
}
function methodCards(){
 const content=$('.method');
 const first=content.firstElementChild,second=first.nextElementSibling;
 const blocks=[];
 const collect=(symbol,title,from)=>{
 let section=document.createElement('section');section.className='panel notes';
 section.innerHTML=`<h2>${icon(symbol)}${title}</h2>`;from.forEach(node=>section.append(node));blocks.push(section);
 };
 const p=[...second.children];
 collect('database','Building the dataset',[...first.children].slice(1));
 collect('chart-no-axes-combined','Reading the numbers',p.slice(1,3));
 const example=byName('Cairo');
 blocks[1].insertAdjacentHTML('beforeend',`<div class="example"><div>${flag(example)}Cairo · 2025</div><p>July’s average daily high was <strong>${fmt(example.months[6].high,'high')}</strong>. The hottest day of the entire year reached <strong>${fmt(example.high,'high')}</strong>.</p><button data-city="${example.id}">${icon('chart-line')}View Cairo’s profile</button></div>`);
 collect('orbit','Globe coverage',p.slice(4,6));
 collect('shield-check','Checks and sources',p.slice(7));
 content.replaceChildren(...blocks);
}
document.addEventListener('click',e=>{
 const view=e.target.closest('[data-view]');
 if(view){st.view=view.dataset.view;render();return}
 const flyTo=e.target.closest('[data-locate]');
 if(!flyTo)return;
 const c=cities.find(c=>c.id===flyTo.dataset.locate);
 detail.close();
 sphere.city=c;sphere.selected=regions.find(r=>r.cities.includes(c.id));
 sphere.lat=c.lat;sphere.lon=c.lng;sphere.zoom=2.15;
 if(page==='globe')plotPlanet();else location.hash='globe';
});
