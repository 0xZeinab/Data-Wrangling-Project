const palette=['var(--a)','var(--b)','var(--c)','var(--d)','var(--e)'];
const path=(x,y,X,Y,color='var(--grid)',extra='')=>`<line x1="${x}" x2="${X}" y1="${y}" y2="${Y}" stroke="${color}" ${extra}/>`;
const txt=(x,y,t,anchor='middle')=>`<text x="${x}" y="${y}" text-anchor="${anchor}">${t}</text>`;
function frame(el,height,desc){
 let w=el.clientWidth,h=height,l=51,r=w-24,t=16,b=h-30;
 return {w,h,l,r,t,b,svg:`<svg width="100%" height="${h}" viewBox="0 0 ${w} ${h}" aria-label="${desc}">`};
}
function drawCharts(){
 if(page==='overview'){
 let rows=filtered();
 lineChart($('#trend'),rows.slice(0,5),st.trend);
 scatter(rows);
 }
 if(page==='compare')lineChart($('#compareChart'),st.compare.map(byName),st.comparison);
 if(detail.open&&$('#single'))lineChart($('#single'),[byName($('#detail h2').textContent.trim())],'temp');
}
function lineChart(el,rows,k){
 const single=el.id==='single';
 let {w,l,r,t,b,svg}=frame(el,single?164:el.id==='trend'?248:288,`2025 monthly ${labels[k].toLowerCase()}`);
 let max=Math.max(...rows.flatMap(c=>c.months.map(m=>m[k]))),step=Math.max(1,Math.ceil(max/20)*5);
 if(max<10)step=Math.max(1,Math.ceil(max/4));
 let x=i=>l+i*(r-l)/11,y=v=>b-v/(step*4)*(b-t);
 for(let j=0;j<=4;j++){
 let v=j*step,Y=y(v);
 svg+=path(l,Y,r,Y)+txt(l-8,Y+4,v+(k==='temp'?'°':' mm'),'end');
 }
 for(let i=0;i<12;i++)svg+=txt(x(i),b+22,months[i].slice(0,w<425?1:3));
 if(st.month)svg+=path(x(st.month-1),t,x(st.month-1),b,'#879b9a','stroke-dasharray="4 3"');
 rows.forEach((c,j)=>{
 let coords=c.months.map((m,i)=>[x(i),y(m[k])]);
 svg+=`<polyline points="${coords.join(' ')}" fill="none" stroke="${palette[j]}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.6"/>`;
 coords.forEach(([a,v],i)=>svg+=`<circle cx="${a}" cy="${v}" r="${i===st.month-1?5:3.3}" fill="${palette[j]}" stroke="var(--panel)" stroke-width="1.3"/>`);
 });
 months.forEach((m,i)=>{
 let dx=(r-l)/22;
 svg+=`<rect class="hit" data-i="${i}" x="${x(i)-dx}" y="0" width="${dx*2}" height="${b+10}" fill="transparent"><title>${m} · ${rows.map(c=>c.name+' '+fmt(c.months[i][k],k)).join(', ')}</title></rect>`;
 });
 el.innerHTML=(single?'':`<div class="legend">${rows.map((c,j)=>`<button data-city="${c.id}"><span style="background:${palette[j]}"></span>${c.name}</button>`).join('')}</div>`)+svg+'</svg>';
 el.querySelectorAll('.hit').forEach(el=>{
 let i=+el.dataset.i;
 el.onpointermove=e=>showTip(e,`<strong>${months[i]} 2025</strong>`+rows.map((c,j)=>`<div><span style="color:${palette[j]}">●</span> ${c.name} <b>${fmt(c.months[i][k],k,true)}</b></div>`).join(''));
 el.onpointerleave=hideTip;el.querySelector('title').remove();
 });
}
function scatter(rows){
 const el=$('#scatter'),{l,r,t,b,svg:start,w}=frame(el,248,`${labels[st.x]} vs. ${metricName(st.y)}`);
 let svg=start;
 const points=rows.map(c=>[value(c,st.x)/(st.x==='pop'?1e6:1),value(c,st.y),c]);
 const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
 const avg=a=>a.reduce((v,n)=>v+n,0)/a.length,meanX=avg(xs),meanY=avg(ys);
 let minY=Math.min(...ys),maxY=Math.max(...ys),maxX=Math.max(...xs);
 const scale=n=>{let f=10**Math.floor(Math.log10(Math.max(.1,n)));return Math.ceil(n/f)*f};
 let stepX=scale(maxX/5),stepY=scale(Math.max(1,(maxY-minY)/4)),low=Math.floor(minY/stepY)*stepY;
 if(low+stepY*4<maxY)stepY+=Math.ceil((maxY-low-stepY*4)/4);
 let X=v=>l+v/(stepX*5)*(r-l),Y=v=>b-(v-low)/(stepY*4)*(b-t);
 for(let i=0;i<=4;i++){
 let v=low+i*stepY;
 svg+=path(l,Y(v),r,Y(v))+txt(l-7,Y(v)+4,v+(st.y==='rain'?' mm':'°'),'end');
 }
 for(let i=0;i<=5;i++)if(w>390||[0,2,5].includes(i))svg+=txt(X(i*stepX),b+22,+(i*stepX).toFixed(1)+(st.x==='pop'?'M':' m'));
 const xx=avg(xs.map(v=>(v-meanX)**2)),yy=avg(ys.map(v=>(v-meanY)**2)),xy=avg(points.map(([x,y])=>(x-meanX)*(y-meanY)));
 let corr='—';
 if(xx&&yy){
 const predict=x=>meanY+xy/xx*(x-meanX),a=Math.min(...xs);
 corr=(xy/Math.sqrt(xx*yy)).toFixed(2);
 svg+=`<clipPath id="clip"><rect x="${l}" y="${t}" width="${r-l}" height="${b-t}"/></clipPath>`+path(X(a),Y(predict(a)),X(maxX),Y(predict(maxX)),'var(--sub)','stroke-dasharray="6 5" stroke-width="1.8" clip-path="url(#clip)"');
 }
 for(let [x,y,c] of points)svg+=`<circle class="point" tabindex="0" aria-label="${c.name}" data-city="${c.id}" cx="${X(x)}" cy="${Y(y)}" r="5.8" fill="var(--accent)" fill-opacity=".72" stroke="var(--panel)"/>`;
 el.innerHTML=svg+`</svg><div class="relation">Pearson’s r <b>${corr}</b>${corr==='—'?' · Insufficient variation':''}</div>`;
 el.querySelectorAll('.point').forEach(el=>{
 cityHover(el,cities.find(c=>c.id===el.dataset.city),st.x,st.y);
 el.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();profile(cities.find(c=>c.id===el.dataset.city))}};
 });
}
