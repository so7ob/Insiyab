// Rebind references inside clones, including reusable geometry under defs.
function independent(node){
 const map=new Map(),defs=Q('defs',art);
 function collect(n){
  for(const e of [n,...A('[id]',n)])if(e.id){const old=e.id;e.id=uid();map.set(old,e.id)}
 }
 function relink(n){
  for(const e of [n,...A('*',n)])for(const attr of e.attributes){
   const h=attr.localName==='href',old=h&&attr.value.startsWith('#')?attr.value.slice(1):urlKey(attr.value);
   if(!old)continue;
   if(!map.has(old)){
    const orig=kid(art,old);
    if(!orig)continue;
    const copy=orig.cloneNode(true);
    collect(copy);defs.append(copy);relink(copy)
   }
   attr.value=h?'#'+map.get(old):'url(#'+map.get(old)+')'
  }
 }
 collect(node);relink(node)
}
function detachPaint(){
 const {p,g,l}=paintData();
 if(!g||glassLayer(l))return;
 const id='url(#'+g.id+')';
 if(!A('*',art).some(n=>n!==p&&Array.from(n.attributes).some(a=>a.value===id||a.value==='#'+g.id)))return;
 const fresh=g.cloneNode(true);independent(fresh);Q('defs',art).append(fresh);
 p.setAttribute('fill','url(#'+fresh.id+')')
}
// The explicit Odoo base maps to the clip children, the accent to the cross children.
function syncIntersection(base,accent,inner,clip){
 function project(layer,target){
  const group=Q('[id="'+layer.dataset.kind+'"]',layer);
  if(!group)return;
  for(const [i,n] of Array.from(group.children).entries()){
   let match=target.children[i];if(!match)continue;
   if(n.localName==='path'&&match.localName!=='path'){
    const path=svgEl('path');match.replaceWith(path);match=path
   }
   if(n.localName!==match.localName)continue;
   for(const attr of ['d','rx','ry','width','height','x','y','points','cx','cy','r'])if(n.hasAttribute(attr))match.setAttribute(attr,n.getAttribute(attr))
  }
 }
 project(base,clip);project(accent,inner)
}
function pixels(l=layer()){return l&&Q('image[data-raster]',l)}
function rasterPanel(l){
 const n=pixels(l),[w,h]=current.source.size;
 const value=(key,defaultValue)=>Number(n.getAttribute('data-'+key)??defaultValue);
 return grp('صورة نقطية · '+w+' × '+h,
  range('crop','قص الحواف',value('crop',0),0,45,1,'%')+
  range('brightness','السطوع',value('brightness',100),0,200)+
  range('contrast','التباين',value('contrast',100),0,200)+
  colorField('tint',n.dataset.tint||'#6745db')+range('mix','مزج اللون',value('mix',0),0,100)+
  `<div class="actions">${B('mask','قناع دائري')+B('brush','فرشاة')+B('erase','ممحاة')+B('cleanMask','مسح القناع')}</div>`)
}
function resource(n,tag,attr=tag){
 let e=kid(art,urlKey(n.getAttribute(attr)));
 if(!e){e=svgEl(tag,{id:uid()},Q('defs',art));n.setAttribute(attr,'url(#'+e.id+')')}
 return e
}
function rasterField(k,v){
 const n=pixels();
 if(!n||!['tint','brightness','contrast','crop','mix'].includes(k))return false;
 n.dataset[k]=v;
 if(k==='crop'){
  const pad=448*v/100,clip=resource(n,'clipPath','clip-path');
  clip.replaceChildren(svgEl('rect',{x:pad,y:pad,width:448-2*pad,height:448-2*pad}));return true
 }
 const {tint='#6745db',contrast=100,brightness=100,mix=0}=n.dataset;
 const c=contrast/100,b=brightness/100,f=mix/100;
 const values=[1,3,5].map((at,i)=>{
  const row=[0,0,0,0,b*(.5-.5*c)*(1-f)+parseInt(tint.slice(at,at+2),16)/255*f];
  row[i]=c*b*(1-f);return row.join(' ')
 }).join(' ')+' 0 0 0 1 0';
 resource(n,'filter').replaceChildren(svgEl('feColorMatrix',{type:'matrix',values}));return true
}
let erasing=null;
function rasterAction(k){
 const n=pixels();if(!n||layer().dataset.lock)return;
 if(k==='brush')return startDrawing('pencil');
 if(k==='erase'){erasing=n;pane();toast('اسحب فوق الصورة للمسح');return}
 if(k==='mask')resource(n,'mask').replaceChildren(svgEl('circle',{cx:224,cy:224,r:224,fill:'white'}));
 if(k==='cleanMask')n.removeAttribute('mask');
 changed();refresh()
}
work.addEventListener('pointerdown',e=>{
 const n=erasing;if(!n)return;
 erasing=null;
 if(n!==pixels()||layer().dataset.lock)return;
 e.preventDefault();e.stopImmediatePropagation();
 const mask=resource(n,'mask'),id=e.pointerId;
 if(!mask.children.length)svgEl('rect',{width:448,height:448,fill:'white'},mask);
 const path=svgEl('path',{stroke:'black',fill:'none','stroke-width':24,'stroke-linecap':'round'},mask);
 const inverse=n.getScreenCTM().inverse();let d='';
 function point(evt){
  if(evt.pointerId!==id||d.length>120000)return;
  const p=new DOMPoint(evt.clientX,evt.clientY).matrixTransform(inverse);
  d+=(d?'L':'M')+fmt(p.x)+' '+fmt(p.y);path.setAttribute('d',d)
 }
 point(e);work.setPointerCapture(id);work.addEventListener('pointermove',point);
 work.addEventListener('lostpointercapture',()=>{work.removeEventListener('pointermove',point);changed();refresh()},{once:true})
},true)
