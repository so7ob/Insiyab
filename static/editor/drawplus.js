// The pending path is rendered entirely in the overlay. Commit adds one editable SVG layer.
;const {startDrawing,finishDrawing,undoDrawingPoint,repaintDrawing,isDrawing}=(()=>{
 const modes=['pen','pencil','line'],ink='#6745db',edge='#7750f5';
 const f=n=>Math.round(n*1000)/1000,fmtPoint=p=>f(p.x)+' '+f(p.y);
 const delta=(a,b)=>({x:a.x-b.x,y:a.y-b.y}),plus=(a,b,k=1)=>({x:a.x+b.x*k,y:a.y+b.y*k});
 const len=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y),middle=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2});
 const inPaper=p=>p.x>=0&&p.x<=512&&p.y>=0&&p.y<=512;
 let knots=[],free=[],active=null,hover=null,raf=0,lastTime=0,ignoreDblUntil=0,oldSel='';
 const isDrawing=()=>!mode3&&modes.includes(tool);
 function constrain(a,b,shift){
  if(!shift||!a)return {x:b.x,y:b.y};
  const d=len(a,b),theta=Math.round(Math.atan2(b.y-a.y,b.x-a.x)*4/Math.PI)*Math.PI/4;
  return {x:a.x+d*Math.cos(theta),y:a.y+d*Math.sin(theta)}
 }
 function pathData(list,close){
  if(!list.length)return '';
  let d='M'+fmtPoint(list[0].p);
  for(let i=1;i<list.length+(close?1:0);i++){
   const a=list[i-1],b=list[i%list.length];
   if(a.out||b.into)d+='C'+fmtPoint(a.out||a.p)+' '+fmtPoint(b.into||b.p)+' '+fmtPoint(b.p);
   else if(i<list.length)d+='L'+fmtPoint(b.p)
  }
  return d+(close?'Z':'')
 }
 function reduce(points,tol){
  if(points.length<3)return points.slice();
  const kept=new Uint8Array(points.length),stack=[0,points.length-1];
  kept[0]=kept[points.length-1]=1;
  while(stack.length){
   const end=stack.pop(),start=stack.pop(),a=points[start],b=points[end];
   const d=delta(b,a),n=d.x*d.x+d.y*d.y;
   let threshold=tol*tol,k=-1;
   for(let i=start+1;i<end;i++){
    const p=delta(points[i],a),s=n?Math.max(0,Math.min(1,(p.x*d.x+p.y*d.y)/n)):0;
    const err=(p.x-s*d.x)**2+(p.y-s*d.y)**2;
    if(err>threshold){threshold=err;k=i}
   }
   if(k!==-1){kept[k]=1;stack.push(start,k,k,end)}
  }
  return points.filter((_,i)=>kept[i])
 }
 // Unit-length neighboring tangents keep handles local when pointer samples are uneven.
 function smoothFreehand(close){
  const u=unit(),src=free.slice();
  if(close)src[src.length-1]=src[0];
  let tol=Math.max(.24,1.35*u),points=reduce(src,tol);
  while(points.length>420){tol*=1.45;points=reduce(src,tol)}
  if(close&&points.length>1)points.pop();
  if(points.length<3)return points.map(p=>({p}));
  return points.map((p,i)=>{
   const a=points[i-1]||(close?points.at(-1):null),b=points[i+1]||(close?points[0]:null);
   if(!a||!b){
    if(b)return {p,out:plus(p,delta(b,p),1/3)};
    return {p,into:plus(p,delta(a,p),1/3)}
   }
   const da=len(a,p)||1,db=len(p,b)||1;
   const axis={x:(p.x-a.x)/da+(b.x-p.x)/db,y:(p.y-a.y)/da+(b.y-p.y)/db};
   const size=Math.hypot(axis.x,axis.y);
   if(size<1.03)return {p};
   const ease=Math.min(1,(size-1)*1.45)/size/3;
   return {p,into:plus(p,axis,-ease*Math.min(da,2*db)),out:plus(p,axis,ease*Math.min(db,2*da))}
  })
 }
 function release(){
  if(!active)return;
  const id=active.id;active=null;
  if(desk.hasPointerCapture(id))desk.releasePointerCapture(id)
 }
 function clear(){
  release();cancelAnimationFrame(raf);raf=0;knots=[];free=[];hover=null;lastTime=0;
  sel.replaceChildren();art.style.pointerEvents='';work.style.cursor='default'
 }
 function startDrawing(k){
  if(mode3||busy||!modes.includes(k))return false;
  if(!isDrawing())oldSel=selected;
  clear();stopNodes();tool=k;selected='';tab='props';
  if(typeof fillIndex!=='undefined')fillIndex=0;
  if(typeof stopIndex!=='undefined')stopIndex=0;
  toolbar();layers();properties();repaintDrawing();pane();return true
 }
 function finishDrawing(cancel=false,close=false){
  if(!isDrawing())return false;
  const kind=tool;
  let list=knots;
  if(kind==='pencil'&&free.length>1)list=smoothFreehand(close);
  if(!cancel&&list.length<(close?3:2)){
   if(kind==='pen'){toast(close?'ضع ثلاث نقاط على الأقل لإغلاق المسار':'ضع نقطتين على الأقل لإنهاء المسار');return false}
   cancel=true
  }
  const d=cancel?'':pathData(list,close);
  clear();tool='pointer';ignoreDblUntil=performance.now()+430;
  if(cancel){selected=oldSel;refresh();return false}
  const label=kind==='line'?'خط مستقيم':kind==='pencil'?'رسم حر':close?'مسار مغلق':'مسار القلم';
  const path=svgEl('path',{d,stroke:ink,'stroke-width':close?1:6,'stroke-linecap':'round','stroke-linejoin':'round',fill:close?ink:'none'});
  selected=addWrap(path,label).dataset.l;tab='props';mutate();return true
 }
 function undoDrawingPoint(){
  if(!isDrawing())return false;
  if(tool!=='pen')return finishDrawing(true);
  release();lastTime=0;hover=null;
  if(knots.length){knots.pop();repaintDrawing();return true}
  return finishDrawing(true)
 }
 function scheduled(){
  if(!raf)raf=requestAnimationFrame(()=>{raf=0;repaintDrawing()})
 }
 function repaintDrawing(){
  if(!isDrawing())return;
  const u=unit();
  art.style.pointerEvents='none';work.style.cursor='crosshair';
  const frag=document.createDocumentFragment(),g=svgEl('g',{'data-drawing':tool,'pointer-events':'none'},frag);
  const line=(a,b,c=edge,w=1.2)=>svgEl('line',{x1:a.x,y1:a.y,x2:b.x,y2:b.y,stroke:c,'stroke-width':w*u},g);
  const dot=(p,r,fill,stroke)=>svgEl('circle',{cx:p.x,cy:p.y,r:r*u,fill,stroke,'stroke-width':1.5*u},g);
  const draw=(d,w,color,dash=false)=>svgEl('path',{d,fill:'none',stroke:color,'stroke-width':w,'stroke-linejoin':'round','stroke-linecap':'round',...(dash?{'stroke-dasharray':(4*u)+' '+(4*u)}:{})},g);
  if(tool==='pencil'){
   if(free.length>1)draw('M'+free.map(fmtPoint).join('L'),6,ink);
   if(free.length>4)dot(free[0],4.4,'#fff',edge)
  }else{
   const top=knots.at(-1),first=knots[0];
   if(knots.length>1)draw(pathData(knots,false),tool==='line'?6:Math.max(1.5*u,1.6),ink);
   if(top&&tool==='pen'){
    if(!active&&hover){
     const target=hover.snap?first:{p:hover.p};
     draw(pathData([top,target],false),1.5*u,edge,true);
     if(hover.snap)dot(first.p,8.5,'#7858ef16',edge);
     else dot(target.p,3,'white',edge)
    }
    for(const n of knots.slice(-2)){
     for(const h of [n.into,n.out])if(h){line(n.p,h);dot(h,3.8,edge,'#fff')}
    }
   }
   for(const [i,n]of knots.entries()){
    if(!i&&knots.length>2)dot(n.p,4.5,'#fff',edge);
    else svgEl('rect',{x:n.p.x-4*u,y:n.p.y-4*u,width:8*u,height:8*u,rx:u,stroke:n===top?'white':edge,fill:n===top?ink:'white','stroke-width':1.6*u},g)
   }
  }
  sel.replaceChildren(frag)
 }
 const blocked=e=>e.target.closest('button,input,select,textarea,.toolbar,#contextbar,#busy,[data-no-draw]');
 const consume=e=>{e.preventDefault();e.stopImmediatePropagation()};
 const closing=(p,e)=>knots.length>=3&&len(p,knots[0].p)<(e.pointerType==='touch'?16:9)*unit();
 function begin(e){
  if(!isDrawing()||busy||blocked(e)||e.button!==0||!e.target.closest('#board'))return;
  consume(e);if(active)return;
  const p=pos(e),u=unit();if(!inPaper(p))return;
  const now=performance.now();hover=null;
  if(tool==='pen'){
   if(closing(p,e)){finishDrawing(false,true);return}
   const last=knots.at(-1)?.p;
   if(last&&len(p,last)<(e.pointerType==='touch'?10:4)*u){
    if(knots.length>=2&&now-lastTime<465)finishDrawing();
    return
   }
   lastTime=now;
   knots.push({p:constrain(last,p,e.shiftKey)})
  }else if(tool==='line')knots=[{p}];
  else free=[p];
  active={id:e.pointerId,start:p,kind:tool};
  try{desk.setPointerCapture(e.pointerId)}catch{}
  repaintDrawing()
 }
 function motion(e,ending=false){
  if(!isDrawing()||busy)return;
  if(!active){
   if(tool==='pen'&&knots.length&&!blocked(e)&&e.pointerType!=='touch'){
    const p=pos(e);
    hover=inPaper(p)?{p:constrain(knots.at(-1).p,p,e.shiftKey),snap:closing(p,e)}:null;
    scheduled()
   }
   return
  }
  if(active.id!==e.pointerId||tool!==active.kind)return;
  consume(e);const p=pos(e),u=unit(),start=active.start;
  if(tool==='pen'){
   const n=knots.at(-1);
   if(len(p,start)>(e.pointerType==='touch'?4:2.2)*u){
    n.out=constrain(n.p,plus(n.p,delta(p,start)),e.shiftKey);
    if(!e.altKey)n.into=plus(n.p,delta(n.p,n.out));else delete n.into
   }else{delete n.into;delete n.out}
  }else if(tool==='line')knots[1]={p:constrain(start,p,e.shiftKey)};
  else {
   const evs=e.getCoalescedEvents?.()||[];
   const matrix=work.getScreenCTM().inverse();
   for(const a of [...evs,e]){
    const v=new DOMPoint(a.clientX,a.clientY).matrixTransform(matrix);
    if(len(v,free.at(-1))>(ending?.15:1.3)*u)free.push({x:v.x,y:v.y})
   }
   if(free.length>6000)free=free.filter((_,i)=>i%2===0||i===free.length-1)
  }
  scheduled()
 }
 function end(e){
  if(!active||active.id!==e.pointerId)return;
  if(!isDrawing()||tool!==active.kind){release();return}
  if(e.type!=='pointerup'){
   release();if(tool==='pen'){knots.pop();repaintDrawing()}else finishDrawing(true);
   return
  }
  motion(e,true);release();
  if(tool==='pen'){repaintDrawing();return}
  const u=unit();
  if(tool==='line'){finishDrawing(knots.length<2||len(knots[0].p,knots[1].p)<u*2);return}
  const longEnough=free.some(p=>len(p,free[0])>u*3);
  const close=longEnough&&free.length>6&&len(free.at(-1),free[0])<7*u&&free.some(p=>len(p,free[0])>24*u);
  finishDrawing(!longEnough,close)
 }
 desk.addEventListener('pointerdown',begin,true);
 desk.addEventListener('pointermove',motion,true);
 for(const type of ['pointerup','pointercancel','lostpointercapture'])desk.addEventListener(type,end,true);
 desk.addEventListener('pointerleave',()=>{if(!active&&isDrawing()){hover=null;scheduled()}},true);
 desk.addEventListener('dblclick',e=>{
  if(blocked(e))return;
  if(isDrawing()||performance.now()<ignoreDblUntil){
   consume(e);if(tool==='pen'&&knots.length>=2)finishDrawing()
  }
 },true);
 return {startDrawing,finishDrawing,undoDrawingPoint,repaintDrawing,isDrawing}
})();
