// Packed glTF files carry their own gradient strips. Keep UVs and layers independent
// of the procedural lighting used by the older compressed scenes.
async function embeddedPaint(ab,colors){
 const dv=new DataView(ab);
 if(dv.getUint32(0,true)!==0x46546c67||dv.getUint32(8,true)!==ab.byteLength)throw Error('GLB');
 const n=dv.getUint32(12,true),doc=JSON.parse(new TextDecoder().decode(new Uint8Array(ab,20,n)));
 if(!doc.images?.length)return null;
 const atlas=document.createElement('canvas');
 atlas.width=256;atlas.height=doc.images.length*4;
 const ctx=atlas.getContext('2d',{willReadFrequently:!!colors});
 for(const [i,image] of doc.images.entries()){
  const part=doc.bufferViews[image.bufferView],start=28+n+(part.byteOffset||0);
  const data=new Uint8Array(ab,start,part.byteLength);
  const bitmap=await createImageBitmap(new Blob([data],{type:image.mimeType}));
  ctx.drawImage(bitmap,0,i*4,256,4);bitmap.close();
  if(!colors||/metal|chrome/i.test(image.name))continue;
  const hex=colors[/second|edge/.test(image.name)?1:0]||colors[0];
  const rgb=[1,3,5].map(k=>parseInt(hex.slice(k,k+2),16));
  const pixels=ctx.getImageData(0,4*i,256,4),p=pixels.data;
  const peak=Math.max(1,...rgb);
  for(let j=0;j<p.length;j+=4){
   const shade=Math.max(p[j],p[j+1],p[j+2])/255;
   const glint=Math.min(p[j],p[j+1],p[j+2])/255;
   for(let k=0;k<3;k++)p[j+k]=rgb[k]*shade+glint*(peak-rgb[k])
  }
  ctx.putImageData(pixels,0,i*4)
 }
 return atlas
}
;function wishViewer(canvas,base64String,opts={}){
 const cv=canvas,deg=Math.PI/180,clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
 const phi=(opts.azimuth??31.7)*deg,theta=(opts.elevation??34.3)*deg;
 let yaw=phi,pitch=theta,zfactor=1,dark=!!opts.dark,dead=false,raf=0,observer=null;
 const pointers=new Map(),controller=new AbortController();
 const listen=(node,name,func,options={})=>node.addEventListener(name,func,{...options,signal:controller.signal});
 const original=[cv.style.cursor,cv.style.touchAction,cv.style.userSelect,cv.getAttribute('tabindex'),cv.getAttribute('aria-label')];
 let typed=base64String instanceof ArrayBuffer?new Uint8Array(base64String):base64String instanceof Uint8Array?base64String:Uint8Array.fromBase64?Uint8Array.fromBase64(base64String):Uint8Array.from(atob(base64String),ch=>ch.charCodeAt(0));
 let scene=readGLB(typed.byteOffset||typed.byteLength!==typed.buffer.byteLength?typed.slice().buffer:typed.buffer);
 typed=base64String=null;
 const g=cv.getContext('webgl',{antialias:true,alpha:true,depth:true,stencil:false,premultipliedAlpha:true,preserveDrawingBuffer:true,powerPreference:'low-power'});
 if(!g||g.isContextLost())throw Error('WebGL unavailable');
 const weak=g.getExtension('WEBGL_debug_renderer_info');
 const soft=!!weak&&/swiftshader|llvmpipe|software/i.test(g.getParameter(weak.UNMASKED_RENDERER_WEBGL));
function basis(y,p){
 const c=Math.cos(y),s=Math.sin(y),u=Math.cos(p),v=Math.sin(p);
 return [c,-s*v,s*u,0,u,v,-s,-c*v,c*u];
}
// Read the single-file glTF scene, flatten its hierarchy and bake material factors.
function readGLB(ab){
 const dv=new DataView(ab);
 if(dv.getUint32(0,true)!==0x46546c67||dv.getUint32(4,true)!==2)throw Error('GLB');
 let doc,base;
 for(let a=12;a+8<=ab.byteLength;){
  const n=dv.getUint32(a,true),kind=dv.getUint32(a+4,true);a+=8;
  if(kind===0x4e4f534a)doc=JSON.parse(new TextDecoder().decode(new Uint8Array(ab,a,n)).replace(/\0+$/,''));
  else if(kind===0x004e4942)base=a;
  a+=n;
 }
 if(!doc||!base)throw Error('No binary scene');
 const arrays=new Map();
 function access(n){
  if(arrays.has(n))return arrays.get(n);
  const o=doc.accessors[n],v=doc.bufferViews[o.bufferView],type={5120:Int8Array,5121:Uint8Array,5122:Int16Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array}[o.componentType];
  const offset=base+(o.byteOffset||0)+(v.byteOffset||0),elements={VEC2:2,VEC3:3,VEC4:4,SCALAR:1}[o.type],stride=v.byteStride? v.byteStride/type.BYTES_PER_ELEMENT:elements;
  const raw=new type(ab,offset,(o.count-1)*stride+elements);
  let arr=raw;
  if(stride!==elements||o.normalized){
   arr=new Float32Array(o.count*elements);const div=o.normalized?({5120:127,5121:255,5122:32767,5123:65535}[o.componentType]||1):1;
   for(let j=0;j<o.count;j++)for(let k=0;k<elements;k++)arr[j*elements+k]=raw[j*stride+k]/div
  }
  arrays.set(n,arr);return arr;
 }
 function matrix(node){
  if(node.matrix)return node.matrix;
  const [x,y,z,w]=node.rotation||[0,0,0,1],[a,b,c]=node.scale||[1,1,1];
  return [(1-2*(y*y+z*z))*a,2*(x*y+z*w)*a,2*(x*z-y*w)*a,0,
   2*(x*y-z*w)*b,(1-2*(x*x+z*z))*b,2*(y*z+x*w)*b,0,
   2*(x*z+y*w)*c,2*(y*z-x*w)*c,(1-2*(x*x+y*y))*c,0,...(node.translation||[0,0,0]),1]
 }
 function compose(a,b){
  const m=[];
  for(let k=0;k<16;k++){let r=k%4,c=k-r;m[k]=a[r]*b[c]+a[r+4]*b[c+1]+a[r+8]*b[c+2]+a[r+12]*b[c+3]}
  return m
 }
 const primitives=[];let nv=0,ni=0;
 function visit(index,par){
  const node=doc.nodes[index],m=compose(par,matrix(node));
  if(node.mesh!=null)for(const p of doc.meshes[node.mesh].primitives){
   if(p.mode!=null&&p.mode!==4)continue;
   const vert=access(p.attributes.POSITION),norm=p.attributes.NORMAL==null?null:access(p.attributes.NORMAL),indices=p.indices==null?null:access(p.indices);
   const mat=(doc.materials||[])[p.material]||{},pbr=mat.pbrMetallicRoughness||{};
   const tex=opts.atlas&&pbr.baseColorTexture;
   const uv=tex&&access(p.attributes.TEXCOORD_0);
   const layer=tex?doc.textures[tex.index].source:-1;
   primitives.push({uv,layer,lid:(node.name||'').startsWith('Lid.'),m,vert,norm,indices,mat,pbr,bounds:doc.accessors[p.attributes.POSITION]});nv+=vert.length/3;ni+=indices?indices.length:vert.length/3
  }
  for(const ch of node.children||[])visit(ch,m)
 }
 const root=doc.scenes[doc.scene||0];for(const idx of root.nodes||[])visit(idx,matrix({}));
 if(!nv||!ni)throw Error('No triangles');
 const frame=primitives.find(q=>q.mat.name==='Bezel')?.m||matrix({});
 const [ox,oy,oz]=frame.slice(12,15);
 const terminal=primitives.some(p=>p.mat.name==='Bezel');
 const keyMaterial=primitives.find(p=>/^base(\.|$)/.test(p.mat.name))?.pbr?.baseColorFactor;
 let family=keyMaterial&&keyMaterial[0]<keyMaterial[1]?(keyMaterial[2]>keyMaterial[1]*1.25?2:1):0;
 const coords=new Float32Array(nv*2);coords.fill(-1);
 const data=new Float32Array(nv*12),indices=nv>65535?new Uint32Array(ni):new Uint16Array(ni);
 let lidStart=-1,count=0,idx=0,x0=Infinity,y0=Infinity,z0=Infinity,x1=-Infinity,y1=-Infinity,z1=-Infinity;
 for(const part of primitives){
  const {m,vert,norm,indices:ind,mat,pbr}=part;
  if(part.lid&&lidStart<0)lidStart=count*12;const label=mat.name||'';
  const glass=/^(Bezel|Display edge|LCD|Sensor)/.test(label);
  const paper=/^(Paper|Ink|Mark)/.test(label);
  const cap=label==='Cap';
  const dark=label==='Paper back';
  // Procedural lacquer does not carry the Blender node graph into glTF.
  // Use the exported PBR paint and evaluate the diagonal softbox in panel-local X/Y.
  const lacquer=label.match(/^glazed_([A-Za-z]+)_([012])/);const paint=label.startsWith('finish_')&&pbr.baseColorTexture;const special=/^finish_(chrome|metal)/.test(label);
  if(lacquer)family=+lacquer[2];
  const color=mat.extras?.base||pbr.baseColorFactor||[.7,.7,.7,1],em=mat.emissiveFactor||[0,0,0],rough=pbr.roughnessFactor??.58;
  const {min:lo=[-1,-1],max:hi=[1,1]}=part.bounds;
  const dz=(hi[2]-lo[2])||1;const dx=(hi[0]-lo[0])||1,dy=(hi[1]-lo[1])||1;
  const [a,b,c,,d,e,f,,g,h,i]=m;
  const N=[e*i-f*h,f*g-d*i,d*h-e*g,h*c-i*b,i*a-g*c,g*b-h*a,b*f-c*e,c*d-a*f,a*e-b*d];
  const sign=a*N[0]+b*N[1]+c*N[2]<0?-1:1;
  for(let k=0,j=count*12;k<vert.length;k+=3,j+=12){
   const x=vert[k],y=vert[k+1],z=vert[k+2],X=a*x+d*y+g*z+m[12],Y=b*x+e*y+h*z+m[13],Z=c*x+f*y+i*z+m[14];
   data[j]=X;data[j+1]=Y;data[j+2]=Z;
   x0=Math.min(x0,X);y0=Math.min(y0,Y);z0=Math.min(z0,Z);x1=Math.max(x1,X);y1=Math.max(y1,Y);z1=Math.max(z1,Z);
   if(norm){
    const u=norm[k],v=norm[k+1],w=norm[k+2],A=N[0]*u+N[3]*v+N[6]*w,B=N[1]*u+N[4]*v+N[7]*w,C=N[2]*u+N[5]*v+N[8]*w,s=sign/(Math.hypot(A,B,C)||1);
    data[j+3]=A*s;data[j+4]=B*s;data[j+5]=C*s;
   }
   if(part.uv){
    coords[j/6]=(clamp(part.uv[k/3*2],0,1)*255+.5)/256;
    coords[j/6+1]=(part.layer*4+.5+3*clamp(part.uv[k/3*2+1],0,1))/opts.atlas.height
   }
   data[j+6]=color[0]+em[0];data[j+7]=color[1]+em[1];data[j+8]=color[2]+em[2];
   data[j+9]=rough;data[j+10]=terminal?(glass?1:dark?4:paper?2:cap?3:0):lacquer?6+family:special?10:paint?9:5;
   data[j+11]=lacquer ? .38+.56*(x-lo[0])/dx+.06*(1-(z-lo[2])/dz)-.38*(y-lo[1])/dy:paint?.76+.24*(x-lo[0])/dx-.26*(1-(z-lo[2])/dz)-.50*(y-lo[1])/dy:(X-ox)-.46*((Y-oy)*.196-(Z-oz)*.981)+.2273;
  }
  const len=ind?ind.length:vert.length/3;
  for(let k=0;k<len;k++)indices[idx++]=count+(ind?ind[k]:k);
  if(!norm)for(let k=idx-len;k<idx;k+=3){
   const u=indices[k]*12,v=indices[k+1]*12,w=indices[k+2]*12;
   const X=data[v]-data[u],Y=data[v+1]-data[u+1],Z=data[v+2]-data[u+2],A=data[w]-data[u],B=data[w+1]-data[u+1],C=data[w+2]-data[u+2];
   for(const l of [u,v,w]){data[l+3]+=Y*C-Z*B;data[l+4]+=Z*A-X*C;data[l+5]+=X*B-Y*A}
  }
  count+=vert.length/3;
 }
 const cx=(x0+x1)/2,cy=(y0+y1)/2,cz=(z0+z1)/2;
 const R=basis(phi,theta);let radius=0,minU=Infinity,minV=Infinity,maxU=-Infinity,maxV=-Infinity;
 for(let j=0;j<data.length;j+=12){
  const x=data[j]-cx,y=data[j+1]-cy,z=data[j+2]-cz;
  data[j]=x;data[j+1]=y;data[j+2]=z;
  radius=Math.max(radius,Math.hypot(x,y,z));
  const u=R[0]*x+R[3]*y+R[6]*z,v=R[1]*x+R[4]*y+R[7]*z;
  minU=Math.min(minU,u);maxU=Math.max(maxU,u);minV=Math.min(minV,v);maxV=Math.max(maxV,v)
 }
 if(!radius)throw Error('Empty geometry');
 const midU=(maxU+minU)/2,midV=(maxV+minV)/2;
 const center=[R[0]*midU+R[1]*midV,R[3]*midU+R[4]*midV,R[6]*midU+R[7]*midV];
 const floorY=(y0-cy-center[1])/radius;
 let minX=Infinity,minZ=Infinity,maxX=-Infinity,maxZ=-Infinity;
 for(let j=0;j<data.length;j+=12){
  const x=data[j]=(data[j]-center[0])/radius,y=data[j+1]=(data[j+1]-center[1])/radius,z=data[j+2]=(data[j+2]-center[2])/radius;
  if(y<floorY+.19){minX=Math.min(minX,x);maxX=Math.max(maxX,x);minZ=Math.min(minZ,z);maxZ=Math.max(maxZ,z)}
 }
 // Place contact shadows beneath separate support meshes, not their bounding rectangle.
 const patches=[];
 let first=0;
 if(!terminal)for(const part of primitives){
  const end=first+part.vert.length*4;let a=Infinity,b=Infinity,c=-Infinity,d=-Infinity;
  for(let i=first;i<end;i+=12){
   if(data[i+1]>floorY+.19)continue;
   a=Math.min(a,data[i]);b=Math.min(b,data[i+2]);c=Math.max(c,data[i]);d=Math.max(d,data[i+2])
  }
  first=end;
  if(a<=c)patches.push([(a+c-minX-maxX)*.5,(b+d-minZ-maxZ)*.5,(c-a)*.47+.056,(d-b)*.47+.056])
 }
 patches.sort((a,b)=>b[2]*b[3]-a[2]*a[3]);
 const pads=new Float32Array(32);
 for(let i=0;i<Math.min(patches.length,8);i++)pads.set(patches[i],4*i);
 const tint=terminal?[.42,.15,.063]:[[.38,.13,.04],[.014,.21,.15],[.014,.125,.25]][family];
 return {coords,pivot:[(1.47-cx-center[0])/radius,(1.577-cy-center[1])/radius],lidStart,original:lidStart>=0?data.slice():null,data,indices,tint,terminal,pads,floor:[(minX+maxX)/2,floorY,(minZ+maxZ)/2],extent:[Math.max(.1,(maxX-minX)/2),Math.max(.1,(maxZ-minZ)/2)],rx:(maxU-minU)/2/radius,ry:(maxV-minV)/2/radius}
}

 const vertex=`
attribute vec3 pos, norm, color, material;
attribute vec2 texCoord;
uniform mat3 view;
uniform vec2 scale;
varying vec3 vN, vC, vM;
varying vec2 vUV;
void main(){
  vec3 q=view*pos;
  gl_Position=vec4(q.xy*scale,-.76*q.z,1.);
  vN=view*norm;
  vC=color;vUV=texCoord;
  vM=material;
}`;
 const depth=`
precision highp float;
void main(){
 float z=gl_FragCoord.z*255.;
 gl_FragColor=vec4(floor(z)/255.,fract(z),0.,1.);
}`;
 const surface=`
precision highp float;
uniform sampler2D field, atlas;
uniform vec2 viewport,scale;
uniform bool contact;
uniform float lean;
varying vec3 vN, vC, vM;
varying vec2 vUV;
float occ(vec3 normal) {
 vec2 uv=gl_FragCoord.xy/viewport;
 vec2 dir=vec2(.842,.539);
 float count=0.;
 for(int j=0;j<20;j++){
  float t=(float(j)+.5)/20.;
  vec2 dxy=dir*(.006+.17*t*t);
  vec2 value=texture2D(field,uv+dxy*scale*.5).rg;
  float z=(gl_FragCoord.z-value.r-value.g/255.)*(2./.76);
  vec3 rel=vec3(dxy,z);
  float d=length(rel);
  count+=max(0.,dot(rel,normal)/d-.145)*(1.-smoothstep(.028,.218,d));
  dir=mat2(-.737369,.67549,-.67549,-.737369)*dir;
 }
 return min(.48,count*.096);
}
void main(){
 vec3 N=normalize(vN);

 vec3 V=vec3(0.,0.,1.);
 vec3 L=normalize(vec3(-.65,1.,.58));
 vec3 F=normalize(vec3(1.,.21,.45));
 vec3 B=normalize(vec3(.35,.74,-.5));
 float rough=clamp(vM.x,.16,.97);
 float k=clamp(dot(N,L)*.74+.26,0.,1.);
 float f=max(0.,dot(N,F));
 float b=max(0.,dot(N,B));
 float fres=pow(max(0.,1.-N.z),3.5);
 float shade=contact?occ(N):0.;
 vec3 albedo=clamp(vC,vec3(.001),vec3(1.));
 if(vUV.x>=0.)albedo=pow(texture2D(atlas,vUV).rgb,vec3(2.2));
 vec3 light=vec3(.51,.438,.395)+N.y*.11+vec3(1.,.985,.94)*k*.661+vec3(.242,.222,.18)*f;
 float power=mix(121.,11.,rough);
 float specK=pow(max(0.,dot(N,normalize(L+V))),power);
 float specF=pow(max(0.,dot(N,normalize(F+V))),power*1.3);
 vec3 coat=vec3(.043,.04,.034)*(specK*(2.75-rough*2.1)+specF*(1.22-rough));
 vec3 edge=vec3(.129,.107,.077)*fres+vec3(.226,.177,.10)*b*b;
 if(vM.y>4.5){
  light=vec3(.52,.455,.40)+N.y*.129+vec3(1.,.97,.92)*k*.75+vec3(.133,.147,.163)*f;
  vec3 neutral=vec3(.90,.94,1.);
  if(vUV.x>=0.){coat*=vM.x<.25?1.21:.92;}else if(vM.y>9.5){light*=.82;coat*=2.75;}else if(vM.y>8.5){albedo=albedo*(1.09-.24*smoothstep(.30,1.,vM.z))+.012*(1.-smoothstep(.05,.60,vM.z));coat*=.92;}else if(vM.y>5.5){
   vec3 highlight=vM.y<6.5?vec3(1.,.65,.39):vM.y<7.5?vec3(.42,1.,.88):vec3(.49,.9,1.);
   float d=vM.z-.33-lean*.11;
   float mask=1.-smoothstep(.157,.175,d);
   float softbox=mix(.012,.020,smoothstep(.17,.92,d))+mask*(.093+.065*(1.-smoothstep(-.12,.161,d)));
   albedo=mix(albedo,highlight,softbox);
   coat*=1.21;
  }else coat*=1.10;
  edge=neutral*(.050*fres+.185*b*b);
 }
 vec3 tint=vM.y>4.5?vec3(1.,.98,.95):vec3(.82,1.,1.);
 vec3 rgb=(albedo*light+coat+edge)*(vec3(1.)-tint*shade);
 rgb=min(rgb,vec3(.883))+vec3(.117)*(1.-exp(-max(rgb-.883,vec3(0.))/.147));
 rgb=clamp(1.055*pow(rgb,vec3(1./2.4))-.055,0.,1.);
 if(vM.y>.5&&vM.y<1.5){
    float beam=exp(-2.35*abs(vM.z-lean+.19));
    float shine=.026+.059*beam+.036*exp(-17.*abs(vM.z-lean+.15));
    rgb=mix(rgb,vec3(1.,.847,.784),shine);
 }else if(vM.y>1.5&&vM.y<2.5){
   rgb=mix(rgb,vec3(1.,.873,.826),.15);
 }else if(vM.y>2.5&&vM.y<3.5){
   rgb=mix(rgb,vec3(1.,.687,.564),.24);
 }else if(vM.y>3.5&&vM.y<4.5){
   rgb=mix(rgb,vec3(1.,.717,.607),.60);
 }
 gl_FragColor=vec4(rgb,1.);
}`;
 const floorVert=`
attribute vec3 pos;
uniform mat3 view;
uniform vec2 scale,extent;
uniform vec3 foot;
varying vec2 uv;
void main(){
 uv=pos.xy*(extent+.34);
 vec3 p=(view*(foot+vec3(uv.x,0.,uv.y)));
 gl_Position=vec4(p.xy*scale,.99,1.);
}`;
 const floorFrag=`
precision highp float;
uniform vec2 extent;
uniform float strength;
uniform vec3 tint;
uniform vec4 pads[8];
varying vec2 uv;
void main(){
 vec2 q=abs(uv-vec2(.021,-.009))-extent*.91+.13;
 float d=max(0.,length(max(q,0.))-.13);
 float alpha=strength*(.20*exp(-280.*d*d)+.104*exp(-37.*d*d));
 if(pads[0].z>0.){
  float part=0.;
  for(int i=0;i<8;i++){
   if(pads[i].z>0.){
    vec2 delta=abs(uv-pads[i].xy-vec2(.012,-.008)),r=pads[i].zw;
    float radius=min(r.x,r.y);
    float gap=length(max(delta-r+radius,0.));
    float contact=1.-smoothstep(.31*radius,radius+.126,gap);
    float softness=1.-smoothstep(.20*radius,radius+.228,gap);
    part=max(part,.204*contact+.101*softness);
   }
  }
  alpha=strength*part;
 }
 gl_FragColor=vec4(tint*alpha,alpha);
}`;
 function program(vs,fs){
  const shader=(type,src)=>{
   const q=g.createShader(type);g.shaderSource(q,src);g.compileShader(q);
   if(!g.getShaderParameter(q,g.COMPILE_STATUS)){
    const info=g.getShaderInfoLog(q);g.deleteShader(q);throw Error(info)
   }
   return q;
  };
  const p=g.createProgram(),a=shader(g.VERTEX_SHADER,vs),b=shader(g.FRAGMENT_SHADER,fs);
  g.attachShader(p,a);g.attachShader(p,b);
  ['pos','norm','color','material','texCoord'].forEach((s,i)=>g.bindAttribLocation(p,i,s));
  g.linkProgram(p);g.deleteShader(a);g.deleteShader(b);
  if(!g.getProgramParameter(p,g.LINK_STATUS)){const info=g.getProgramInfoLog(p);g.deleteProgram(p);throw Error(info)}
  const prog={p};
  for(const name of ['view','scale','extent','foot','strength','tint','contact','field','atlas','viewport','lean'])prog[name]=g.getUniformLocation(p,name);
  prog.pads=g.getUniformLocation(p,"pads[0]");
  return prog;
 }
 const s={w:0,h:0};
 function init(){
  s.color=program(vertex,surface);s.depth=program(vertex,depth);s.floor=program(floorVert,floorFrag);
  s.vb=g.createBuffer();s.ib=g.createBuffer();s.quad=g.createBuffer();
  s.z=g.createRenderbuffer();s.target=g.createFramebuffer();s.tex=g.createTexture();
  const wide=scene.indices.BYTES_PER_ELEMENT===4;
  s.flat=wide&&!g.getExtension('OES_element_index_uint');
  s.count=scene.indices.length;s.type=wide?g.UNSIGNED_INT:g.UNSIGNED_SHORT;
  g.bindBuffer(g.ARRAY_BUFFER,s.quad);
  g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),g.STATIC_DRAW);
  g.bindBuffer(g.ARRAY_BUFFER,s.vb);g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,s.ib);
  if(s.flat){
   const data=new Float32Array(s.count*12);
   for(let i=0;i<s.count;i++)data.set(scene.data.subarray(scene.indices[i]*12,scene.indices[i]*12+12),i*12);
   g.bufferData(g.ARRAY_BUFFER,data,g.STATIC_DRAW)
  }else{
   g.bufferData(g.ARRAY_BUFFER,scene.data,g.STATIC_DRAW);g.bufferData(g.ELEMENT_ARRAY_BUFFER,scene.indices,g.STATIC_DRAW)
  }
  s.uv=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,s.uv);
  let coords=scene.coords;
  if(s.flat){
   coords=new Float32Array(s.count*2);
   for(let i=0;i<s.count;i++)coords.set(scene.coords.subarray(scene.indices[i]*2,scene.indices[i]*2+2),i*2)
  }
  g.bufferData(g.ARRAY_BUFFER,coords,g.STATIC_DRAW);
  s.atlas=g.createTexture();g.activeTexture(g.TEXTURE1);g.bindTexture(g.TEXTURE_2D,s.atlas);
  for(const wrap of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,wrap,g.CLAMP_TO_EDGE);
  g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR);
  if(opts.atlas)g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,opts.atlas);
  else g.texImage2D(g.TEXTURE_2D,0,g.RGBA,1,1,0,g.RGBA,g.UNSIGNED_BYTE,new Uint8Array(4));
  g.enable(g.DEPTH_TEST);g.depthFunc(g.LEQUAL);g.disable(g.CULL_FACE);g.disable(g.BLEND);g.disable(g.DITHER);
  g.enableVertexAttribArray(0);
  g.blendFunc(g.ONE,g.ONE_MINUS_SRC_ALPHA);
  g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,s.tex);
  for(const k of [g.TEXTURE_MIN_FILTER,g.TEXTURE_MAG_FILTER])g.texParameteri(g.TEXTURE_2D,k,g.NEAREST);
  for(const k of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,k,g.CLAMP_TO_EDGE);
 }
 function dimensions(w,h){
  if(w===s.w&&h===s.h)return;
  cv.width=s.w=w;cv.height=s.h=h;
  g.viewport(0,0,w,h);
  g.texImage2D(g.TEXTURE_2D,0,g.RGBA,w,h,0,g.RGBA,g.UNSIGNED_BYTE,null);
  g.bindRenderbuffer(g.RENDERBUFFER,s.z);
  g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT16,w,h);
  g.bindFramebuffer(g.FRAMEBUFFER,s.target);
  g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,s.tex,0);
  g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,s.z);
  s.ok=g.checkFramebufferStatus(g.FRAMEBUFFER)===g.FRAMEBUFFER_COMPLETE;
  g.bindFramebuffer(g.FRAMEBUFFER,null)
 }
 function draw(){
  raf=0;if(dead||g.isContextLost())return;
  const ratio=soft?1.38:Math.min(2.5,Math.max(1.6,devicePixelRatio||1));
  const w=Math.min(2200,Math.round(cv.clientWidth*ratio)),h=Math.min(2200,Math.round(cv.clientHeight*ratio));
  if(!w||!h)return;
  dimensions(w,h);
  const view=basis(yaw,pitch),fit=Math.min(w*.83/scene.rx,h*.82/scene.ry);
  // Preserve the default scale, gently backing off only if a corner would leave the stage.
  let span=fit;
  if(true){
   let rx=0,ry=0;const vertices=scene.data;
   for(let j=0;j<vertices.length;j+=12){
    const x=vertices[j],y=vertices[j+1],z=vertices[j+2];
    rx=Math.max(rx,Math.abs(view[0]*x+view[3]*y+view[6]*z));
    ry=Math.max(ry,Math.abs(view[1]*x+view[4]*y+view[7]*z))
   }
   span=Math.min(span,w*.91/rx,h*.91/ry)
  }
  const scale=[span*zfactor/w,span*zfactor/h];
  const shadows=s.ok&&(!soft||!pointers.size);
  function pass(prog){
   const pre=prog===s.depth;
   g.bindFramebuffer(g.FRAMEBUFFER,pre?s.target:null);
   g.useProgram(prog.p);
   g.uniformMatrix3fv(prog.view,false,view);g.uniform2fv(prog.scale,scale);
   if(prog===s.floor){
    g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
    if(pitch<=0)return;
    g.disable(g.DEPTH_TEST);g.enable(g.BLEND);
    g.bindBuffer(g.ARRAY_BUFFER,s.quad);
    for(let i=1;i<5;i++)g.disableVertexAttribArray(i);
    g.vertexAttribPointer(0,2,g.FLOAT,false,8,0);
    g.uniform4fv(prog.pads,scene.pads);g.uniform3fv(prog.tint,scene.tint);g.uniform3fv(prog.foot,scene.floor);g.uniform2fv(prog.extent,scene.extent);
    g.uniform1f(prog.strength,clamp(pitch*4,0,1)*(dark?1.65:scene.terminal?1:.80));
    g.drawArrays(g.TRIANGLE_STRIP,0,4);
    g.disable(g.BLEND);g.enable(g.DEPTH_TEST);return;
   }
   g.bindBuffer(g.ARRAY_BUFFER,s.vb);
   for(let i=0;i<4;i++){g.enableVertexAttribArray(i);g.vertexAttribPointer(i,3,g.FLOAT,false,48,12*i)}
   g.bindBuffer(g.ARRAY_BUFFER,s.uv);g.enableVertexAttribArray(4);
   g.vertexAttribPointer(4,2,g.FLOAT,false,8,0);
   if(pre){g.clearColor(1,0,0,1);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT)}
   else{g.uniform1f(prog.lean,.34*Math.sin(yaw-phi)+.14*Math.sin(pitch-theta));g.uniform1i(prog.contact,Number(shadows));g.uniform1i(prog.field,0);g.uniform1i(prog.atlas,1);g.uniform2f(prog.viewport,w,h)}
   if(s.flat)g.drawArrays(g.TRIANGLES,0,s.count);
   else g.drawElements(g.TRIANGLES,s.count,s.type,0);
  }
  if(shadows)pass(s.depth);
  pass(s.floor);pass(s.color);
 }


 function angle(degrees){
  if(!scene||scene.lidStart<0)return;
  const t=(18-degrees)*deg,c=Math.cos(t),m=Math.sin(t);
  const [px,py]=scene.pivot,d=scene.data,o=scene.original;
  for(let i=scene.lidStart;i<d.length;i+=12){
    const x=o[i]-px,y=o[i+1]-py;
    d[i]=px+c*x-m*y;d[i+1]=py+m*x+c*y;
    d[i+3]=c*o[i+3]-m*o[i+4];d[i+4]=m*o[i+3]+c*o[i+4]
  }
  g.bindBuffer(g.ARRAY_BUFFER,s.vb);
  g.bufferSubData(g.ARRAY_BUFFER,0,d);
  schedule()
 }
 function schedule(){if(!dead&&!raf)raf=requestAnimationFrame(draw)}
 let endTimer;
 function getViewState(){return Naht.view(yaw/deg%360,pitch/deg,zfactor)}
 function setViewState(v){
  const t=Naht.view(v.azimuthDeg,v.elevationDeg,v.zoom);
  yaw=t.azimuthDeg*deg;pitch=t.elevationDeg*deg;zfactor=t.zoom;motion()
 }
 function motion(){
  schedule();opts.onViewChange?.(getViewState());
  clearTimeout(endTimer);endTimer=setTimeout(()=>{if(!pointers.size)opts.onViewEnd?.(getViewState())},160)
 }
 function zoom(factor=1){if(Number.isFinite(factor)&&factor>0)zfactor=clamp(zfactor*factor,.48,2.7);motion();return zfactor}
 function rotate(dx=0,dy=0){if(!Number.isFinite(dx)||!Number.isFinite(dy))return;yaw=(yaw+dx*deg)%(Math.PI*2);pitch=clamp(pitch+dy*deg,-1.56,1.56);motion()}
 function reset(){yaw=phi;pitch=theta;zfactor=1;motion()}
 function destroy(){
  if(dead)return;dead=true;
  clearTimeout(endTimer);if(raf)cancelAnimationFrame(raf);observer?.disconnect();controller.abort();
  for(const id of pointers.keys())if(cv.hasPointerCapture(id))cv.releasePointerCapture(id);
  pointers.clear();
  [cv.style.cursor,cv.style.touchAction,cv.style.userSelect]=original;
  ['tabindex','aria-label'].forEach((k,i)=>original[i+3]===null?cv.removeAttribute(k):cv.setAttribute(k,original[i+3]));
  if(!g.isContextLost()){
   g.bindFramebuffer(g.FRAMEBUFFER,null);g.bindRenderbuffer(g.RENDERBUFFER,null);g.bindTexture(g.TEXTURE_2D,null);
   g.bindBuffer(g.ARRAY_BUFFER,null);g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,null);
   for(let i=0;i<5;i++)g.disableVertexAttribArray(i);
   for(const t of [s.vb,s.ib,s.quad,s.uv])if(t)g.deleteBuffer(t);
   for(const t of [s.depth,s.color,s.floor])if(t)g.deleteProgram(t.p);
   if(s.atlas)g.deleteTexture(s.atlas);
   if(s.tex)g.deleteTexture(s.tex);
   if(s.z)g.deleteRenderbuffer(s.z);
   if(s.target)g.deleteFramebuffer(s.target);
   g.useProgram(null);
   g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT)
  }
  scene=null;opts={};
  for(const k in s)delete s[k]
 }
 try{
  init();
  cv.style.cursor='grab';cv.style.touchAction='none';cv.style.userSelect='none';cv.tabIndex=0;
  if(!cv.hasAttribute('aria-label'))cv.setAttribute('aria-label','مجسّم تفاعلي. استخدم الأسهم للتدوير وزرّي الجمع والطرح للتقريب والتبعيد، وصفر لاستعادة المشهد.');
  listen(cv,'keydown',e=>{
   if(e.altKey||e.ctrlKey||e.metaKey)return;
   switch(e.key){
    case 'ArrowLeft':rotate(12);break;
    case 'ArrowRight':rotate(-12);break;
    case 'ArrowUp':rotate(0,10);break;
    case 'ArrowDown':rotate(0,-10);break;
    case '+':case '=':zoom(1.14);break;
    case '-':case '_':zoom(1/1.14);break;
    case 'Home':case '0':reset();break;
    default:return;
   }
   e.preventDefault();e.stopPropagation()
  });
  listen(cv,'wheel',e=>{e.preventDefault();zoom(Math.exp(-clamp(e.deltaY*(e.deltaMode?16:1),-220,220)*.0014))},{passive:false});
  listen(cv,'dblclick',reset);
  listen(cv,'pointerdown',e=>{
   if(e.button!==0)return;cv.focus({preventScroll:true});cv.setPointerCapture(e.pointerId);
   pointers.set(e.pointerId,[e.clientX,e.clientY]);cv.style.cursor='grabbing'
  });
  const distance=()=>{const [a,b]=pointers.values();return Math.max(1,Math.hypot(a[0]-b[0],a[1]-b[1]))};
  listen(cv,'pointermove',e=>{
   const prev=pointers.get(e.pointerId);if(!prev)return;
   const d=pointers.size===2?distance():0;
   pointers.set(e.pointerId,[e.clientX,e.clientY]);
   if(d){zoom(distance()/d);return}
   if(pointers.size===1){
    const ratio=180/Math.min(cv.clientWidth,cv.clientHeight);
    rotate((prev[0]-e.clientX)*ratio,(e.clientY-prev[1])*ratio)
   }
  });
  for(const event of ['pointerup','pointercancel','lostpointercapture'])listen(cv,event,e=>{pointers.delete(e.pointerId);if(!pointers.size)cv.style.cursor='grab';schedule()});
  listen(cv,'webglcontextlost',e=>{e.preventDefault();const report=opts.onError;destroy();report?.(Error('WebGL context lost'))});
  if(typeof ResizeObserver==='function'){observer=new ResizeObserver(schedule);observer.observe(cv)}else listen(window,'resize',schedule);
  draw();
  return {getViewState,setViewState,angle,destroy,rotate,reset,zoom,getZoom:()=>zfactor,isDragging:()=>pointers.size>0,setDark(v){dark=!!v;schedule()}}
 }catch(e){destroy();throw e}
}
