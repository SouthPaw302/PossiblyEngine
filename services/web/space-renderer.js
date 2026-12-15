// Independent WebGL2 renderer, no Godot iframe or external graphics dependency.
const color=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255);
const mix=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*Math.max(0,Math.min(1,t)));
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
export function sceneGeometry(packet,atlas=false){
 const mesh=[],lines=[],points=[],p=atlas?packet:packet.geometry;
 const add=(out,v,c,size=1)=>out.push(...v.map(Number),...c,size);
 const triangle=(a,b,c,shade)=>{
   const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]);
   const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
   for(const x of [a,b,c])add(mesh,x,shade(x));
 };
 if(p.terrain){
   const t=p.terrain,n=t.size,h=t.heights;
   const pos=(x,y)=>[x-(n-1)/2,y-(n-1)/2,Number(h[y][x])*.14-6];
   const shade=v=>mix(color('#25524b'),color('#dfce9b'),(v[2]+6)/14);
   for(let y=0;y<n-1;y++)for(let x=0;x<n-1;x++){
      const a=pos(x,y),b=pos(x,y+1),c=pos(x+1,y),d=pos(x+1,y+1);
      triangle(a,b,c,shade);triangle(c,b,d,shade);
   }
   for(const [x,y] of t.probes){const v=pos(x,y);v[2]+=.6;add(points,v,color('#6ce0c1'),10)}
 }
 if(p.surface){
   const s=p.surface;const shade=v=>mix(color('#36584c'),color('#d9c49b'),(Number(v[2])+4)/8);
   for(let i=0;i<s.triangles.length;i+=3){
      const [a,b,c]=s.triangles.slice(i,i+3).map(j=>s.vertices[j]);
      if(a&&b&&c)triangle(a,b,c,shade);
   }
 }
 for(const s of p.stars||[])add(points,[2*Number(s.x),2*Number(s.y),2*Number(s.z)],color(s.selected?'#ffd27d':s.admitted?'#c9e5ff':'#35445a'),s.selected?16:s.admitted?10:5);
 for(const s of p.points||[]){
   if(p.surface&&!s.selected)continue;
   add(points,s.xyz,color(s.selected?'#ffd27d':s.style?.color||'#9dcfff'),s.selected?14:clamp((s.style?.radius||.15)*27,4,13));
 }
 for(const l of p.lines||[]){for(let j=1;j<l.vertices.length;j++){
   const c=color(l.selected?'#ffd27d':'#54aeb9');
   add(lines,l.vertices[j-1],c);add(lines,l.vertices[j],c);
 }}
 return {mesh,lines,points};
}
const vertex='#version 300 es\nprecision highp float;\nin vec3 position;in vec3 tint;in float pointSize;uniform vec2 angles;uniform float scale;uniform float aspect;uniform float dpr;out vec3 vColor;out vec3 world;void main(){float ca=cos(angles.x),sa=sin(angles.x),cp=cos(angles.y),sp=sin(angles.y);float x=position.x*ca-position.y*sa;float y=position.x*sa+position.y*ca;float z=position.z;gl_Position=vec4(x*scale/aspect,(z*cp-y*sp)*scale,(y*cp+z*sp)*scale*.25,1.);gl_PointSize=pointSize*dpr;vColor=tint;world=position;}';
const fragment=`#version 300 es
precision highp float;
in vec3 vColor;in vec3 world;uniform int mode;uniform bool detailReady;uniform sampler2D albedoMap;uniform sampler2D normalMap;uniform sampler2D roughMap;uniform bool stellar;out vec4 pixel;
void main(){
 if(mode==2){
   vec2 uv=gl_PointCoord*2.-1.;float r=length(uv);if(r>1.)discard;
   float z=sqrt(max(0.,1.-r*r));
   vec3 normal=vec3(uv.x,-uv.y,z);
   float lit=.3+.7*max(0.,dot(normal,normalize(vec3(-.45,.6,.8))));
   float rim=smoothstep(.82,1.,r);
   vec3 c=stellar?vColor*(.62+.7*exp(-5.*r*r)):vColor*lit;
   pixel=vec4(mix(c,vColor*.25,rim*.7),1.);return;
 }
 if(mode==1){pixel=vec4(vColor,1.);return;}
 vec3 n=normalize(cross(dFdx(world),dFdy(world)));if(n.z<0.)n=-n;
 vec2 uv=world.xy*.35;vec3 material=vColor;float rough=.9;
 if(detailReady){
   material*=texture(albedoMap,uv).rgb;
   vec3 map=texture(normalMap,uv).rgb*2.-1.;
   n=normalize(n+vec3(map.xy*.35,0.));rough=texture(roughMap,uv).r;
 }
 float sun=max(0.,dot(n,normalize(vec3(-.36,.45,.817))));
 vec3 c=material*(.43+.75*sun);
 float slope=1.-abs(n.z);c=mix(c,c*vec3(.79,.84,.88),slope*.4);
 c+=vec3(.09,.08,.06)*pow(sun,12.)*(1.-rough);
 pixel=vec4(clamp(c,0.,1.),1.);
}`;
export function createRenderer(canvas){
 const gl=canvas.getContext('webgl2',{antialias:true,alpha:false,preserveDrawingBuffer:true});
 if(!gl)throw Error('WebGL 2 unavailable. Use the Godot viewer or a WebGL-enabled browser.');
 const compile=(type,source)=>{const shader=gl.createShader(type);gl.shaderSource(shader,source);gl.compileShader(shader);if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));return shader};
 const program=gl.createProgram();gl.attachShader(program,compile(gl.VERTEX_SHADER,vertex));gl.attachShader(program,compile(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 const buffer=gl.createBuffer(),vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
 for(const [name,size,offset] of [['position',3,0],['tint',3,12],['pointSize',1,24]]){const loc=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,size,gl.FLOAT,false,28,offset)}
 const uniform=n=>gl.getUniformLocation(program,n);let geometry={mesh:[],lines:[],points:[]},stellar=false,ready=0,last=[42,34,100],quality='high';
 const textures=['terrain-albedo.png','terrain-normal.png','terrain-roughness.png'].map((name,i)=>{
   const t=gl.createTexture();gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(i===1?[128,128,255,255]:[255,255,255,255]));
   const img=new Image();img.onload=()=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.REPEAT);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.REPEAT);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.generateMipmap(gl.TEXTURE_2D);ready++;draw(...last)};img.src='/media/'+name;return t;
 });
 const gpu={mesh:gl.createBuffer(),lines:gl.createBuffer(),points:gl.createBuffer()};
 let radius=1,comparisonRadius=null;
 function draw(orbit=42,pitch=34,zoom=100){
   const rect=canvas.getBoundingClientRect();if(!rect.width||!rect.height)return;
   last=[orbit,pitch,zoom];const dpr=Math.min(quality==='high'?2:1,window.devicePixelRatio||1);
   const width=Math.max(1,Math.min(3840,Math.round(rect.width*dpr))),height=Math.max(1,Math.min(2160,Math.round(rect.height*dpr)));
   if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height}
   gl.viewport(0,0,width,height);gl.clearColor(.016,.035,.069,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.useProgram(program);gl.bindVertexArray(vao);
   const radians=Math.PI/180,aspect=width/height;
   gl.uniform2f(uniform('angles'),orbit*radians,pitch*radians);gl.uniform1f(uniform('scale'),.84/(comparisonRadius||radius)*zoom/100*Math.min(1,aspect));gl.uniform1f(uniform('aspect'),aspect);gl.uniform1f(uniform('dpr'),dpr);
   gl.uniform1i(uniform('stellar'),stellar?1:0);gl.uniform1i(uniform('detailReady'),ready===3&&quality==='high'?1:0);for(const [i,name] of ['albedoMap','normalMap','roughMap'].entries()){gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,textures[i]);gl.uniform1i(uniform(name),i)}
   for(const [i,[name,mode]] of [['mesh',gl.TRIANGLES],['lines',gl.LINES],['points',gl.POINTS]].entries()){const a=geometry[name];if(!a.length)continue;gl.bindBuffer(gl.ARRAY_BUFFER,gpu[name]);for(const [attr,size,offset] of [['position',3,0],['tint',3,12],['pointSize',1,24]])gl.vertexAttribPointer(gl.getAttribLocation(program,attr),size,gl.FLOAT,false,28,offset);gl.uniform1i(uniform('mode'),i);gl.drawArrays(mode,0,a.length/7)}
   canvas.dataset.renderProfile=quality;canvas.dataset.textureMaps=String(ready);
 }
 return {setScene(packet,atlas){geometry=sceneGeometry(packet,atlas);stellar=packet.presentation_profile==='stellar'||['stellar','inverse-stellar','inverse-planet'].includes(packet.domain);radius=1;for(const [key,arr] of Object.entries(geometry)){gl.bindBuffer(gl.ARRAY_BUFFER,gpu[key]);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(arr),gl.STATIC_DRAW);for(let i=0;i<arr.length;i+=7)radius=Math.max(radius,Math.hypot(arr[i],arr[i+1],arr[i+2]))}return {triangles:geometry.mesh.length/21,segments:geometry.lines.length/14,points:geometry.points.length/7}},getRadius(){return radius},setComparisonRadius(r){comparisonRadius=Number.isFinite(r)&&r>0?r:null},setQuality(q){quality=q==='balanced'?'balanced':'high';draw(...last)},draw};
}
