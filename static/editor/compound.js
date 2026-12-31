const glassLayer=(l=layer())=>isSale()&&l?.dataset.kind==='amber-arrow',saleBar=(l=layer())=>isSale()&&/^bar-(short|middle|tall)$/.test(l?.dataset.kind),
glassId=(l,k)=>(l?.dataset.refprefix||'')+k, glassRef=(l,k)=>Q('#'+CSS.escape(glassId(l,k)),art),glassTrace=l=>glassRef(l,'ribbon-contour'),
rShadow=l=>vLayers().find(n=>n.dataset.kind==='contact-shadows'&&(n.dataset.refprefix||'')===(l.dataset.refprefix||'')),
Sattr=(n,obj)=>{if(n)for(const [k,v]of Object.entries(obj))if(n.getAttribute(k)!==String(v))n.setAttribute(k,v);return n};
let glassMode='all',linkCorners=true,rememberNode=null,selectionLock=null,salesSource=null;
const contourTokens=d=>{
 let p=[0,0];let seq=(d.match(/[MLHVQCZ][^MLHVQCZ]*/g)||[]).filter(t=>t[0]!=='Z').map(t=>{
 const a=t.slice(1).match(/[-+]?(?:\d*\.)?\d+(?:e[-+]?\d+)?/gi)?.map(Number)||[];
 p=t[0]==='H'?[a[0],p[1]]:t[0]==='V'?[p[0],a[0]]:a.slice(-2);return {p,t:t.trim()}
 });
 if(seq.length>1&&seq.at(-1).t[0]==='C'&&seq.at(-1).p[0]===seq[0].p[0]&&seq.at(-1).p[1]===seq[0].p[1])seq.close=seq.pop().t;
 return seq
};
function masterSales(){
 if(!salesSource){const s=new DOMParser().parseFromString(cache.sales.styles['v1/n'],'image/svg+xml').documentElement;
 salesSource={s,points:contourTokens(Q('#ribbon-contour',s).getAttribute('d')).map(z=>z.p)}
 }
 return salesSource
}
function anchorKeys(l){const n=contourTokens(glassTrace(l).getAttribute('d')).length,stored=JSON.parse(l.dataset.anchors||'null');return stored?.length===n?stored:Array.from({length:n},(_,i)=>i*24/n)}
function setLandmarks(l,d){
 const pts=contourTokens(d).map(s=>s.p),was=contourTokens(glassTrace(l).getAttribute('d')).map(s=>s.p);
 if(pts.length!==was.length){
  let k=0,keys=anchorKeys(l);
  while(k<Math.min(pts.length,was.length)&&Math.hypot(pts[k][0]-was[k][0],pts[k][1]-was[k][1])<.0001)k++;
  if(pts.length>was.length)keys.splice(k,0,((keys[k-1]??-1)+(keys[k]??24))/2);else keys.splice(k,1);
  l.dataset.anchors=JSON.stringify(keys)
 }
 glassTrace(l).setAttribute('d',d);updateRibbonGeometry(l)
}
function traceBox(l){
 const p=glassTrace(l),b=p.getBBox();if(b.width&&b.height)return b;
 const e=svgEl('path',{d:p.getAttribute('d'),visibility:'hidden'},work),r=e.getBBox();e.remove();return r
}
function glassBounds(l){
 const t=getMat(l).multiply(getMat(l.firstElementChild)),g=svgEl('g',{visibility:'hidden','pointer-events':'none'},work);
 svgEl('path',{d:glassTrace(l).getAttribute('d'),transform:strM(t)},g);
 const {x,y,width:w,height:h}=g.getBBox();g.remove();
 return {x,y,w,h,cx:x+w/2,cy:y+h/2,rot:Math.atan2(t.b,t.a)*180/Math.PI}
}
function updateRibbonGeometry(l){
 const get=k=>glassRef(l,k),trace=get('ribbon-contour');if(!trace)return;
 const d=trace.getAttribute('d'),seq=contourTokens(d),keys=anchorKeys(l),orig=masterSales().points;
 if(!seq.length)return;
 const nearest=k=>keys.reduce((p,n,i)=>Math.abs(n-k)<Math.abs(keys[p]-k)?i:p,0);
 const drift=(...ks)=>{let x=0,y=0,n=0;
 for(const k of ks){let i=keys.indexOf(k);if(i<0)continue;x+=seq[i].p[0]-orig[k][0];y+=seq[i].p[1]-orig[k][1];n++}
 return [fmt(x/(n||1)),fmt(y/(n||1))]};
 const shift=([x,y])=>'translate('+x+' '+y+')';
 const pt=i=>seq[i].p.join(' '),segment=(a,b)=>'M'+pt(a)+seq.slice(a+1,b+1).map(s=>s.t).join('');
 const a=nearest(4),b=nearest(10),last=seq.length-1,edge=get('edge-reflection');
 const portions=[segment(0,a),segment(a,b),segment(b,last)+(seq.close||'L'+pt(0))];
 A('path',edge).forEach((p,i)=>Sattr(p,{d:portions[i]||d,'stroke-width':l.dataset.rim??9}));
 Sattr(get('ribbon-clip').firstElementChild,{d});
 const dip=drift(4,5,16,17),crest=drift(2,3,18,19),head=drift(6,7,8,9,10,11,12,13,14,15),foot=drift(0,1,20,21,22,23);
 const ext=traceBox(l),x=fmt(ext.x-100),y=fmt(ext.y-100),x2=fmt(ext.x+ext.width+100),y2=fmt(ext.y+ext.height+100);
 const plane='M'+x+' '+y+'H'+x2+'V'+y2+'H'+x+'Z';
 for(const g of [get('lower-ribbon'),get('upper-ribbon')])for(const [i,p]of [...g.children].entries()){
  if(i<10)Sattr(p,{d:plane});else Sattr(p,{transform:shift(crest)})
 }
 Sattr(Q('rect',get('frosted-glass')),{x,y,width:x2-x,height:y2-y});
 Sattr(Q(':scope > path:not([data-border])',get('amber-arrow')),{transform:shift(dip)});
 const U=fmt(x-Math.abs(dip[0])-1000),V=fmt(y-Math.abs(dip[1])-1000),X=fmt(x2+Math.abs(dip[0])+1000),Y=fmt(y2+Math.abs(dip[1])+1000);
 Sattr(get('body-mask').firstElementChild,{d:`M${U} ${V}H513V336L542 568L569 591C593 611 635 610 658 586Q680 567 716 569H${X}V${Y}H${U}Z`,transform:shift(dip)});
 Sattr(get('head-mask').firstElementChild,{d:`M513 ${V}H${X}V569.8H716Q680 567.8 658 586.8C635 610.8 593 611.8 569 591.8L542 568.8L513 336Z`,transform:shift(dip)});
 for(const [off,ids] of [[crest,['light-cut','glint','warm-light','bend-glow','lip','left-glow']],[dip,['gold','fold-right','reflected-sun','sunset']],[head,['golden-refraction','arrowhead','head-rim']],[foot,['peach','left-haze']]])for(const id of ids){
  const g=get(id);if(!g)continue;
  if(!g.hasAttribute('data-start-gradient'))g.dataset.startGradient=g.getAttribute('gradientTransform')||'';
  Sattr(g,{gradientTransform:shift(off)+' '+g.dataset.startGradient})
 }
 Sattr(get('transmission'),{x:'-80',y:'-80',width:672,height:672});
 for(const id of ['penumbra','soft-edge'])Sattr(get(id),{x:x-40,y:y-40,width:x2-x+80,height:y2-y+80});
 edge.style.pointerEvents='none';
 const extra=get('amber-arrow');let border=Q('[data-border]',extra);
 if(!border)border=svgEl('path',{'data-border':'1',fill:'none',stroke:'#af5529','stroke-width':0,'stroke-linejoin':'round','pointer-events':'none'},extra);
 Sattr(border,{d});l.dataset.ribbon='2'
}
function syncSales(){
 const clip=Q('#bar-clip',art),group=Q('#columns',art);if(!clip||!group)return;
 const temp=svgEl('g');
 for(const bar of vLayers().filter(l=>group.contains(l)&&l.style.display!=='none')){
  const obj=Q('rect,path,ellipse,circle,polygon',bar);if(!obj)continue;
  const e=obj.cloneNode(false);for(const k of ['id','opacity','fill','stroke','stroke-width','filter','class','style'])e.removeAttribute(k);
  const norm=getMat(bar.firstElementChild),relative=norm.inverse().multiply(getMat(bar)).multiply(norm);
  e.setAttribute('transform',strM(relative)+(obj.getAttribute('transform')||''));temp.append(e)
 }
 if(temp.innerHTML!==clip.innerHTML)clip.replaceChildren(...temp.children);
 for(const ar of vLayers().filter(l=>glassLayer(l))){
  if(!glassTrace(ar))continue;
  if(ar.dataset.ribbon!=='2')updateRibbonGeometry(ar);
  const m=getMat(ar),norm=getMat(ar.firstElementChild),rel=norm.inverse().multiply(m).multiply(norm),f=Q('use',glassRef(ar,'frosted-glass'));
  if(f)setMat(f,norm.inverse().multiply(m.inverse()));
  const sh=rShadow(ar);if(!sh)continue;
  sh.setAttribute('visibility',ar.style.display==='none'?'hidden':'visible');
  sh.setAttribute('opacity',fmt((ar.getAttribute('opacity')??1)*(ar.dataset.softShadow??1)));
  for(const u of A('use',sh)){if(u.dataset.base===undefined)u.dataset.base=u.getAttribute('transform')||'';u.setAttribute('transform',strM(rel)+' '+u.dataset.base)}
 }
}
function cloneRibbon(l){
 const prefix=uid()+'_',old=l.dataset.refprefix||'',sh=rShadow(l),n=l.cloneNode(true),shadow=sh?.cloneNode(true);
 const defs=Q('defs',art),detached=[],map=new Map();
 const excluded=['bar-clip','bar-rim','coral-short','coral-middle','coral-tall'];
 const names=[...Q('defs',masterSales().s).children].map(n=>n.id).filter(k=>!excluded.includes(k));
 for(const a of names){const node=glassRef(l,a);if(node)detached.push(node.cloneNode(true))}
 for(const p of glassPaints(l)){const id=urlKey(p.getAttribute(glassPaintKey(p)));if(id&&kid(art,id)&&!detached.some(n=>n.id===id))detached.push(kid(art,id).cloneNode(true))}
 const nodes=[...detached,n,shadow].filter(Boolean);for(const node of nodes)for(const el of [node,...A('[id]',node)])if(el.id){
  const newId=prefix+el.id.substring(el.id.startsWith(old)?old.length:0);map.set(el.id,newId);el.id=newId
 }
 for(const root of nodes)for(const a of [root,...A('*',root)])for(const obj of [...a.attributes]){
  const value=obj.value,link=urlKey(value);if(link&&map.has(link))obj.value='url(#'+map.get(link)+')';
  else if(obj.localName==='href'&&map.has(value.slice(1)))obj.value='#'+map.get(value.slice(1))
 }
 defs.append(...detached);for(const el of [n,shadow].filter(Boolean)){el.dataset.l=uid();el.dataset.refprefix=prefix;el.dataset.name+=' · نسخة'}
 if(shadow)sh.after(shadow);l.after(n);moveL(n,14,18);selected=n.dataset.l;tool='pointer';mutate()
}
function resetBar(l){
 const original=Q('#'+l.dataset.kind,masterSales().s),old=Q('path,rect',l),n=original.cloneNode(false);
 for(let k of ['fill','stroke','stroke-width','opacity'])if(old.hasAttribute(k))n.setAttribute(k,old.getAttribute(k));
 old.replaceWith(n);l.removeAttribute('data-freebar');tool='pointer';mutate();toast('استُعيدت زوايا العمود وبقي لونه وموضعه')
}
function resetRibbonShape(l){
 const d=Q('#ribbon-contour',masterSales().s).getAttribute('d');
 delete l.dataset.anchors;glassTrace(l).setAttribute('d',d);updateRibbonGeometry(l);tool='pointer';rememberNode=null;mutate();toast('استُعيد مسار السهم مع الإبقاء على الألوان')
}
