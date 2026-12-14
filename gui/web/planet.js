// Orthographic camera. Each screen ray intersects a sphere in camera space.
// The inverse rotation maps the surface normal to equirectangular texture coordinates.
const earthImages=Promise.all(Object.values(earthTextures).map(src=>{
 const image=new Image(); image.src=src;return image.decode().then(()=>image);
}));
function planetRenderer(canvas,images){
 const gl=canvas.getContext('webgl',{alpha:true,antialias:false,preserveDrawingBuffer:true,premultipliedAlpha:false});
 if(!gl)return softwarePlanet(canvas,images);
 const program=gl.createProgram();
 function compile(kind,src){
  const shader=gl.createShader(kind);gl.shaderSource(shader,src);gl.compileShader(shader);
  if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
  gl.attachShader(program,shader);gl.deleteShader(shader);
 }
 compile(gl.VERTEX_SHADER,`attribute vec2 xy;void main(){gl_Position=vec4(xy,0.,1.);}`);
 compile(gl.FRAGMENT_SHADER,`precision highp float;
 uniform vec3 ball;
 uniform vec2 camera;
 uniform sampler2D land,night,cloud;
 uniform float day,mist,zoom;
 void main(){
 vec2 p=(gl_FragCoord.xy-ball.xy)/ball.z;
 float radius=length(p);
 if(radius>1.0){
  float d=radius-1.;
  if(d>.35)discard;
  gl_FragColor=vec4(mix(vec3(.02,.35,.95),vec3(.29,.87,1.),exp(-d*70.)),
    .65*exp(-d*90.)+.32*exp(-d*19.)+.09*exp(-d*7.));
  return;
 }
 float z=sqrt(max(0.,1.-dot(p,p))),s=sin(camera.y),c=cos(camera.y);
 vec3 n=vec3(p,z);
 float lat=asin(clamp(p.y*c+z*s,-1.,1.));
 float lon=camera.x+atan(p.x,z*c-p.y*s);
 vec2 uv=vec2(.5+lon/6.283185307,.5-lat/3.14159265);
 vec3 albedo=texture2D(land,uv).rgb;
 vec3 lights=texture2D(night,uv).rgb;
 vec4 cloudData=texture2D(cloud,uv);
 float gray=dot(albedo,vec3(.36,.52,.12));
 float ocean=smoothstep(.0,.16,albedo.b-albedo.r);
 float sun=dot(n,normalize(vec3(-.6,.7,.65)));
 float glow=smoothstep(-.4,.97,sun);
 float low=clamp((zoom-1.)*.32,.0,1.);
 float landTone=gray*(1.-.58*ocean);
 vec3 dark=vec3(.008,.033,.077)+vec3(.016,.076,.154)*glow;
 dark+=vec3(.15,.29,.38)*pow(landTone,.8)*(.48+.74*glow);
 dark+=vec3(.012,.052,.079)*(1.-ocean)*smoothstep(.08,.18,gray);
 float lit=pow(clamp(lights.r*3.3-lights.b*.32-.12,0.,1.),1.35);
 dark+=lit*vec3(1.24,.78,.29)*(1.12-.74*low);
 float clouds=cloudData.a*cloudData.r*mist;
 dark+=clouds*vec3(.34,.46,.59)*(.16+.85*glow)*(1.-.78*low);
 vec3 bright=albedo*vec3(.93,.98,1.12)+ocean*vec3(.01,.075,.13);
 bright=mix(bright,vec3(.98),clouds*.72*(1.-.75*low));
 bright=bright*(.47+.69*glow)+vec3(.018,.035,.07);
 vec3 color=mix(dark,bright,day);
 color+=vec3(.02,.24,.55)*pow(1.-z,2.7)*(.42+.7*glow);
 color+=vec3(.37,.78,1.)*pow(1.-z,12.)*(.85+.3*glow);
 gl_FragColor=vec4(color,1.);
 }`);
 gl.linkProgram(program);
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 gl.useProgram(program);
 const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
 gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);
 const pos=gl.getAttribLocation(program,'xy');gl.enableVertexAttribArray(pos);gl.vertexAttribPointer(pos,2,gl.FLOAT,false,0,0);
 const uniform=k=>gl.getUniformLocation(program,k);
 images.forEach((im,i)=>{
  gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
  gl.generateMipmap(gl.TEXTURE_2D);gl.uniform1i(uniform(['land','night','cloud'][i]),i);
 });
 return v=>{
 gl.viewport(0,0,canvas.width,canvas.height);
 gl.clear(gl.COLOR_BUFFER_BIT);
 gl.uniform3f(uniform('ball'),v.cx*v.dp,canvas.height-v.cy*v.dp,v.r*v.dp);
 gl.uniform2f(uniform('camera'),v.lon*RAD,v.lat*RAD);
 gl.uniform1f(uniform('day'),+v.day);
 gl.uniform1f(uniform('zoom'),v.zoom);
 gl.uniform1f(uniform('mist'),+v.clouds);
 gl.drawArrays(gl.TRIANGLES,0,3);
 };
}
function softwarePlanet(canvas,images){
 const ctx=canvas.getContext('2d'),buffer=document.createElement('canvas'),out=buffer.getContext('2d');
 const layers=images.map(im=>{
 let tmp=document.createElement('canvas');tmp.width=2048;tmp.height=1024;
 const g=tmp.getContext('2d');g.drawImage(im,0,0,2048,1024);
 return g.getImageData(0,0,2048,1024).data;
 });
 const [land,night,cloud]=layers;
 return v=>{
 const d=Math.min(v.dp,v.moving?.55:1.25),w=buffer.width=Math.round(v.w*d),h=buffer.height=Math.round(v.h*d),im=out.createImageData(w,h);
 const c=Math.cos(v.lat*RAD),s=Math.sin(v.lat*RAD),r=v.r*d;
 for(let j=Math.max(0,Math.floor(v.cy*d-r));j<Math.min(h,v.cy*d+r);j++){
 const y=(v.cy*d-j)/r;
 for(let i=Math.max(0,Math.floor(v.cx*d-r));i<Math.min(w,v.cx*d+r);i++){
 const x=(i-v.cx*d)/r,z2=1-x*x-y*y;if(z2<0)continue;
 const z=Math.sqrt(z2),u=Math.atan2(x,z*c-y*s)/(2*Math.PI)+v.lon/360+.5,b=.5-Math.asin(y*c+z*s)/Math.PI;
 const offset=4*(Math.min(1023,b*1024|0)*2048+((u*2048+4096|0)&2047)),o=(j*w+i)*4;
 let f=.73+.25*(y-x),light=Math.max(0,night[offset]*2.6-night[offset+2]*.32-30),a=Math.pow(1-z,3),m=v.clouds?cloud[offset]*cloud[offset+3]/255:0;
 im.data[o]=v.day?land[offset]*f+m*.58:5+land[offset]*.15*f+light*1.22+m*.19;
 im.data[o+1]=(v.day?land[offset+1]*f+m*.58:20+land[offset]*.36*f+light*.85+m*.31)+a*99;
 im.data[o+2]=(v.day?land[offset+2]*f+m*.58:44+land[offset]*.48*f+light*.48+m*.36)+a*208;
 im.data[o+3]=255;
 }}
 out.putImageData(im,0,0);ctx.clearRect(0,0,canvas.width,canvas.height);
 ctx.save();
 if(v.zoom>5)ctx.filter='blur('+Math.min(14,v.r*v.dp/1150)+'px)';
 ctx.drawImage(buffer,0,0,canvas.width,canvas.height);
 ctx.restore();
 };
}
