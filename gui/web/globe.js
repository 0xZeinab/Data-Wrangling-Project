const RAD=Math.PI/180;
const codes=[...new Set(cities.map(c=>c.code))].sort((a,b)=>nation(a).localeCompare(nation(b)));
function nation(code){return cities.find(c=>c.code===code)?.country}
const countryRegions=code=>regions.filter(r=>r.code===code);
for(const region of countryRegions('YE')){
 if(region.name==='Sanaa')region.name=region.cities.length?'Sanaa (capital)':'Sanaa Governorate';
}
const initialCamera={lat:16,lon:13,zoom:1};
const sphere={...initialCamera,day:false,borders:true,grid:false,clouds:true,markers:true,names:true,selected:regions.find(r=>r.cities.includes('360630')),city:byName('Cairo'),metric:'temp'};
let stage=null,paintEarth,planet=document.createElement('canvas'),animation,playing,globeObserver;
planet.id='earth';
function globe(){
 return `<div id="stage">
 <canvas id="stars"></canvas><div id="sky"></div>
 <canvas id="surface" tabindex="0" aria-label="Interactive globe. Drag to rotate, use plus and minus to zoom or use the country and region menus."></canvas>
 <svg id="leader" aria-hidden="true"><path/><circle r="3"/></svg>
 <button id="orb" aria-label="Open selected location"><span></span></button>
 <section class="finder">
 <div class="atlas-title"><span>Arab world</span><h1>Climate globe</h1></div>
 <div id="location"></div>
 </section>
 <div id="tools"><div class="switcher" role="group" aria-label="Earth lighting">
 <button data-mode="night" title="Night lighting" aria-label="Night lighting">${icon('moon')}Night</button>
 <button data-mode="day" title="Day lighting" aria-label="Day lighting">${icon('sun')}Day</button></div>
 <button id="layers" aria-expanded="false">${icon('layers')}Map layers${icon('chevron-up')}</button>
 <div id="options" hidden>${[['borders','Borders'],['names','Labels'],['markers','City markers'],['clouds','Clouds'],['grid','Grid']].map(([key,label])=>`<label><input type="checkbox" data-option="${key}" ${sphere[key]?'checked':''}>${label}</label>`).join('')}</div></div>
 <div id="zoomGlobe">${[['plus','Zoom in'],['minus','Zoom out'],['crosshair','Focus on selection'],['globe-2','Reset globe']].map(([ic,label],i)=>`<button aria-label="${label}" data-camera="${i}" title="${label}">${icon(ic)}</button>`).join('')}</div>
 <div id="guidance">${icon('mouse-pointer-2')}Drag to rotate <span></span> Scroll to zoom</div>
 <article id="inspector"></article>
 <div id="globeTip" hidden></div>
 </div>
 <section id="clockbar" aria-label="Time controls">
 <div class="timebar"><button id="play" aria-label="Play months" title="Play months">${icon('play')}</button>
 <button data-time="0" class="year">${icon('calendar-days')}<span>Full year</span> 2025</button>
 <div class="months">${months.map((m,i)=>`<button aria-label="${m} 2025" data-time="${i+1}"><span>${m.slice(0,3)}</span></button>`).join('')}</div></div>
 </section>`;
}
function regionPick(){
 const r=sphere.selected,locs=countryRegions(r.code),group=cities.filter(c=>c.code===r.code);
 function select(id,label,list,val,badge){
 return `<label class="field"><span>${label}</span><div>${badge}<em>${esc(list.find(([k])=>k===val)[1])}</em>${icon('chevron-down')}<select id="${id}" aria-label="${label}">${list.map(([k,v])=>`<option value="${k}" ${k===val?'selected':''}>${esc(v)}</option>`).join('')}</select></div></label>`;
 }
 $('#location').innerHTML=select('nation','Country',codes.map(code=>[code,nation(code)]),r.code,flag(r))+
 select('province',r.code==='EG'?'Governorate':'Region',locs.map(a=>[regions.indexOf(a),a.name]),regions.indexOf(r),icon('map-pin'))+
 (r.cities.length>1?select('localCity','City',group.filter(c=>r.cities.includes(c.id)).map(c=>[c.id,c.name]),sphere.city.id,icon('building-2')):'');
 $('#nation').onchange=e=>{const code=e.target.value;const c=cities.find(c=>c.code===code);choose(regions.find(r=>r.cities.includes(c.id)),c,true)};
 $('#province').onchange=e=>choose(regions[+e.target.value]);
 if($('#localCity'))$('#localCity').onchange=e=>choose(r,cities.find(c=>c.id===e.target.value));
}
function sample(){
 const r=sphere.selected;
 return sphere.city||{...r,...referencePoints[regions.indexOf(r)]};
}
function miniPlot(c){
 const k=sphere.metric;
 let values=c.months.map(m=>m[k]),lo=Math.min(...values),hi=Math.max(...values),w=260;
 const xy=values.map((v,i)=>[i*w/11,57-49*(v-lo)/(hi-lo||1)]);
 const line=xy.map(([x,y],i)=>i?'L'+x+','+y:'M'+x+','+y).join('');
 return `<div class="sparkHead"><b>Monthly ${k==='temp'?'temperature':'precipitation'}</b><button id="flipMetric" title="Switch chart metric" aria-label="Switch chart metric">${icon('arrow-left-right')}</button></div>
 <div class="spark"><svg viewBox="-4 0 268 73" preserveAspectRatio="none" width="100%" height="74">
 <defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".36"/><stop offset="1" stop-color="currentColor" stop-opacity=".01"/></linearGradient></defs>
 <path stroke="#849bad36" stroke-dasharray="3 4" d="M0 10H260M0 34H260M0 58H260"/>
 <path fill="url(#fade)" d="${line}L260 72H0Z"/>
 <path d="${line}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
 ${xy.map(([x,y],i)=>`<circle fill="${i+1===st.month?'white':'#092433'}" stroke="currentColor" stroke-width="1.8" cx="${x}" cy="${y}" r="${i+1===st.month?5:2.5}"/>`).join('')}</svg>
 <div>${values.map((v,i)=>`<button data-time="${i+1}" aria-label="${months[i]} ${fmt(v,k)}" title="${months[i]} · ${fmt(v,k)}">${months[i][0]}</button>`).join('')}</div></div>`;
}
function readout(){
 const r=sphere.selected,c=sample(),city=sphere.city,k=sphere.metric;
 const location=nation(c.code);
 const latlng=`${Math.abs(c.lat).toFixed(2)}° ${c.lat>=0?'N':'S'} &nbsp; ${Math.abs(c.lng).toFixed(2)}° ${c.lng>=0?'E':'W'}`;
 const stats=c.months?[['temp','thermometer','Avg. temp'],['rain','cloud-rain','Precipitation'],city?['pop','users','Population']:['area','map','Region area'],['elev','mountain','Elevation']]:[['area','map','Region area']];
 $('#inspector').innerHTML=`<div class="sensor"><span>${city?'City profile':'Reference point'}</span><small>${st.month?months[st.month-1].slice(0,3)+' 2025':'2025'}</small></div>
 <h2>${esc(c.name)}${flag(r)}</h2>
 <div class="coordinates">${location} &nbsp;·&nbsp; ${latlng}</div>
 <div class="gridstats">${stats.map(([a,i,title])=>`<div><span>${icon(i)}${title}</span><b>${a==='area'?r.area.toLocaleString('en-US')+' km²':fmt(value(c,a),a)}</b></div>`).join('')}</div>
 ${c.months?miniPlot(c):'<p>Climate data unavailable for this area.</p>'}
 ${city?'':`<div class="provider">${c.source||'Natural Earth'} · ${c.months?'Point estimate':'Boundary estimate'}</div>`}
 <button id="openProfile">${icon(city?'chart-no-axes-combined':'map-pinned')}${city?'View city details':'View region details'}</button>`;
 if($('#flipMetric'))$('#flipMetric').onclick=()=>{sphere.metric=k==='temp'?'rain':'temp';readout()};
 $('#openProfile').onclick=locationDetails;
 $$('[data-time]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.time===st.month)));
 $('#orb').setAttribute('aria-label','View '+c.name+' details');
 icons();
 if(stage)updateLink();
}
function locationDetails(){
 pauseGlobe();
 if(sphere.city)return profile(sphere.city);
 const c=sample();
 dialog(detail,`${flag(c)}${esc(c.name)}`,`<p>${nation(c.code)} · ${c.kind}</p><h3>Mapped area</h3><p>Approximately ${c.area.toLocaleString('en-US')} km² based on the Natural Earth boundary.</p>
 ${c.months?`<h3>Climate at the reference point</h3><p>This region has no city in the original dataset. The globe uses ${c.source} estimates at ${c.lat}°, ${c.lng}° for 2025. Conditions vary across the region.</p><div class="scroll"><table><thead><tr><th>Month</th><th>Temp.</th><th>Precip.</th></tr></thead><tbody>${c.months.map((m,i)=>`<tr><td>${months[i].slice(0,3)}</td><td>${fmt(m.temp,'temp')}</td><td>${fmt(m.rain,'rain')}</td></tr>`).join('')}</tbody></table></div>`:''}`);
}
function choose(r,c=null,wide=false){
 sphere.selected=r;sphere.city=c||cities.find(c=>r.cities.includes(c.id))||null;
 regionPick();readout();focusRegion(wide);
}
function pauseGlobe(){
 clearInterval(playing);playing=null;
 if($('#play')){$('#play').innerHTML=icon('play');$('#play').title='Play months';$('#play').setAttribute('aria-label','Play months');icons()}
}
function leaveGlobe(){
 if(!stage)return;
 main.onclick=null; pauseGlobe();cancelAnimationFrame(animation);globeObserver.disconnect();stage=null;
}
function enterGlobe(){
 stage=$('#stage');$('#sky').after(planet);
 regionPick();readout();
 $('#play').onclick=()=>{
 if(playing){pauseGlobe();return}
 $('#play').innerHTML=icon('pause');$('#play').title='Pause';$('#play').setAttribute('aria-label','Pause');
 function tick(){st.month=st.month%12+1;readout()}
 tick();playing=setInterval(tick,1550);
 };
 main.onclick=e=>{
 if(!stage)return;
 const item=e.target.closest('[data-time]');
 if(item){pauseGlobe();st.month=+item.dataset.time;readout()}
 if(!e.target.closest('#tools'))toggleLayers(false);
 };
 const toggleLayers=on=>{$('#options').hidden=!on;$('#layers').setAttribute('aria-expanded',String(on))};
 $('#layers').onclick=()=>toggleLayers($('#options').hidden);
 $('#orb').onclick=locationDetails;
 $$('[data-option]').forEach(input=>input.onchange=()=>{sphere[input.dataset.option]=input.checked;plotPlanet()});
 const mode=()=>$$('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(sphere.day===(b.dataset.mode==='day'))));
 $$('[data-mode]').forEach(b=>b.onclick=()=>{sphere.day=b.dataset.mode==='day';storeSetting('lighting',b.dataset.mode);mode();plotPlanet()});mode();
 $$('[data-camera]').forEach((b,i)=>b.onclick=()=>i===3?fly(initialCamera):i===2?focusRegion(false):scalePlanet(i===0?1.55:1/1.55));
 globeObserver=new ResizeObserver(sizeGlobe);globeObserver.observe(stage);globeObserver.observe($('#inspector'));
 attachGestures();sizeGlobe();
 earthImages.then(imgs=>{if(!stage)return;if(!paintEarth)paintEarth=planetRenderer(planet,imgs);plotPlanet()});
}
