;function editPathHandles(path,hostG,opts={}){
 const vec=(x,y)=>({x,y}), plus=(a,b)=>vec(a.x+b.x,a.y+b.y), minus=(a,b)=>vec(a.x-b.x,a.y-b.y), times=(a,k)=>vec(a.x*k,a.y*k), len=p=>Math.hypot(p.x,p.y), mix=(a,b,t)=>plus(a,times(minus(b,a),t));
 const fmt=p=>[+p.x.toFixed(6),+p.y.toFixed(6)].join(' '), dot=(a,b)=>a.x*b.x+a.y*b.y;
 const tx=(m,p)=>vec(m.a*p.x+m.c*p.y+m.e,m.b*p.x+m.d*p.y+m.f);
 const icon=opts.color||'#6956df';
 let paths=[],current=null,active=true,drag=null,items=[],chosen=null,selection=[],link=opts.linkRounds===true,lastTap=null;
 const modes=new Set(['move','add','remove','bend','marquee']);
 let tool=modes.has(opts.mode)?opts.mode:'move',ghost=null;
 const svg=hostG.ownerSVGElement;
 function setSelection(nodes){
  selection=Array.from(new Set(nodes.filter(Boolean)));
  chosen=selection[0]||null
 }
 const explicit=()=>selection.map(n=>n.idx);
 const curved=(a,b)=>!!(a&&b&&(a.out||b.into));
 function moving(){
  if(!link||!chosen||selection.length!==1)return selection;
  const a=curved(chosen,chosen.after)?chosen:chosen.before,b=a?.after;
  if(!a||!b||a===b||!curved(a,b)||!a.before||!b.after||
     curved(a.before,a)||curved(b,b.after)||(opts.skipRoundStart&&a===a.group.nodes[0]))return selection;
  return [chosen,chosen===a?b:a]
 }
 function announce(){if(chosen)opts.onSelect?.(chosen.idx,explicit())}
 function selectNodes(indices){
  if(!active||!Array.isArray(indices)||!indices.length||indices.some(i=>!Number.isInteger(i)||!items[i]))return false;
  setSelection(indices.map(i=>items[i]));paint();announce();return true
 }
 const add=(p,out,into)=>{if(out)current.nodes.at(-1).out=out;current.nodes.push({p,into})};
 const move=p=>{current={closed:false,nodes:[]};paths.push(current);add(p)};
 function arc(a,rx,ry,rot,large,sweep,b){
  if(len(minus(a,b))<1e-10)return;
  if(!rx||!ry)return add(b);
  rx=Math.abs(rx);ry=Math.abs(ry);
  const theta=rot*Math.PI/180,co=Math.cos(theta),si=Math.sin(theta),half=times(minus(a,b),.5);
  const x=co*half.x+si*half.y,y=-si*half.x+co*half.y;
  const expand=Math.max(1,Math.hypot(x/rx,y/ry));rx*=expand;ry*=expand;
  const f=(large===sweep?-1:1)*Math.sqrt(Math.max(0,1/((x/rx)**2+(y/ry)**2)-1));
  const u=f*rx*y/ry,v=-f*ry*x/rx;
  const c=plus(mix(a,b,.5),vec(co*u-si*v,si*u+co*v));
  const start=Math.atan2((y-v)/ry,(x-u)/rx);
  let delta=Math.atan2((-y-v)/ry,(-x-u)/rx)-start;
  if(sweep&&delta<0)delta+=Math.PI*2;if(!sweep&&delta>0)delta-=Math.PI*2;
  const n=Math.max(1,Math.ceil(Math.abs(delta)*2/Math.PI-1e-8)),step=delta/n,dist=4/3*Math.tan(step/4);
  const offset=t=>vec(co*rx*Math.cos(t)-si*ry*Math.sin(t),si*rx*Math.cos(t)+co*ry*Math.sin(t));
  for(let i=0;i<n;i++){
   const t=start+step*i,t2=t+step;
   const p=plus(c,offset(t)),q=i===n-1?b:plus(c,offset(t2));
   add(q,plus(p,times(offset(t+Math.PI/2),dist)),minus(q,times(offset(t2+Math.PI/2),dist)))
  }
 }
 function parse(s){
  const number=/[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/y;
  let pos=0,cmd='',p=vec(0,0),previous='',c,q;
  function skip(){while(pos<s.length&&/[\s,]/.test(s[pos]))pos++}
  function read(flag=false){skip();if(flag&&/[01]/.test(s[pos]))return +s[pos++];number.lastIndex=pos;const m=number.exec(s);if(!m||!Number.isFinite(+m[0]))throw Error('path data');pos=number.lastIndex;return +m[0]}
  while(pos<s.length){
   skip();if(pos>=s.length)break;
   if(/[a-zA-Z]/.test(s[pos]))cmd=s[pos++];
   const k=cmd.toUpperCase(),rel=k!==cmd;
   const pair=()=>vec(read()+(rel?p.x:0),read()+(rel?p.y:0));
   if(!current&&k!=='M'&&k!=='Z')move(p);
   if(k==='Z'){
    if(current){
     const set=current.nodes;current.closed=true;p=set[0].p;
     if(set.length>1&&len(minus(set.at(-1).p,p))<1e-7)set[0].into=set.pop().into;
     current=null
    }
    cmd=''
   }
   else if(k==='M'){p=pair();move(p);cmd=rel?'l':'L'}
   else if(k==='L'){p=pair();add(p)}
   else if(k==='H'){p=vec(read()+(rel?p.x:0),p.y);add(p)}
   else if(k==='V'){p=vec(p.x,read()+(rel?p.y:0));add(p)}
   else if(k==='S'||k==='C'){
    const ctrl=k==='C'?pair():previous==='S'||previous==='C'?minus(times(p,2),c):p;
    c=pair();p=pair();add(p,ctrl,c)
   }else if(k==='Q'||k==='T'){
    q=k==='Q'?pair():previous==='T'||previous==='Q'?minus(times(p,2),q):p;
    const to=pair();add(to,mix(p,q,2/3),mix(to,q,2/3));p=to
   }else if(k==='A'){
    const rx=read(),ry=read(),rot=read(),large=read(true),sweep=read(true),b=pair();
    arc(p,rx,ry,rot,large,sweep,b);p=b
   }else throw Error('path command');
   previous=k
  }
 }
 function line(a,b){
  return a.out||b.into?'C'+fmt(a.out||a.p)+' '+fmt(b.into||b.p)+' '+fmt(b.p):'L'+fmt(b.p)
 }
 function serialize(){
  return paths.map(({nodes:n,closed})=>{
   let s='M'+fmt(n[0].p);
   for(let i=1;i<n.length;i++)s+=line(n[i-1],n[i]);
   if(closed)s+=(n.at(-1).out||n[0].into?line(n.at(-1),n[0]):'')+'Z';
   return s
  }).join('')
 }
 function indexNodes(){
  items=[];
  for(const group of paths){
   const a=group.nodes;
   for(let i=0;i<a.length;i++){
    const n=a[i];n.group=group;n.idx=items.length;items.push(n);
    n.before=a[i-1]||(group.closed?a.at(-1):null);
    n.after=a[i+1]||(group.closed?a[0]:null)
   }
  }
 }
 function commit(){
  const d=serialize();path.setAttribute('d',d);paint();opts.onChange?.(d)
 }
 function act(fn){if(!active||!chosen)return false;opts.onStart?.();fn();indexNodes();commit();announce();opts.onEnd?.();return true}
 function point(evt){
  const m=path.getScreenCTM().inverse(),p=new DOMPoint(evt.clientX,evt.clientY).matrixTransform(m);return vec(p.x,p.y)
 }
 function at(n,t){
  const a=n.p,d=n.after.p,b=n.out||a,c=n.after.into||d;
  return !n.out&&!n.after.into?mix(a,d,t):mix(mix(mix(a,b,t),mix(b,c,t),t),mix(mix(b,c,t),mix(c,d,t),t),t)
 }
 function nearest(n,p){
  const m=path.getScreenCTM();
  if(!curved(n,n.after)){
   const a=tx(m,n.p),v=minus(tx(m,n.after.p),a);
   return Math.min(1,Math.max(0,dot(v,minus(tx(m,p),a))/(dot(v,v)||1)))
  }
  const dst=t=>{
   const {x,y}=minus(at(n,t),p);
   return Math.hypot(m.a*x+m.c*y,m.b*x+m.d*y)
  };
  let best=0,error=Infinity;
  for(let i=0;i<=64;i++){const d=dst(i/64);if(d<error){best=i/64;error=d}}
  let lo=Math.max(0,best-1/64),hi=Math.min(1,best+1/64);
  for(let i=0;i<51;i++){const left=(lo*2+hi)/3,right=(lo+hi*2)/3;if(dst(left)<dst(right))hi=right;else lo=left}
  return (lo+hi)/2
 }
 function insert(n,p){return n?.after?insertAt(n,nearest(n,p)):false}
 function insertAt(n,t){
  if(!n?.after||t<.001||t>.999)return false;
  return act(()=>{
   const next=n.after,newNode={p:at(n,t)};
   if(n.out||next.into){
    const b=n.out||n.p,c=next.into||next.p,e=mix(b,c,t);
    n.out=mix(n.p,b,t);next.into=mix(c,next.p,t);
    n.symmetric=next.symmetric=false;
    newNode.into=mix(n.out,e,t);newNode.out=mix(e,next.into,t)
   }
   const a=n.group.nodes;a.splice(a.indexOf(n)+1,0,newNode);setSelection([newNode])
  })
 }
 function moveAnchor(n,d){
  for(const k of ['p','into','out'])if(n[k])n[k]=plus(n[k],d)
 }
 function remove(){
  if(!chosen||chosen.group.nodes.length<=(chosen.group.closed?3:2))return false;
  return act(()=>{
   const a=chosen.group.nodes,idx=a.indexOf(chosen);
   a.splice(idx,1);if(!chosen.group.closed){delete a[0].into;delete a.at(-1).out}setSelection([a[Math.min(idx,a.length-1)]])
  })
 }
 function segment(curve){
  const a=chosen,b=a?.after;if(!b||a===b)return false;
  if(curve&&curved(a,b))return true;
  return act(()=>{
   a.symmetric=b.symmetric=false;
   if(curve){a.out=mix(a.p,b.p,1/3);b.into=mix(a.p,b.p,2/3)}
   else{delete a.out;delete b.into}
  })
 }
 function symmetric(){
  if(!chosen?.before||!chosen.after)return false;
  const {p,before,after,into,out}=chosen;
  let axis=minus(out||p,into||p);
  if(!len(axis))axis=minus(after.p,before.p);
  if(!len(axis))axis=minus(after.p,p);
  if(!len(axis))return false;
  const lengths=[into,out].filter(Boolean).map(a=>len(minus(a,p))).filter(x=>x>1e-9);
  const radius=lengths.length?lengths.reduce((a,b)=>a+b,0)/lengths.length:Math.min(len(minus(before.p,p)),len(minus(after.p,p)))/3;
  if(!radius)return false;
  const d=times(axis,radius/len(axis));
  return act(()=>{chosen.into=minus(p,d);chosen.out=plus(p,d);chosen.symmetric=true})
 }
 function arrange(axis,spread){
  if(!['x','y'].includes(axis)||selection.length<(spread?3:2))return false;
  const nodes=[...selection].sort((a,b)=>a.p[axis]-b.p[axis]),first=nodes[0].p[axis],last=nodes.at(-1).p[axis];
  const target=chosen.p[axis];
  return act(()=>nodes.forEach((n,i)=>{
   const shift=vec(0,0);shift[axis]=(spread?first+i*(last-first)/(nodes.length-1):target)-n.p[axis];moveAnchor(n,shift)
  }))
 }
 function bendStart(e,n){
  if(drag||e.button!==0||!n.after)return;
  const start=point(e),t=Math.max(.08,Math.min(.92,nearest(n,start))),next=n.after;
  const a=3*t*(1-t)*(1-t),b=3*t*t*(1-t),norm=a*a+b*b;
  setSelection([n]);
  drag={id:e.pointerId,n,key:'bend',start,prev:start,next,started:false,group:[n,next],
   out:curved(n,next)?n.out||n.p:mix(n.p,next.p,1/3),
   into:curved(n,next)?next.into||next.p:mix(n.p,next.p,2/3),
   u:a/norm,v:b/norm};
  try{hostG.setPointerCapture(e.pointerId)}catch{}
  paint();announce()
 }
 function marqueeStart(e){
  if(!active||tool!=='marquee'||drag||e.button!==0)return;
  e.stopPropagation();e.preventDefault();
  const box=document.createElementNS('http://www.w3.org/2000/svg','polygon');
  for(const [k,v]of Object.entries({fill:icon,'fill-opacity':.11,stroke:icon,'stroke-width':1.2,'vector-effect':'non-scaling-stroke','stroke-dasharray':'4 3','pointer-events':'none','data-pathedit':'box'}))box.setAttribute(k,v);
  hostG.append(box);
  drag={id:e.pointerId,key:'marquee',box,start:vec(e.clientX,e.clientY),keep:e.shiftKey||e.ctrlKey||e.metaKey};
  try{hostG.setPointerCapture(e.pointerId)}catch{}
 }
 function marqueeUpdate(e){
  const mx=hostG.getScreenCTM().inverse(),pm=path.getScreenCTM(),a=drag.start,b=vec(e.clientX,e.clientY);
  drag.box.setAttribute('points',[a,vec(b.x,a.y),b,vec(a.x,b.y)].map(p=>fmt(tx(mx,p))).join(' '));
  const padding=len(minus(a,b))<4?7:0;
  const left=Math.min(a.x,b.x)-padding,right=Math.max(a.x,b.x)+padding,top=Math.min(a.y,b.y)-padding,bottom=Math.max(a.y,b.y)+padding;
  drag.found=items.filter(n=>{
   const {x,y}=tx(pm,n.p);
   return x>=left&&x<=right&&y>=top&&y<=bottom
  })
 }
 function dragStart(e,n,key){
  e.stopPropagation();e.preventDefault();
  if(drag||e.button!==0)return;
  const additive=key==='p'&&(e.ctrlKey||e.shiftKey||e.metaKey)&&!e.altKey;
  const wasMember=selection.includes(n),collapse=key==='p'&&wasMember&&selection.length>1&&!additive;
  if(additive&&wasMember&&selection.length>1){
   setSelection(selection.filter(x=>x!==n));paint();announce();return
  }
  if(key==='p'&&!e.altKey&&(additive||wasMember))setSelection([n,...selection]);
  else setSelection([n]);
  const other=key==='into'?'out':'into';
  const a=n[key]&&minus(n[key],n.p),b=n[other]&&minus(n[other],n.p);
  const linked=key!=='p'&&a&&b&&len(a)>0&&len(b)>0&&dot(a,b)/(len(a)*len(b))<-.9995;
  drag={id:e.pointerId,n,key,prev:point(e),other,linked,started:false,collapse,group:e.altKey?[n]:moving()};
  try{hostG.setPointerCapture(e.pointerId)}catch{}
  paint();announce()
 }
 function dragMove(e){
  if(!drag||drag.id!==e.pointerId)return;
  e.preventDefault();e.stopPropagation();
  if(drag.key==='marquee'){marqueeUpdate(e);return}
  const p=point(e),d=minus(p,drag.prev);if(!len(d))return;
  if(!drag.started){opts.onStart?.();drag.started=true}
  const {n,key,other,linked}=drag;drag.prev=p;
  if(key==='bend'){
   const delta=minus(p,drag.start);
   n.out=plus(drag.out,times(delta,drag.u));drag.next.into=plus(drag.into,times(delta,drag.v));
   n.symmetric=drag.next.symmetric=false
  }
  else if(key==='p'){for(const item of drag.group)moveAnchor(item,d)}
  else{
   n[key]=plus(n[key],d);const v=minus(n[key],n.p);
   if(e.altKey){n.symmetric=false;drag.linked=false}
   else if(n.symmetric)n[other]=minus(n.p,v);
   else if(linked&&len(v))n[other]=minus(n.p,times(v,len(minus(n[other],n.p))/len(v)))
  }
  commit()
 }
 function end(e){
  if(!drag||drag.id!==e.pointerId)return;
  if(drag.key==='marquee'){
   e.stopPropagation();
   if(e.type==='pointerup')marqueeUpdate(e);
   const {found,keep,box}=drag;drag=null;box.remove();
   if(hostG.hasPointerCapture(e.pointerId))hostG.releasePointerCapture(e.pointerId);
   if(e.type==='pointerup'&&found?.length){setSelection(keep?[...selection,...found]:found);paint();announce()}
   return
  }
  e.stopPropagation();const {started,collapse,n}=drag;drag=null;
  if(hostG.hasPointerCapture(e.pointerId))hostG.releasePointerCapture(e.pointerId);
  if(started)opts.onEnd?.();
  else if(collapse){setSelection([n]);paint();announce()}
 }
 function paint(){
  if(!active||!hostG.getScreenCTM()||!path.getScreenCTM())return;
  const mx=hostG.getScreenCTM().inverse().multiply(path.getScreenCTM()),pt=p=>vec(mx.a*p.x+mx.c*p.y+mx.e,mx.b*p.x+mx.d*p.y+mx.f);
  const s=Number(opts.size)||1,root=document.createDocumentFragment();
  const el=(tag,attrs)=>{
   const x=document.createElementNS('http://www.w3.org/2000/svg',tag);
   for(const k in attrs)x.setAttribute(k,attrs[k]);root.append(x);return x
  };
  function hit(element,key,n){
   element.setAttribute('data-pathedit',key);element.setAttribute('data-idx',n.idx);
   element.style.cursor=tool==='marquee'?'crosshair':key==='edge'?(tool==='bend'?'grab':tool==='remove'?'default':'copy'):key==='p'?(tool==='remove'?'pointer':'move'):'crosshair';
   element.style.touchAction='none';
   element.onpointerdown=e=>{
    e.stopPropagation();e.preventDefault();if(e.button!==0||drag)return;
    if(key==='edge'){
     if(tool==='add'){if(!insert(n,point(e)))opts.onLimit?.('endpoint')}
     else if(tool==='bend')bendStart(e,n)
    }else if(tool==='remove'&&key==='p'){
     setSelection([n]);if(!remove()){paint();announce();opts.onLimit?.('minimum')}
    }else dragStart(e,n,key)
   };
   if(key==='edge'&&tool==='add'){
    element.onpointermove=e=>{
     if(!ghost||drag)return;
     const t=nearest(n,point(e));if(t<.001||t>.999){ghost.setAttribute('visibility','hidden');return}
     const v=pt(at(n,t));ghost.setAttribute('transform','translate('+fmt(v)+')');ghost.setAttribute('visibility','visible')
    };
    element.onpointerleave=()=>ghost?.setAttribute('visibility','hidden')
   }
   element.ondblclick=e=>{e.stopPropagation();e.preventDefault();if(tool==='move'&&key==='edge'&&element.isConnected)insert(n,point(e))};
   if(key==='edge')element.onpointerup=e=>{
    if(tool!=='move'||e.pointerType!=='touch'&&e.pointerType!=='pen')return;
    const second=lastTap&&lastTap.n===n&&e.timeStamp-lastTap.time<380&&Math.hypot(e.clientX-lastTap.x,e.clientY-lastTap.y)<13;
    lastTap=second?null:{n,time:e.timeStamp,x:e.clientX,y:e.clientY};
    if(second){e.preventDefault();e.stopPropagation();insert(n,point(e))}
   };
   element.onclick=e=>e.stopPropagation();
  }
  for(const n of items){
   const b=n.after;if(!b)continue;
   const d='M'+fmt(pt(n.p))+(n.out||b.into?'C'+fmt(pt(n.out||n.p))+' '+fmt(pt(b.into||b.p))+' '+fmt(pt(b.p)):'L'+fmt(pt(b.p)));
   el('path',{d,stroke:icon,'stroke-width':s*1.25,fill:'none','pointer-events':'none'});
   hit(el('path',{d,stroke:'transparent','stroke-width':s*(tool==='add'||tool==='bend'?16:11),fill:'none','pointer-events':'stroke'}),'edge',n)
  }
  function control(n,key){
   if(!n||!n[key]||!(key==='into'?n.before:n.after)||len(minus(pt(n.p),pt(n[key])))<s*1.5)return;
   const a=pt(n.p),b=pt(n[key]);
   el('line',{x1:a.x,y1:a.y,x2:b.x,y2:b.y,stroke:icon,'stroke-width':1.15*s,'pointer-events':'none'});
   hit(el('circle',{cx:b.x,cy:b.y,r:s*3.9,stroke:'#fff','stroke-width':1.35*s,fill:icon,'pointer-events':'all'}),key,n)
  }
  if(chosen&&(tool==='move'||tool==='bend')){control(chosen.before,'out');control(chosen.after,'into');control(chosen,'into');control(chosen,'out')}
  const selectedSet=new Set(selection),linkedSet=new Set(drag?.group||moving());
  for(const n of items){
   const a=pt(n.p),sel=selectedSet.has(n),pair=!sel&&linkedSet.has(n),r=(n===chosen?4.9:sel?4.4:3.8)*s;
   const ink=tool==='remove'?'#d03746':icon;
   hit(el('rect',{x:a.x-r,y:a.y-r,width:2*r,height:2*r,rx:1.25*s,stroke:sel?'#fff':ink,'stroke-width':1.5*s,fill:sel?ink:pair?'#d7ccff':'#fff','data-selected':n===chosen?'primary':sel?'group':pair?'linked':'false','pointer-events':'all'}),'p',n)
  }
  ghost=null;
  if(tool==='add'){
   ghost=el('g',{'data-pathedit':'preview','pointer-events':'none',visibility:'hidden'});
   ghost.append(el('circle',{r:7*s,fill:'#0b937c',stroke:'#fff','stroke-width':1.25*s}));
   ghost.append(el('path',{d:'M'+(-3.4*s)+' 0 H'+(3.4*s)+' M0 '+(-3.4*s)+' V'+(3.4*s),stroke:'#fff','stroke-width':1.65*s,'stroke-linecap':'round'}))
  }
  if(tool==='marquee'&&svg){
   const r=svg.getBoundingClientRect(),m=hostG.getScreenCTM().inverse();
   const points=[vec(r.left,r.top),vec(r.right,r.top),vec(r.right,r.bottom),vec(r.left,r.bottom)].map(v=>fmt(tx(m,v))).join(' ');
   el('polygon',{points,fill:'transparent','pointer-events':'all',style:'cursor:crosshair;touch-action:none','data-pathedit':'marquee'})
  }
  hostG.replaceChildren(root)
 }
 const events={pointermove:dragMove,pointerup:end,pointercancel:end,lostpointercapture:end,click:e=>e.stopPropagation(),dblclick:e=>e.stopPropagation()};
 try{parse(path.getAttribute('d')||'')}catch{paths=[]}
 indexNodes();const initial=Array.isArray(opts.selectedIndices)?opts.selectedIndices.map(i=>items[i]).filter(Boolean):[];
 setSelection(initial.length?initial:[items[opts.selected]||items.find(n=>n.into||n.out)||items[0]]);
 for(const k in events)hostG.addEventListener(k,events[k]);
 svg?.addEventListener('pointerdown',marqueeStart,true);
 paint();
 return {
  get count(){return items.length},get selected(){return chosen?.idx??-1},
  get selectedIndices(){return explicit()},
  get movingIndices(){return moving().map(n=>n.idx)},
  get closed(){return !!chosen?.group?.closed},
  get hasNext(){return !!chosen?.after},
  get isCurved(){return curved(chosen,chosen?.after)},
  get isSymmetric(){return !!chosen?.symmetric},
  mode(next){if(active&&!drag&&modes.has(next)&&next!==tool){tool=next;lastTap=null;paint()}return tool},
  getPoint(index=chosen?.idx){return items[index]?.p?{...items[index].p}:null},
  linkRounds(value){if(typeof value==='boolean'){link=value;paint()}return link},
  select(index){return selectNodes([index])},
  selectMany:selectNodes,
  refresh:paint,
  remove,symmetric,
  insertHere(i,x,y){return insert(items[i],point({clientX:x,clientY:y}))},
  insertMid(){return insertAt(chosen,.5)},
  straight(){return segment(false)},
  curve(){return segment(true)},
  align(axis){return arrange(axis,false)},
  distribute(axis){return arrange(axis,true)},
  toggleClosed(){if(!chosen||chosen.group.nodes.length<2)return false;return act(()=>{chosen.group.closed=!chosen.group.closed})},
  smooth(){
   if(!chosen||!(chosen.before||chosen.after))return false;
   return act(()=>{
    chosen.symmetric=false;const {p,before,after}=chosen,axis=minus(after?.p||p,before?.p||p),unit=times(axis,1/(len(axis)||1));
    if(before)chosen.into=minus(p,times(unit,len(minus(before.p,p))/3));
    if(after)chosen.out=plus(p,times(unit,len(minus(after.p,p))/3))
   })
  },
  corner(){return act(()=>{delete chosen.into;delete chosen.out;chosen.symmetric=false})},
  nudge(dx,dy){return Number.isFinite(dx)&&Number.isFinite(dy)&&act(()=>{for(const n of moving())moveAnchor(n,vec(dx,dy))})},
  destroy(){active=false;svg?.removeEventListener('pointerdown',marqueeStart,true);for(const k in events)hostG.removeEventListener(k,events[k]);hostG.replaceChildren();drag=null}
 }
}
