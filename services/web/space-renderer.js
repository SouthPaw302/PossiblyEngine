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
   const length=Math.hypot(...n)||1,lit=.42+.58*Math.abs((n[0]*.36+n[1]*-.45+n[2]*.817)/length);
   for(const x of [a,b,c])add(mesh,x,shade(x).map(y=>y*lit));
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
const vertex='#version 300 es\nprecision highp float;\nin vec3 position;in vec3 tint;in float pointSize;uniform vec2 angles;uniform float scale;uniform float aspect;uniform float dpr;out vec3 vColor;void main(){float ca=cos(angles.x),sa=sin(angles.x),cp=cos(angles.y),sp=sin(angles.y);float x=position.x*ca-position.y*sa;float y=position.x*sa+position.y*ca;float z=position.z;gl_Position=vec4(x*scale/aspect,(z*cp-y*sp)*scale,(y*cp+z*sp)*scale*.25,1.);gl_PointSize=pointSize*dpr;vColor=tint;}';
const fragment='#version 300 es\nprecision highp float;\nin vec3 vColor;uniform bool dots;out vec4 pixel;void main(){if(dots){float r=length(gl_PointCoord-.5)*2.;if(r>1.)discard;float core=1.-smoothstep(.25,1.,r);pixel=vec4(vColor*(.55+.45*core),1.);}else pixel=vec4(vColor,1.);}';
export function createRenderer(canvas){
 const gl=canvas.getContext('webgl2',{antialias:true,alpha:false,preserveDrawingBuffer:true});
 if(!gl)throw Error('WebGL 2 unavailable. Use the Godot viewer or a WebGL-enabled browser.');
 const compile=(type,source)=>{const shader=gl.createShader(type);gl.shaderSource(shader,source);gl.compileShader(shader);if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));return shader};
 const program=gl.createProgram();gl.attachShader(program,compile(gl.VERTEX_SHADER,vertex));gl.attachShader(program,compile(gl.FRAGMENT_SHADER,fragment));gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 const buffer=gl.createBuffer(),vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buffer);
 for(const [name,size,offset] of [['position',3,0],['tint',3,12],['pointSize',1,24]]){const loc=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,size,gl.FLOAT,false,28,offset)}
 const uniform=n=>gl.getUniformLocation(program,n);let geometry={mesh:[],lines:[],points:[]};
 function draw(orbit=42,pitch=34,zoom=100){
   const rect=canvas.getBoundingClientRect();if(!rect.width||!rect.height)return;
   const dpr=Math.min(2,window.devicePixelRatio||1);
   const width=Math.max(1,Math.min(3840,Math.round(rect.width*dpr))),height=Math.max(1,Math.min(2160,Math.round(rect.height*dpr)));
   if(canvas.width!==width||canvas.height!==height){canvas.width=width;canvas.height=height}
   gl.viewport(0,0,width,height);gl.clearColor(.016,.035,.069,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.useProgram(program);gl.bindVertexArray(vao);
   const radians=Math.PI/180,aspect=width/height;let radius=1;
   for(const arr of Object.values(geometry))for(let i=0;i<arr.length;i+=7)radius=Math.max(radius,Math.hypot(arr[i],arr[i+1],arr[i+2]));
   gl.uniform2f(uniform('angles'),orbit*radians,pitch*radians);gl.uniform1f(uniform('scale'),.84/radius*zoom/100*Math.min(1,aspect));gl.uniform1f(uniform('aspect'),aspect);gl.uniform1f(uniform('dpr'),dpr);
   for(const [name,mode] of [['mesh',gl.TRIANGLES],['lines',gl.LINES],['points',gl.POINTS]]){const a=geometry[name];if(!a.length)continue;gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(a),gl.DYNAMIC_DRAW);gl.uniform1i(uniform('dots'),name==='points'?1:0);gl.drawArrays(mode,0,a.length/7)}
 }
 return {setScene(packet,atlas){geometry=sceneGeometry(packet,atlas);return {triangles:geometry.mesh.length/21,segments:geometry.lines.length/14,points:geometry.points.length/7}},draw};
}
