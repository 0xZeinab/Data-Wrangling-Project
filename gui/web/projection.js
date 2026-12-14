const clampN=(n,a,b)=>Math.min(b,Math.max(a,n));
function sizeGlobe(){
 if(!stage)return;
 let v=sphere;
 v.w=stage.clientWidth;v.h=v.w<=850?document.getElementById("inspector").offsetTop:stage.clientHeight;v.dp=Math.min(2,devicePixelRatio||1);v.mobile=v.w<=850;
 v.cx=v.w*(v.mobile?.5:.48);
 v.cy=v.mobile?(v.h+82)/2:v.h*.49;
 v.base=Math.min(v.w*(v.mobile?.437:.298),v.mobile?(v.h-82)*.44:v.h*.437);
 for(let c of [planet,$('#stars'),$('#surface')]){
 c.width=v.w*v.dp;c.height=v.h*v.dp;c.style.width=v.w+'px';c.style.height=v.h+'px';
 }
 let seed=45874,rand=()=>((seed=seed*16807%2147483647)/2147483647);
 const ctx=$('#stars').getContext('2d');ctx.scale(v.dp,v.dp);
 for(let j=0;j<v.w*v.h/670;j++){
 const x=rand()*v.w,y=rand()*v.h,rad=Math.pow(rand(),5)*.92+.22;
 ctx.fillStyle=`rgba(184,213,255,${.18+rand()*.7})`;
 ctx.beginPath();ctx.arc(x,y,rad,0,Math.PI*2);ctx.fill();
 if(rad>1.05&&!bright()){const g=ctx.createRadialGradient(x,y,0,x,y,6);g.addColorStop(0,'#669dff65');g.addColorStop(1,'#5286ff00');ctx.fillStyle=g;ctx.fillRect(x-6,y-6,12,12)}
 }
 plotPlanet();
}
function project(lon,lat){
 let v=sphere,a=(lon-v.lon)*RAD,b=lat*RAD,x=Math.sin(a)*Math.cos(b),y=Math.sin(b),z=Math.cos(a)*Math.cos(b);
 return [v.cx+x*v.r,v.cy-(y*v.cos-z*v.sin)*v.r,z*v.cos+y*v.sin];
}
function earthPoint(x,y){
 const v=sphere,a=(x-v.cx)/v.r,b=(v.cy-y)/v.r,zz=1-a*a-b*b;
 if(zz<0)return null;
 const z=Math.sqrt(zz);
 return [((v.lon+Math.atan2(a,z*v.cos-b*v.sin)/RAD+540)%360)-180,Math.asin(clampN(b*v.cos+z*v.sin,-1,1))/RAD];
}
function contains(g,[x,y]){
 return g.paths.some(path=>{
 let inside=false;
 for(let i=0,j=path.length-1;i<path.length;j=i++){
 const [a,b]=path[i],[c,d]=path[j];
 if((b>y)!==(d>y)&&x<(c-a)*(y-b)/(d-b)+a)inside=!inside;
 }
 return inside;
 });
}
function outline(ctx,shape,stroke,width,fill=''){
 let v=sphere;
 ctx.beginPath();
 for(let points of shape.paths){
 let first=true;
 if(!points.cache)points.cache=points.map(([lon,lat])=>[Math.cos(lon*RAD)*Math.cos(lat*RAD),Math.sin(lon*RAD)*Math.cos(lat*RAD),Math.sin(lat*RAD)]);
 for(let point of points.cache){
 const a=point[0],b=point[1],c=point[2],z=a*v.cl+b*v.sl;
 if(z*v.cos+c*v.sin<.002){first=true;continue}
 const x=v.cx+(b*v.cl-a*v.sl)*v.r,y=v.cy-(c*v.cos-z*v.sin)*v.r;
 if(first){ctx.moveTo(x,y);first=false}else ctx.lineTo(x,y);
 }
 }
 if(fill){ctx.fillStyle=fill;ctx.fill()}
 ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();
}
const graticule={paths:[]};
for(let i=-80;i<=80;i+=10)graticule.paths.push(Array.from({length:181},(_,j)=>[2*j-180,i]));
for(let i=-180;i<180;i+=10)graticule.paths.push(Array.from({length:91},(_,j)=>[i,j*2-90]));
function plotPlanet(){
 if(!stage)return;
 const v=sphere;
 v.r=v.base*v.zoom;stage.classList.toggle('closer',v.zoom>1.18);
 v.cl=Math.cos(v.lon*RAD);v.sl=Math.sin(v.lon*RAD);v.cos=Math.cos(v.lat*RAD);v.sin=Math.sin(v.lat*RAD);
 if(paintEarth)paintEarth(v);
 const ctx=$('#surface').getContext('2d');
 ctx.setTransform(v.dp,0,0,v.dp,0,0);
 ctx.clearRect(0,0,v.w,v.h);
 ctx.save();ctx.beginPath();ctx.arc(v.cx,v.cy,v.r,0,2*Math.PI);ctx.clip();
 const sel=v.selected,group=countryRegions(sel.code);
 if(v.grid)outline(ctx,graticule,'rgba(145,218,255,.23)',.65);
 ctx.lineJoin='round';
 if(v.borders){
 for(let land of world){
 let selected=land.code===sel.code;
 let active=codes.includes(land.code);
 if(v.zoom>3&&!active)continue;
 outline(ctx,land,selected?'#60fdeb':active?'#b6e0f7b8':'#b4dafa55',selected?1.5:active?.9:.55,selected&&project(sel.lng,sel.lat)[2]>.25?'#12dfc14a':'');
 }
 if(v.zoom>1.55)for(let area of group)outline(ctx,area,v.day?'#edf9ffcf':'#a7e9ffc0',v.zoom>3?1.1:.6,'#08223419');
 }
 if(project(sel.lng,sel.lat)[2]>.17){
 ctx.shadowBlur=9;ctx.shadowColor='#12e5e4';outline(ctx,sel,'#74fff8',1.8,'#12eacf56');ctx.shadowBlur=0;
 }
 if(v.hover&&v.hover!==sel)outline(ctx,v.hover,'#a3fff8',1.5,'#43e6dd40');
 const c=sample(),[sx,sy]=project(c.lng,c.lat);
 const used=[[sx-18,sy-18,sx+18,sy+18]];
 v.hits=[];
 let captions=[];
 if(v.markers){
 for(let city of cities){
 let [x,y,z]=project(city.lng,city.lat);
 if(!v.mobile&&v.zoom>1.18&&x<v.w*.247)continue;
 if(city===v.city||z<.035||x<0||x>v.w||y<0||y>v.h)continue;
 const size=v.zoom>2?4:v.mobile?1.9:2.75;
 used.push([x-4,y-4,x+4,y+4]);v.hits.push({city,x,y});
 ctx.beginPath();ctx.arc(x,y,size,0,2*Math.PI);
 ctx.shadowBlur=7;ctx.shadowColor='#6bd9ff';ctx.fillStyle='#f1ffff';ctx.fill();ctx.shadowBlur=0;
 ctx.strokeStyle='#179acf';ctx.lineWidth=1.1;ctx.stroke();
 if(v.zoom>2.25||['Riyadh','Casablanca','Khartoum','Baghdad','Mogadishu','Algiers','Dubai'].includes(city.name))captions.push([city.name,x,y]);
 }
 }
 if(v.names){
 function caption(name,x,y,regional=false){
 ctx.font=(regional?'500 ':'590 ')+(v.mobile?10.5:12)+'px Inter, sans-serif';
 let w=ctx.measureText(name).width+7;
 for(let [cx,cy] of regional?[[x,y]]:[[x+w*.5+6,y],[x-w*.5-6,y],[x,y+14],[x,y-14]]){
 let l=cx-w*.5,r=l+w;
 if((!v.mobile&&v.zoom>1.18&&l<v.w*.247)||l<0||r>v.w||cy<3||cy>v.h-6||used.some(([a,b,c,d])=>a<r&&b<cy+8&&c>l&&d>cy-8))continue;
 used.push([l,cy-8,r,cy+8]);ctx.textAlign='center';ctx.textBaseline='middle';ctx.strokeStyle='rgba(1,11,25,.68)';ctx.lineWidth=3;
 ctx.strokeText(name,cx,cy);ctx.fillStyle=regional?'#cddde4':'#f0faff';ctx.fillText(name,cx,cy);break;
 }
 }
 captions.forEach(a=>caption(...a));
 if(v.zoom>2.5)for(let r of group){
 const [x,y,z]=project(r.lng,r.lat);if(!captions.some(([name])=>name===r.name)&&r!==sel&&z>.5&&r.area*v.r*v.r>25000000000)caption(r.name,x,y,true)
 }
 }
 ctx.restore();
 if(v.zoom<=1.05){
 ctx.save();ctx.translate(v.cx,v.cy);ctx.strokeStyle=bright()?'#25557968':'#86d7ff44';ctx.lineWidth=.7;
 for(let a=0;a<180;a++){let r=v.r+13;ctx.beginPath();ctx.moveTo(0,r);ctx.lineTo(0,r+(a%5===0?7:2));ctx.stroke();ctx.rotate(Math.PI/90)}
 ctx.restore();
 }
 updateLink();
}
function updateLink(){
 if(!stage||!sphere.r)return;
 const c=sample(),[a,b,z]=project(c.lng,c.lat),v=sphere;
 let hidden=z<.05||a<5||b<5||a>v.w-5||b>v.h-5;
 let orb=$('#orb'),link=$('#leader'),card=$('#inspector');
 const near=card.offsetLeft,cardTop=card.getBoundingClientRect().top-stage.getBoundingClientRect().top;
 if(!v.mobile&&a>near-3&&b>=cardTop&&b<=cardTop+card.offsetHeight)hidden=true;
 orb.hidden=hidden;link.style.display=hidden?'none':'';
 if(hidden)return;
 orb.style.left=a+'px';orb.style.top=b+'px';
 const x=v.mobile?v.w*.77:near,y=v.mobile?v.h:cardTop+47;
 const d=Math.min(Math.abs(a-x)*.48,Math.abs(b-y));
 const mid=v.mobile?`L${x} ${b+Math.min(70,(y-b)*.6)}`:`L${a+Math.sign(x-a)*d} ${y}`;
 link.querySelector('path').setAttribute('d',`M${a} ${b}${mid} L${x} ${y}`);
 link.querySelector('circle').setAttribute('cx',x);link.querySelector('circle').setAttribute('cy',y);
}
function fly(target){
 cancelAnimationFrame(animation);
 const v=sphere,start=performance.now(),a=v.lat,b=v.lon,k=v.zoom;
 const delta=((target.lon-b+540)%360)-180;
 const duration=matchMedia('(prefers-reduced-motion: reduce)').matches?0:680;
 function step(time){
 if(!stage)return;
 const f=duration?clampN((time-start)/duration,0,1):1,t=f*f*(3-2*f);
 v.moving=f<1;
 v.lat=a+(target.lat-a)*t;v.lon=((b+delta*t+540)%360)-180;
 v.zoom=k*Math.pow(target.zoom/k,t)*Math.pow(1/Math.max(1,Math.min(k,target.zoom)*Math.min(1,Math.abs(delta)/45)),Math.sin(Math.PI*t));
 plotPlanet();if(f<1)animation=requestAnimationFrame(step);
 }
 animation=requestAnimationFrame(step);
}
function focusRegion(wide){
 sphere.hover=null;$('#globeTip').hidden=true;
 let c=sample(),r=sphere.selected,group=countryRegions(r.code),points=group.flatMap(f=>f.paths.flat(1));
 let xs=points.map(a=>a[0]),ys=points.map(a=>a[1]),west=Math.min(...xs),east=Math.max(...xs),south=Math.min(...ys),north=Math.max(...ys);
 let zoom=clampN(Math.min(85/(east-west),75/(north-south)),2.4,38);
 let coords=r.paths.flat(),dx=Math.max(...coords.map(p=>Math.abs(p[0]-c.lng))),dy=Math.max(...coords.map(p=>Math.abs(p[1]-c.lat)));
 const z=clampN(Math.min(31/dx,31/dy),zoom*1.24,58);
 fly({lat:wide?(south+north)/2:c.lat,lon:wide?(west+east)/2:c.lng,zoom:wide?zoom:z});
}
function scalePlanet(ratio){
 cancelAnimationFrame(animation);sphere.moving=false;
 sphere.zoom=clampN(sphere.zoom*ratio,.66,78);plotPlanet();
}
function attachGestures(){
 let v=sphere,el=$('#surface'),pop=$('#globeTip'),points=new Map(),gesture=null,frame;
 const distance=()=>{const [a,b]=[...points.values()];return Math.hypot(a.x-b.x,a.y-b.y)};
 const position=e=>{let b=el.getBoundingClientRect();return {x:e.clientX-b.x,y:e.clientY-b.y}};
 function hit(x,y){
 const ll=earthPoint(x,y);if(!ll)return;
 let closest=null,min=v.mobile?13:8;
 for(let h of v.hits||[]){let d=Math.hypot(h.x-x,h.y-y);if(d<min){min=d;closest=h.city}}
 if(closest)return {city:closest,area:regions.find(f=>f.cities.includes(closest.id))};
 const country=world.find(f=>codes.includes(f.code)&&contains(f,ll));
 if(!country)return;
 return {area:countryRegions(country.code).sort((a,b)=>a.area-b.area).find(f=>contains(f,ll))||countryRegions(country.code)[0],country};
 }
 function clear(){pop.hidden=true;if(v.hover){v.hover=null;plotPlanet()}}
 el.onpointerdown=e=>{
 if(e.button!==0)return;
 cancelAnimationFrame(animation);clear();
 el.setPointerCapture(e.pointerId);
 let p=position(e);points.set(e.pointerId,p);
 gesture={...p,lat:v.lat,lon:v.lon,zoom:v.zoom,r:v.r,drag:points.size>1,span:points.size>1?distance():0};
 };
 el.onpointermove=e=>{
 const p=position(e);cancelAnimationFrame(frame);
 frame=requestAnimationFrame(()=>{
 if(!stage||!el.isConnected)return;
 if(!gesture){
 if(e.pointerType==='touch')return;
 let h=hit(p.x,p.y);
 if(!h){clear();el.style.cursor='grab';return}
 el.style.cursor='pointer';
 const focus=h.city||v.zoom>2&&h.area.code===v.selected.code;
 pop.textContent=h.city?h.city.name+', '+h.city.country:focus?h.area.name:nation(h.area.code);
 pop.hidden=false;pop.style.left=Math.min(p.x+13,v.w-pop.offsetWidth-10)+'px';pop.style.top=Math.max(9,p.y-38)+'px';
 let highlight=h.city?null:focus?h.area:h.country;
 if(v.hover!==highlight){v.hover=highlight;plotPlanet()}return;
 }
 const g=gesture;points.set(e.pointerId,p);
 let dx=p.x-g.x,dy=p.y-g.y;
 if(points.size>1&&g.span){v.zoom=clampN(g.zoom*distance()/g.span,.66,78)}
 else if(!g.span&&Math.hypot(dx,dy)>3){
 g.drag=true;
 v.lon=((g.lon-dx/Math.max(.25,Math.cos(g.lat*RAD))/g.r/RAD+5580)%360)-180;
 v.lat=clampN(g.lat+dy/g.r/RAD,-89,89);
 }else return;
 v.moving=true;plotPlanet();
 });
 };
 function end(e){
 cancelAnimationFrame(frame);
 let g=gesture;points.delete(e.pointerId);gesture=null;
 if(g&&!g.span&&e.type==='pointerup'){
 const last=position(e),dx=last.x-g.x,dy=last.y-g.y;
 if(Math.hypot(dx,dy)>4){
 g.drag=true;
 v.lon=((g.lon-dx/Math.max(.25,Math.cos(g.lat*RAD))/g.r/RAD+5580)%360)-180;
 v.lat=clampN(g.lat+dy/g.r/RAD,-89,89);
 }
 }
 v.moving=false;plotPlanet();
 if(!g||g.drag||e.type!=='pointerup')return;
 const p=position(e);if(Math.hypot(p.x-g.x,p.y-g.y)>6)return;
 const h=hit(p.x,p.y);if(!h)return;
 if(h.city)choose(h.area,h.city);
 else if(v.zoom>2&&h.area.code===v.selected.code)choose(h.area);
 else{let c=cities.find(c=>c.code===h.area.code);choose(regions.find(f=>f.cities.includes(c.id)),c,true)}
 }
 el.onpointerup=el.onpointercancel=end;
 el.onpointerleave=()=>{cancelAnimationFrame(frame);clear()};
 el.onwheel=e=>{e.preventDefault();clear();scalePlanet(Math.exp(-clampN(e.deltaY,-140,140)*.0023))};
 el.onkeydown=e=>{
 if(['+','=','-'].includes(e.key))scalePlanet(e.key==='-'?.8:1.25);
 if(e.key.startsWith('Arrow')){e.preventDefault();v.lon=((v.lon+((e.key==='ArrowRight')-(e.key==='ArrowLeft'))*9/v.zoom+540)%360)-180;v.lat=clampN(v.lat+((e.key==='ArrowUp')-(e.key==='ArrowDown'))*9/v.zoom,-89,89);plotPlanet()}
 };
}
