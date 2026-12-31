;function soft3D(cv,src,opts={}){
 const recipe=opts.raster;
 if(recipe)cv={width:320,height:320,style:{},getAttribute:()=>null,getContext:()=>({
  createImageData:(x,y)=>({data:new Uint8ClampedArray(x*y*4)}),putImageData:()=>{}
 })};
 const ctx=cv.getContext('2d',{alpha:true});
 if(!ctx)throw Error('Canvas unavailable');
 const clamp=(v,a,b)=>Math.min(b,Math.max(a,v)),deg=Math.PI/180;
 const baseW=cv.width||400,baseH=cv.height||400;
 const origin={az:opts.azimuth??31.7,el:opts.elevation??34.3,zoom:1};
 let camera={...origin},state={},dead=false,raf=0,delayed=0,observer=null,dirty=true;
 const abort=new AbortController(),pointers=new Map(),before=[cv.style.cursor,cv.style.touchAction,cv.style.userSelect,cv.getAttribute('tabindex')];
 const on=(t,s,fn,extra={})=>t.addEventListener(s,fn,{...extra,signal:abort.signal});
 const mount=softScene(src,opts),{scene,parts,hasLid,byVertex}=mount;
 const stride=12,d=scene.data,tri=scene.indices,vCount=d.length/stride;
 const projection=new Float32Array(6*vCount),nScale=recipe?1:Math.min(2,Math.max(1.4,window.devicePixelRatio||1));
 const srgb=new Uint8ClampedArray(8193);
 for(let i=0;i<srgb.length;i++){
  let c=i/2048;if(c>.883)c=.883+.117*(1-Math.exp((.883-c)/.147));
  srgb[i]=255*(1.055*Math.pow(c,1/2.4)-.055)
 }
 function convert(c){return srgb[clamp((c*2048+.5)|0,0,8192)]}
 function smooth(a,b,x){x=clamp((x-a)/(b-a),0,1);return x*x*(3-2*x)}
 let w=0,h=0,frame,pixels,zMap,owner,vnx,vny,vnz,mPos;
 function size(x,y){
  if(w===x&&h===y)return;
  cv.width=w=x;cv.height=h=y;const n=x*y;
  frame=ctx.createImageData(w,h);pixels=frame.data;
  zMap=new Float32Array(n);owner=new Int32Array(n);
  vnx=new Float32Array(n);vny=new Float32Array(n);vnz=new Float32Array(n);mPos=new Float32Array(n)
 }
 function draw(preview=false){
  if(dead)return;
  const cw=cv.clientWidth||baseW,ch=cv.clientHeight||baseH;
  const ratio=Math.min(preview?1:nScale,(preview?320:800)/Math.max(cw,ch));
  size(Math.max(1,Math.round(cw*ratio)),Math.max(1,Math.round(ch*ratio)));
  pixels.fill(0);zMap.fill(-Infinity);owner.fill(-1);
  const yaw=camera.az*deg,pitch=camera.el*deg,cos=Math.cos(yaw),sin=Math.sin(yaw),up=Math.cos(pitch),tilt=Math.sin(pitch);
  const lean=.34*Math.sin(yaw-origin.az*deg)+.14*Math.sin(pitch-origin.el*deg);
  const ambient=clamp(state.light??1,.45,1.6),strength=clamp(state.shadow??1,0,1);
  let sx=0,sy=0;
  const proj=projection;
  for(let i=0,p=0;i<d.length;i+=stride,p+=6){
   if(scene.ranges[byVertex[p/6]].hidden)continue;
   for(let k=0;k<6;k+=3){
    let x=d[i+k],y=d[i+k+1],z=d[i+k+2],depth=x*sin+z*cos;
    proj[p+k]=x*cos-z*sin;
    proj[p+k+1]=y*up-depth*tilt;
    proj[p+k+2]=depth*up+y*tilt
   }
   sx=Math.max(sx,Math.abs(proj[p]));sy=Math.max(sy,Math.abs(proj[p+1]))
  }
  const span=Math.min(w*.83/scene.rx,h*.82/scene.ry,w*.91/(sx||1),h*.91/(sy||1))*.5*camera.zoom;
  for(let p=0;p<proj.length;p+=6){proj[p]=w*.5+proj[p]*span-.5;proj[p+1]=h*.5-proj[p+1]*span-.5}
  let visible=false;
  for(let t=0;t<tri.length;t+=3){
   const v=tri[t],prt=byVertex[v];if(scene.ranges[prt].hidden)continue;
   const a=v*6,b=tri[t+1]*6,c=tri[t+2]*6;
   const x0=proj[a],y0=proj[a+1],z0=proj[a+2],x1=proj[b],y1=proj[b+1],x2=proj[c],y2=proj[c+1];
   const xlo=Math.max(0,Math.ceil(Math.min(x0,x1,x2))),xhi=Math.min(w-1,Math.floor(Math.max(x0,x1,x2)));
   const ylo=Math.max(0,Math.ceil(Math.min(y0,y1,y2))),yhi=Math.min(h-1,Math.floor(Math.max(y0,y1,y2)));
   if(xhi<xlo||yhi<ylo)continue;
   const dx1=x1-x0,dx2=x2-x0,dy1=y1-y0,dy2=y2-y0,det=dx1*dy2-dy1*dx2;
   if(Math.abs(det)<1e-8)continue;
   const uu=dy2/det,uv=-dx2/det,vu=-dy1/det,vv=dx1/det;
   const q1=proj[b+2]-z0,q2=proj[c+2]-z0;
   const m0=d[v*stride+11],m1=d[tri[t+1]*stride+11]-m0,m2=d[tri[t+2]*stride+11]-m0;
   for(let y=ylo;y<=yhi;y++){
    let u=(xlo-x0)*uu+(y-y0)*uv,l=(xlo-x0)*vu+(y-y0)*vv;
    for(let x=xlo,j=x+y*w;x<=xhi;x++,j++,u+=uu,l+=vu){
     if(u<-.000001||l<-.000001||u+l>1.000001)continue;
     const z=z0+q1*u+q2*l;if(z<zMap[j])continue;
     owner[j]=v;zMap[j]=z;visible=true;
     const r=1-u-l;
     vnx[j]=proj[a+3]*r+proj[b+3]*u+proj[c+3]*l;
     vny[j]=proj[a+4]*r+proj[b+4]*u+proj[c+4]*l;
     vnz[j]=proj[a+5]*r+proj[b+5]*u+proj[c+5]*l;
     mPos[j]=m0+m1*u+m2*l
    }
   }
  }
  if(visible&&pitch>0&&strength>0){
   const foot=scene.floor,e=scene.extent,pads=scene.pads,tint=scene.tint;
   const sh=clamp(tilt*4,0,1)*(state.dark?1.65:scene.terminal?1:.8)*strength;
   for(let y=0,idx=0;y<h;y++){
    const depth=(foot[1]*up-(h*.5-y-.5)/span)/tilt;
    for(let x=0;x<w;x++,idx++){
     if(owner[idx]!==-1)continue;
     const hor=(x+.5-w*.5)/span;
     const fx=hor*cos+depth*sin-foot[0],fz=depth*cos-hor*sin-foot[2];
     if(Math.abs(fx)>e[0]+.34||Math.abs(fz)>e[1]+.34)continue;
     let alpha=0;
     if(pads[2]>0){
      for(let p=0;p<32&&pads[p+2]>0;p+=4){
       const radius=Math.min(pads[p+2],pads[p+3]);
       const dx=Math.max(0,Math.abs(fx-pads[p]-.012)-pads[p+2]+radius),dz=Math.max(0,Math.abs(fz-pads[p+1]+.008)-pads[p+3]+radius);
       const gap=Math.sqrt(dx*dx+dz*dz);
       alpha=Math.max(alpha,.204*(1-smooth(.31*radius,radius+.126,gap))+.101*(1-smooth(.2*radius,radius+.228,gap)))
      }
     }else{
      const dx=Math.max(0,Math.abs(fx-.021)-e[0]*.91+.13),dz=Math.max(0,Math.abs(fz+.009)-e[1]*.91+.13);
      const dist=Math.max(0,Math.sqrt(dx*dx+dz*dz)-.13);
      alpha=.2*Math.exp(-280*dist*dist)+.104*Math.exp(-37*dist*dist)
     }
     if(alpha<.001)continue;
     const o=4*idx;pixels[o]=255*tint[0];pixels[o+1]=255*tint[1];pixels[o+2]=255*tint[2];pixels[o+3]=255*alpha*sh
    }
   }
  }
  const samples=preview?0:14,ox=[],oy=[],dx=[],dy=[],r2=[],off=[];
  for(let j=0;j<samples;j++){
   const phase=.57+j*2.39996323,l=(j+.5)/samples,rad=(.006+.17*l*l)*span;
   ox[j]=Math.round(Math.cos(phase)*rad);oy[j]=Math.round(-Math.sin(phase)*rad);
   dx[j]=ox[j]/span;dy[j]=-oy[j]/span;r2[j]=dx[j]*dx[j]+dy[j]*dy[j];off[j]=ox[j]+oy[j]*w
  }
  for(let j=0;j<owner.length;j++){
   const id=owner[j];if(id<0)continue;
   let nx=vnx[j],ny=vny[j],nz=vnz[j],length=1/(Math.sqrt(nx*nx+ny*ny+nz*nz)||1);
   nx*=length;ny*=length;nz*=length;
   const b0=id*stride,raw=d[b0+10],kind=Math.round(raw),metal=(raw-kind)*2.5;
   const rough=clamp(d[b0+9],.16,.97),m=mPos[j];
   const k=clamp((-.491*nx+.756*ny+.438*nz)*.74+.26,0,1);
   const f=Math.max(0,.896*nx+.188*ny+.403*nz);
   const back=Math.max(0,.365*nx+.771*ny-.521*nz);
   const t=clamp(1-nz,0,1),fres=t*t*t*Math.sqrt(t);
   const power=121-rough*110;
   const sp1=-.29*nx+.446*ny+.848*nz,sp2=.535*nx+.112*ny+.838*nz;
   const specA=sp1>.50?Math.pow(sp1,power):0;
   const specB=sp2>.50?Math.pow(sp2,power*1.3):0;
   let spec=(specA*(2.75-rough*2.1)+specB*(1.22-rough))*Math.max(.01,1+1.4*metal);
   let shade=0;
   if(samples>0){
    const x=j%w,z=zMap[j];
    for(let p=0;p<samples;p++){
     if(x+ox[p]<0||x+ox[p]>=w)continue;
     const dz=zMap[j+off[p]]-z;if(!(dz>-.218&&dz<.218))continue;
     const dist=Math.sqrt(r2[p]+dz*dz);
     if(dist>0)shade+=Math.max(0,(dx[p]*nx+dy[p]*ny+dz*nz)/dist-.145)*(1-smooth(.028,.218,dist))
    }
    shade=Math.min(.48,shade*1.92/samples)
   }
   let r=clamp(d[b0+6],.001,1),g=clamp(d[b0+7],.001,1),b=clamp(d[b0+8],.001,1);
   let lr,lg,lb,er,eg,eb;
   if(kind<5){
    lr=.51+ny*.11+k*.661+f*.242;lg=.438+ny*.11+k*.651+f*.222;lb=.395+ny*.11+k*.621+f*.18;
    er=.129*fres+.226*back*back;eg=.107*fres+.177*back*back;eb=.077*fres+.1*back*back
   }else{
    lr=.52+ny*.129+k*.75+f*.133;lg=.455+ny*.129+k*.7275+f*.147;lb=.40+ny*.129+k*.69+f*.163;
    eb=.05*fres+.185*back*back;er=eb*.90;eg=eb*.94;
    if(kind>=10){lr*=.82;lg*=.82;lb*=.82;spec*=2.75}
    else if(kind===9){
     const intensity=1.09-.24*smooth(.3,1,m),glow=.012*(1-smooth(.05,.6,m));
     r=r*intensity+glow;g=g*intensity+glow;b=b*intensity+glow;spec*=.92
    }else if(kind>5){
     const o=m-.33-lean*.11,q=.012+.008*smooth(.17,.92,o)+(1-smooth(.157,.175,o))*(.093+.065*(1-smooth(-.12,.161,o)));
     r+=((kind===6?1:kind===7?.42:.49)-r)*q;
     g+=((kind===6?.65:kind===7?1:.90)-g)*q;
     b+=((kind===6?.39:kind===7?.88:1)-b)*q;spec*=1.21
    }else spec*=1.1
   }
   let cr=.043*spec,cg=.04*spec,cb=.034*spec;
   if(metal>0){
    const refl=.42+.48*smooth(-.7,.4,ny)+.18*fres,strip=metal*Math.exp(-16*Math.abs(ny+.34*nx-.37));
    lr+=.89*metal*(refl-lr);lg+=.89*metal*(refl-lg);lb+=.89*metal*(refl-lb);
    cr+=cr*(r-1)*.7*metal+.14*strip;cg+=cg*(g-1)*.7*metal+.15*strip;cb+=cb*(b-1)*.7*metal+.16*strip
   }
   const rim=1+.65*metal;
   r=convert((r*lr+cr+er*rim)*(1-shade*(kind>=5?1:.82))*ambient);
   g=convert((g*lg+cg+eg*rim)*(1-shade*(kind>=5?.98:1))*ambient);
   b=convert((b*lb+cb+eb*rim)*(1-shade*(kind>=5?.95:1))*ambient);
   if(kind>0&&kind<5){
    const q=kind===1?.026+.059*Math.exp(-2.35*Math.abs(m-lean+.19))+.036*Math.exp(-17*Math.abs(m-lean+.15)):kind===2?.15:kind===3?.24:.60;
    r+=(255-r)*q;g+=((kind===1?216:kind===2?223:kind===3?175:183)-g)*q;b+=((kind===1?200:kind===2?211:kind===3?144:155)-b)*q
   }
   const o=4*j;pixels[o]=r;pixels[o+1]=g;pixels[o+2]=b;pixels[o+3]=255
  }
  ctx.putImageData(frame,0,0);dirty=preview
 }
 function softScene(input,op){
  const a=(recipe?require('./engine3.js').prepare3:prepare3)(input,op),map=new Uint32Array(a.scene.data.length/12);
  a.scene.ranges.forEach((r,i)=>map.fill(i,r.start/12,r.end/12));
  return {...a,byVertex:map}
 }
 function getCamera(){return {...camera}}
 function normalize(){
  camera.az=(camera.az%360+360)%360;camera.el=clamp(camera.el,-1.56/deg,1.56/deg);
  camera.zoom=clamp(camera.zoom,.48,2.7)
 }
 function schedule(quick=false){
  if(dead)return;
  dirty=true;
  if(quick===true){
   clearTimeout(delayed);
   delayed=setTimeout(()=>{delayed=0;if(!dead&&dirty){cancelAnimationFrame(raf);raf=0;draw(false)}},132)
  }
  if(!raf)raf=requestAnimationFrame(()=>{raf=0;if(dirty&&!dead)draw(!!delayed)})
 }
 function flush(){
  cancelAnimationFrame(raf);raf=0;clearTimeout(delayed);delayed=0;
  if(dirty&&!dead)draw(false)
 }
 function set(next={}){
  if(dead)return;
  state=next;mount.set(next);camera=mount.getCamera();schedule(true)
 }
 function snapshot(){if(dead)return '';flush();return cv.toDataURL('image/png')}
 function pick(x,y){
  if(dead)return -1;flush();
  const r=cv.getBoundingClientRect();
  const u=Math.floor((x-r.left)*w/r.width),v=Math.floor((y-r.top)*h/r.height);
  if(u<0||u>=w||v<0||v>=h)return -1;
  const i=owner[v*w+u];return i<0?-1:byVertex[i]
 }
 function destroy(){
  if(dead)return;
  dead=true;clearTimeout(delayed);clearTimeout(wheelTimer);cancelAnimationFrame(raf);observer?.disconnect();abort.abort();
  for(const id of pointers.keys())if(cv.hasPointerCapture(id))cv.releasePointerCapture(id);pointers.clear();
  cv.style.cursor=before[0];cv.style.touchAction=before[1];cv.style.userSelect=before[2];
  if(before[3]==null)cv.removeAttribute('tabindex');else cv.setAttribute('tabindex',before[3]);
  ctx.clearRect(0,0,w,h)
 }
 let wheelTimer=0,cursorTap=null;
 function end(){clearTimeout(wheelTimer);wheelTimer=0;opts.onEnd?.()}
 function change(){normalize();schedule(true);opts.onCamera?.(getCamera())}
 function rotate(dx=0,dy=0){camera.az+=dx;camera.el+=dy;change()}
 function zoom(k){camera.zoom*=k;change()}
 function reset(){camera={...origin};change()}
 normalize();
 if(recipe){
  state={...recipe.model,dark:recipe.dark,camera:recipe.camera};
  if(recipe.colors) state.parts=parts.map(p=>({
   color:/chrome|metal/i.test(p.material)?null:recipe.colors[/second|edge|accent/i.test(p.material)?1:0]||recipe.colors[0]
  }));
  mount.set(state);camera=mount.getCamera();draw();return pixels
 }
 try{
  cv.style.cursor='grab';cv.style.touchAction='none';cv.style.userSelect='none';cv.tabIndex=0;
  if(!cv.hasAttribute('aria-label'))cv.setAttribute('aria-label','مجسّم تفاعلي. استخدم الأسهم للتدوير وزرّي الجمع والطرح للتقريب والتبعيد، وصفر لاستعادة المشهد.');

  on(cv,'keydown',e=>{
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
   e.preventDefault();e.stopPropagation();end()
  });
  on(cv,'wheel',e=>{
   e.preventDefault();zoom(Math.exp(-clamp(e.deltaY*(e.deltaMode?16:1),-220,220)*.0014));
   clearTimeout(wheelTimer);wheelTimer=setTimeout(end,200)
  },{passive:false});
  on(cv,'pointerdown',e=>{
   if(e.button!==0)return;
   if(wheelTimer)end();
   cv.focus({preventScroll:true});cv.setPointerCapture(e.pointerId);
   cursorTap=pointers.size?null:[e.clientX,e.clientY];
   pointers.set(e.pointerId,[e.clientX,e.clientY]);cv.style.cursor='grabbing'
  });
  const distance=()=>{const [a,b]=pointers.values();return Math.max(1,Math.hypot(a[0]-b[0],a[1]-b[1]))};
  on(cv,'pointermove',e=>{
   const prev=pointers.get(e.pointerId);if(!prev)return;
   if(cursorTap&&Math.hypot(e.clientX-cursorTap[0],e.clientY-cursorTap[1])<4)return;
   cursorTap=null;
   const d=pointers.size===2?distance():0;
   pointers.set(e.pointerId,[e.clientX,e.clientY]);
   if(d){zoom(distance()/d);return}
   if(pointers.size===1){
    const ratio=180/Math.min(cv.clientWidth,cv.clientHeight);
    rotate((prev[0]-e.clientX)*ratio,(e.clientY-prev[1])*ratio)
   }
  });
  for(const event of ['pointerup','pointercancel','lostpointercapture'])on(cv,event,e=>{
   if(!pointers.delete(e.pointerId)||pointers.size)return;
   cv.style.cursor='grab';schedule();
   const click=cursorTap;cursorTap=null;
   if(!click){end();return}
   if(event==='pointerup'&&opts.onPick){const n=pick(e.clientX,e.clientY);if(n!==-1)opts.onPick(n)}
  });

  if(typeof ResizeObserver==='function'){observer=new ResizeObserver(()=>schedule());observer.observe(cv)}else on(window,'resize',()=>schedule());
  draw(true);schedule(true);
  return {parts,hasLid,set,snapshot,getCamera,destroy,pick,isDragging:()=>pointers.size>0}
 }catch(e){destroy();throw e}
}

if(typeof module!=="undefined")module.exports={soft3D};
