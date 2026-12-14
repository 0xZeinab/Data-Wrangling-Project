const ramps={temp:['#3688d9','#43bcb6','#ffd251','#fe8935','#e74536'],rain:['#c3e9ff','#60bfe5','#368fce','#2152af','#30207d'],elev:['#e3cffa','#b1a0ee','#9470d3','#6b3cac','#3b1864'],pop:['#79d8c4','#28bca0','#10977d','#067362','#024135']};
const places=[['ALGERIA',2,27],['LIBYA',17,26],['EGYPT',29,25],['SUDAN',29,14],['SAUDI ARABIA',45,20.5],['IRAN',54.5,33],['TÜRKIYE',32,40],['CHAD',18,14],['NIGER',9,17],['MALI',-3.4,18],['ETHIOPIA',38.5,8],['YEMEN',48.5,15.5],['Atlantic Ocean',-19,29],['Mediterranean Sea',19,35.3],['Arabian Sea',59,13]];
function initMap(){
 const el=$('#map');mapView={el,x:21,y:20,z:1};
 let start;
 el.onpointerdown=e=>{
 if(e.target.closest('.zoom')||e.button!==0)return;
 start={px:e.clientX,py:e.clientY,x:mapView.x,y:mapView.y,id:e.pointerId};
 };
 el.onpointermove=e=>{
 if(!start||e.pointerId!==start.id)return;
 const dx=e.clientX-start.px,dy=e.clientY-start.py;
 if(Math.hypot(dx,dy)<5&&!mapView.suppress)return;
 el.setPointerCapture(e.pointerId);
 mapView.suppress=true;hideTip();
 mapView.x=start.x-dx/mapView.z;mapView.y=start.y+dy/mapView.z;drawMap();
 };
 function stop(){start=null;const prev=mapView;setTimeout(()=>prev.suppress=false,50)}
 el.onpointerup=el.onpointercancel=stop;
 el.onpointerleave=()=>{if(!mapView.suppress)stop()};
 el.onwheel=e=>{if(e.ctrlKey||e.metaKey){e.preventDefault();zoom(e.deltaY>0?-1:1)}};
 fitMap();
}
function fitMap(){
 const rows=filtered(), xs=rows.map(c=>c.lng),ys=rows.map(c=>c.lat);
 let w=mapView.el.clientWidth,h=mapView.el.clientHeight;
 let left=Math.min(...xs),right=Math.max(...xs),top=Math.max(...ys),bottom=Math.min(...ys);
 let z=Math.min((w-114)/(right-left),(h-145)/(top-bottom),38);
 if(!st.country)z=Math.min((w-88)/75,(h-39)/35);
 mapView.x=(left+right)/2;mapView.y=(top+bottom)/2-(st.country?27/z:0);
 mapView.base=mapView.z=Math.max(w/140,h/90,z);
 drawMap();
}
function zoom(d){
 if(!d)return fitMap();
 mapView.z=Math.min(145,Math.max(mapView.base,mapView.z*(d>0?1.55:1/1.55)));
 drawMap();
}
function expandMap(){
 const el=$('.mapPanel'),on=el.classList.toggle('expanded'),btn=$('[data-expand]');
 document.body.classList.toggle('locked',on);btn.innerHTML=icon(on?'minimize-2':'maximize-2');btn.title=on?'Collapse map':'Expand map';btn.setAttribute('aria-label',btn.title);
 for(const item of $$('body>header,.intro,.stats,.ranks,.chartgrid'))item.inert=on;
 icons();fitMap();btn.focus();
}
function drawMap(){
 const {el,z}=mapView,w=el.clientWidth,h=el.clientHeight,k=st.layer;
 const clamp=(x,min,max)=>Math.max(min,Math.min(max,x));
 const x=mapView.x=clamp(mapView.x,-50+w/(2*z),90-w/(2*z)),y=mapView.y=clamp(mapView.y,-25+h/(2*z),65-h/(2*z));
 const X=lng=>w/2+(lng-x)*z,Y=lat=>h/2+(y-lat)*z;
 Object.assign($('#tiles').style,{width:140*z+'px',height:90*z+'px',left:X(-50)+'px',top:Y(65)+'px'});
 const rows=filtered(),palette=ramps[k],range=({temp:st.month?[5,41]:[17,33],elev:[0,2300],rain:st.month?[0,Math.ceil(Math.max(4,...cities.map(c=>value(c,k)))/4)*4]:[0,920],pop:[0,24e6]})[k];
 function color(v){
 const a=clamp((v-range[0])/(range[1]-range[0])*4,0,3.999),i=Math.floor(a);
 return 'rgb('+[1,3,5].map(j=>{const channel=n=>parseInt(palette[n].slice(j,j+2),16);return Math.round(channel(i)*(1-a+i)+channel(i+1)*(a-i))}).join(',')+')';
 }
 const dims=[],items=[];
 for(let c of rows){
 const a=X(c.lng),b=Y(c.lat);
 if(a<0||a>w||b<0||b>h)continue;
 const r=Math.round(Math.min(11,(w<530?4.2:5.8)+Math.sqrt(c.pop/23.2e6)*(w<530?4:6)));
 dims.push([a-r,b-r,a+r,b+r]);items.push({c,a,b,r});
 }
 const label=(name,a,b,cls='',width=name.length*6.9)=>{
 let rect=[a-width/2,b-8,a+width/2,b+8];
 if(rect[0]<2||rect[2]>w-2||b<9||b>h-10||(rect[0]<58&&b<133&&w>510)||(rect[0]<112&&b<49&&w<=510)||rect[0]<230&&b>h-94||dims.some(([l,t,r,d])=>rect[0]<r+1&&rect[2]>l-1&&rect[1]<d+1&&rect[3]>t-1))return '';
 dims.push(rect);
 return `<span class="maplabel ${cls}" style="top:${b}px;left:${a}px">${name}</span>`;
 };
 let content='';
 for(let {c,a,b,r} of items){
 if(!st.country&&z<15&&!['Cairo','Baghdad','Riyadh','Casablanca','Dubai','Khartoum','Algiers','Mogadishu','Tripoli','Muscat','Nouakchott'].includes(c.name))continue;
 let dx=c.name.length*3.55+r+3;
 for(const [p,q] of [[a+dx,b],[a-dx,b],[a,b+r+10],[a,b-r-10]]){
 let l=label(c.name,p,q);if(l){content+=l;break}
 }
 }
 if(w>540)for(const [name,lng,lat] of places)content+=label(name,X(lng),Y(lat),/[a-z]/.test(name)?'sea':'country',name.length*8.4);
 $('#pins').innerHTML=content+items.reverse().map(({c,a,b,r})=>`<button aria-label="${c.name} ${fmt(value(c,k),k)}" class="pin" data-city="${c.id}" style="left:${a}px;top:${b}px;width:${2*r}px;height:${2*r}px;background:${color(value(c,k))}"></button>`).join('');
 $$('.pin').forEach(el=>cityHover(el,cities.find(c=>c.id===el.dataset.city),k,k==='pop'?'temp':'pop'));
 $('#scale').innerHTML=`<b>${k==='temp'?'Avg. temperature':labels[k]}${k==='pop'?' (M)':' ('+unit(k).trim()+')'}</b><div class="ramp" style="background:linear-gradient(90deg,${palette})"></div><div>${[0,.25,.5,.75,1].map(i=>`<span>${Math.round((range[0]+i*(range[1]-range[0]))/(k==='pop'?1e6:1))}</span>`).join('')}</div>`;
 $('[data-zoom="-1"]').disabled=z<=mapView.base;
 $('[data-zoom="1"]').disabled=z>=145;
}
