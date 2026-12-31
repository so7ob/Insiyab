;function cleanImport(text){
 const fail=(message='تعذّر استيراد الملف. اختر SVG بسيطًا بمسارات وأشكال وألوان مباشرة.')=>{throw new Error(message)};
 const budget=()=>fail('الرمز معقّد جدًا. قلّل عدد العناصر ونقاط المسار ثم أعد المحاولة.');
 if(typeof text!=='string'||!text.trim())fail();
 if(text.length>262144||new TextEncoder().encode(text).length>262144)fail('الحدّ الأقصى لملف SVG هو ٢٥٦ كيلوبايت.');
 const body=text.trim().replace(/^<\?xml\s+[^<>?]*\?>/,'').replace(/<!--(?:[^-]|-(?!-))*-->/g,'');
 if(/<\?|<!|\u0000/.test(body))fail('احذف تعريفات المستند وتعليمات المعالجة من ملف SVG.');
 if((body.match(/</g)||[]).length>805)budget();
 const src=new DOMParser().parseFromString(body,'image/svg+xml'),root=src.documentElement;
 const ns='http://www.w3.org/2000/svg',link='http://www.w3.org/1999/xlink';
 if(!root||root.localName!=='svg'||root.prefix||root.namespaceURI&&root.namespaceURI!==ns||src.querySelector('parsererror'))fail('بنية SVG غير صالحة. تحقّق من الملف وأعد المحاولة.');
 const dst=document.implementation.createDocument(ns,'svg',null),out=dst.documentElement;
 const keys=new Map(),pending=[],prefix='imp'+Array.from(crypto.getRandomValues(new Uint32Array(2)),n=>n.toString(36)).join('')+'_';
 const shapes=['path','rect','circle','ellipse','polygon','polyline','line'],grades=['linearGradient','radialGradient'];
 const typeAttrs={svg:'viewBox width height preserveAspectRatio version',g:'',defs:'',clipPath:'clipPathUnits',path:'d pathLength',rect:'x y width height rx ry',circle:'cx cy r',ellipse:'cx cy rx ry',line:'x1 y1 x2 y2',polygon:'points',polyline:'points',linearGradient:'gradientUnits gradientTransform spreadMethod x1 y1 x2 y2 href',radialGradient:'gradientUnits gradientTransform spreadMethod cx cy r fx fy fr href',stop:'offset stop-color stop-opacity',use:'x y href'};
 const common=new Set('fill stroke color stroke-width stroke-miterlimit stroke-linejoin stroke-linecap fill-rule clip-rule stroke-dasharray stroke-dashoffset opacity fill-opacity stroke-opacity clip-path transform vector-effect display visibility shape-rendering'.split(' '));
 const enums={display:['none','block','inline'],visibility:['visible','hidden','collapse'],'shape-rendering':['auto','optimizeSpeed','crispEdges','geometricPrecision'],'stroke-linejoin':['round','bevel','miter'],'stroke-linecap':['butt','square','round'],'fill-rule':['evenodd','nonzero'],'clip-rule':['evenodd','nonzero'],gradientUnits:['userSpaceOnUse','objectBoundingBox'],clipPathUnits:['userSpaceOnUse','objectBoundingBox'],spreadMethod:['pad','reflect','repeat'],'vector-effect':['none','non-scaling-stroke']};
 const finite=n=>Number.isFinite(n)&&Math.abs(n)<=1e6;
 const num=/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?$/;
 const idRx=/^[\p{L}_0-9][\p{L}_0-9:.\-]{0,95}$/u;
 // Parse only presentation declarations. No stylesheet or raw style value is
 // ever attached to the live document, including aliases such as xlink:href.
 const classes=[],styleKeys=new Set([...common,'stop-color','stop-opacity']);
 function declarations(raw){
  if(raw.length>4096||/[{}@\\<>!]/.test(raw))fail('استخدم خصائص ألوان وحدود مباشرة دون قواعد CSS مركّبة.');
  const pairs=[];
  for(const pair of raw.split(';')){
   if(!pair.trim())continue;
   const i=pair.indexOf(':'),key=pair.slice(0,i).trim().toLowerCase(),v=pair.slice(i+1).trim();
   if(i<1||!styleKeys.has(key)||!v)fail('خاصية تنسيق غير مدعومة في SVG. استخدم تعبئة وحدودًا مباشرة.');
   pairs.push([key,v]);if(pairs.length>40)budget()
  }
  return pairs
 }
 for(const st of root.querySelectorAll('style')){
  if(st.children.length||[...st.attributes].some(a=>a.name!=='type'||a.value!=='text/css'))fail('تدعم أوراق التنسيق أصناف الألوان البسيطة فقط.');
  let css=st.textContent.replace(/\/\*[\s\S]*?\*\//g,'').trim();
  if(!css)fail('ورقة التنسيق فارغة.');
  while(css){
   const rule=/^([^{}]+)\{([^{}]*)\}/.exec(css);
   if(!rule)fail('حوّل تنسيقات SVG إلى خصائص مباشرة داخل الأشكال.');
   const names=rule[1].split(',').map(t=>t.trim());
   if(names.length>32||!names.every(n=>/^\.[\w-]{1,96}$/.test(n)))fail('تدعم أوراق التنسيق أصناف الألوان البسيطة فقط.');
   classes.push({names:new Set(names.map(n=>n.slice(1))),values:declarations(rule[2])});
   if(classes.length>120)budget();
   css=css.slice(rule[0].length).trim()
  }
 }
 let nodeCount=0,pathBudget=0,visible=0;
 function numbers(v){
  const a=v.trim().split(/[\s,]+/);if(!a.length||a.some(x=>!num.test(x)||!finite(Number(x))))fail();return a.map(Number)
 }
 function transform(v){
  const regex=/\s*,?\s*(matrix|translate|rotate|scale|skewX|skewY)\s*\(([^()]*)\)/y;
  let pos=0,parts=[];
  while(pos<v.length){
   regex.lastIndex=pos;const match=regex.exec(v);if(!match||parts.length>=8)fail();pos=regex.lastIndex;
   const name=match[1],a=numbers(match[2]);
   if(!({matrix:[6],translate:[1,2],rotate:[1,3],scale:[1,2],skewX:[1],skewY:[1]}[name]).includes(a.length))fail();
   if(name==='matrix'&&Math.abs(a[0]*a[3]-a[2]*a[1])<1e-12)fail('تعذّر عكس مصفوفة تحويل إحدى الطبقات.');
   if(name==='scale'&&a.some(x=>Math.abs(x)>1000||Math.abs(x)<.00001))fail();
   parts.push(name+'('+a.join(' ')+')')
  }
  return parts.join(' ')
 }
 function ref(to,key,id,expected){
  if(!idRx.test(id))fail();pending.push({to,key,id,expected})
 }
 function attr(to,tag,key,val,inClip){
  if(key==='id'){
   if(!idRx.test(val)||keys.has(val))fail('يوجد معرّف مكرّر أو غير صالح في الرسم.');
   const fresh=prefix+keys.size;keys.set(val,{fresh,tag,to});to.setAttribute('id',fresh);if(shapes.includes(tag)||tag==='g'||tag==='use')to.setAttribute('data-source-name',val);return
  }
  if(/^(?:aria|data)-[\w-]+$/i.test(key)||['role','focusable','version','tabindex','class'].includes(key))return;
  if(/^on/i.test(key))fail('احذف معالجات الأحداث من ملف SVG.');
  if(['filter','mask','mask-type'].includes(key))fail('حوّل الأقنعة والمرشحات إلى مسارات أو قصّ بسيط أولًا.');
  if(key==='xmlns')return;
  if(!typeAttrs[tag].split(' ').includes(key)&&!(common.has(key)&&!grades.includes(tag)&&tag!=='stop'))fail('يحتوي الملف على خصائص غير مدعومة. استخدم ألوانًا مباشرة وتجنّب الأنماط البرمجية والتأثيرات الخارجية.');
  if(!val||key!=='d'&&key!=='points'&&val.length>512)fail();
  let v=val;
  if(Object.hasOwn(enums,key)){if(!enums[key].includes(v))fail()}
  else if(key==='d'){
   if(!/^[Mm]/.test(v)||/[^MmZzLlHhVvCcSsQqTtAa\s.,0-9eE+\-]/.test(v))fail();
   const args=v.match(/[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?/g);
   if(!args||args.some(x=>!finite(+x)))fail();
   pathBudget+=args.length;if(pathBudget>4000||(v.match(/[MmZzLlHhVvCcSsQqTtAa]/g)||[]).length>1500)budget()
  }else if(key==='points'){
   const a=numbers(v);if(a.length%2||a.length<4)fail();pathBudget+=a.length;if(pathBudget>4000)budget();v=a.join(' ')
  }else if(key==='viewBox'){
   const a=numbers(v);if(a.length!==4||a.slice(2).some(x=>x<=0||x>65536))fail('أبعاد الرسم غير صالحة.');v=a.join(' ')
  }else if(key==='preserveAspectRatio'){
   if(!/^(?:none|x(?:Min|Mid|Max)Y(?:Min|Mid|Max)(?:\s+(?:meet|slice))?)$/.test(v))fail()
  }else if(key==='gradientTransform'||key==='transform')v=transform(v);
  else if(key==='href'){
   if(!v.startsWith('#'))fail('يجب أن تشير جميع الروابط إلى عناصر داخل الرسم نفسه.');
   if(to.hasAttribute('href')){if(to.getAttribute('href')!==v)fail();return}
   to.setAttribute('href',v);ref(to,key,v.slice(1),tag==='use'?(inClip?shapes:[...shapes,'g']):grades);return
  }else if(['fill','stroke','color','stop-color','clip-path'].includes(key)){
   const match=/^url\(\s*(["']?)#([^"'()\s]+)\1\s*\)$/.exec(v);
   if(match){
    if(inClip||!['fill','stroke','clip-path'].includes(key))fail();
    ref(to,key,match[2],key==='clip-path'?['clipPath']:grades);return
   }
   if(key==='clip-path'){if(v!=='none')fail('يجب أن يشير القص إلى مسار داخل الملف نفسه.')}
   else if(!/^#(?:[a-f0-9]{3,4}|[a-f0-9]{6}|[a-f0-9]{8})$/i.test(v)&&v!=='none'&&!((/^[a-zA-Z]{1,24}$/.test(v)||/^(?:rgba?|hsla?)\([\d\s.,%+\-/]+\)$/i.test(v))&&CSS.supports('color',v)))fail('استخدم لونًا مباشرًا أو تدرّجًا معرّفًا داخل الرسم.');
  }else if(key==='stroke-dasharray'){
   if(v!=='none'){
    const a=numbers(v);if(a.length>24||a.some(x=>x<0))fail();v=a.join(' ')
   }
  }else{
   if(['opacity','fill-opacity','stroke-opacity','stop-opacity'].includes(key)&&v.endsWith('%')&&num.test(v.slice(0,-1)))v=String(+v.slice(0,-1)/100);
   const t=v.replace(/(%|px)$/,'');if(!num.test(t)||!finite(+t))fail();
   if(['r','rx','ry','fr','height','width','stroke-width','pathLength'].includes(key)&&+t<0)fail();
   if(tag==='svg'&&+t>65536)fail()
  }
  to.setAttribute(key,v)
 }
 function visit(el,parent,depth,inClip=false,defs=false){
  if(depth>16||++nodeCount>400||el.attributes.length>40)budget();
  const tag=el.localName,pt=depth?parent.localName:'';
  if(el.prefix||el.namespaceURI!==root.namespaceURI)fail();
  if(['title','desc'].includes(tag)&&!el.children.length)return;
  if(tag==='style')return;
  if(tag==='metadata'){
   if(el.querySelector('script,foreignObject,image,use,iframe,object,embed'))fail('بيانات وصفية غير مدعومة.');
   return
  }
  if(tag==='text'||tag==='tspan')fail('حوّل النصوص إلى مسارات قبل استيراد ملف SVG.');
  if(tag==='image')fail('الملف يحتوي على صورة نقطية. حوّلها إلى مسارات قبل استيرادها.');
  if(['foreignObject','script','a','iframe','animate','set','animateMotion','animateTransform'].includes(tag))fail('أزل الروابط والمحتوى التفاعلي من الرسم.');
  if(tag==='filter'||tag==='mask')fail('حوّل الأقنعة والمرشحات إلى مسارات أو قصّ بسيط أولًا.');
  if(!Object.hasOwn(typeAttrs,tag)||depth&&tag==='svg'||(grades.includes(pt)!==(tag==='stop'))||pt==='stop'||shapes.includes(pt)||pt==='use')fail('يقبل المحرّر المسارات والأشكال والمجموعات والتدرجات والقص البسيط فقط.');
  if(inClip&&!shapes.includes(tag)&&tag!=='use')fail();
  if(!defs&&!inClip&&(shapes.includes(tag)||tag==='use'))visible++;
  const to=depth?dst.createElementNS(ns,tag):out;
  const values=new Map();
  let label='';
  for(const a of el.attributes){
   if(a.namespaceURI==='http://www.w3.org/2000/xmlns/')continue;
   if(a.namespaceURI==='http://www.w3.org/XML/1998/namespace'&&['space','lang'].includes(a.localName))continue;
   if(a.namespaceURI==='http://www.inkscape.org/namespaces/inkscape'||a.namespaceURI==='http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd'){
    if(a.localName==='label')label=a.value.trim();
    continue
   }
   if(a.namespaceURI&&!(a.name==='xlink:href'&&a.namespaceURI===link))fail('يحتوي الملف على خصائص تابعة لتطبيق آخر. صدّره بصيغة SVG بسيطة.');
   if(a.name==='style')continue;
   if(values.has(a.localName)&&values.get(a.localName)!==a.value.trim())fail('يوجد أكثر من مرجع للعنصر نفسه.');
   values.set(a.localName,a.value.trim())
  }
  const cls=(el.getAttribute('class')||'').trim().split(/\s+/);
  if(cls.length>40)budget();
  for(const rule of classes)if(cls.some(n=>rule.names.has(n)))for(const pair of rule.values)values.set(...pair);
  if(el.hasAttribute('style'))for(const pair of declarations(el.getAttribute('style')))values.set(...pair);
  for(const [key,value] of values)attr(to,tag,key,value,inClip||tag==='clipPath');
  if(label&&/^[\p{L}\p{N}\p{M}_.() ـ-]{1,64}$/u.test(label))to.setAttribute('data-source-name',label);
  if(tag==='use'&&!to.hasAttribute('href'))fail();
  if(tag==='path'&&!to.hasAttribute('d'))fail();
  if(depth)parent.appendChild(to);
  for(const child of el.childNodes){
   if(child.nodeType===1)visit(child,to,depth+1,inClip||tag==='clipPath',defs||tag==='defs');
   else if(child.nodeType!==3||child.textContent.trim())fail()
  }
 }
 visit(root,null,0);
 if(!visible)fail('لم يُعثر على أشكال قابلة للتحرير في الرسم.');
 const linked=new Map(),mark=new Set(),uses=new Map();
 for(const {to,key,id,expected} of pending){
  const item=keys.get(id);if(!item||!expected.includes(item.tag))fail('يوجد مرجع محلي ناقص أو غير مدعوم.');
  if(key==='href'&&to.localName==='use'){
   if(pending.some(p=>p.to===item.to&&p.key==='clip-path'))fail('افصل القصّ عن العنصر المعاد استخدامه قبل الاستيراد.');
   if(item.tag==='g'&&(!item.to.closest('defs')||item.to.querySelector('defs,linearGradient,radialGradient,clipPath')))fail('يجب تعريف مجموعات النسخ المشتركة داخل defs وتجنّب التعريفات المتداخلة.');
   uses.set(to,item.to)
  }
  if(key==='href'&&grades.includes(to.localName))linked.set(to,item.to);
  to.setAttribute(key,key==='href'?'#'+item.fresh:'url(#'+item.fresh+')')
 }
 // Bound both breadth and depth of expanded SVG instances before attaching
 // any of them. Acyclic chains may otherwise expand far beyond XML size.
 const instanceCost=new Map();
 function measure(n,depth=0){
  if(mark.has(n)||depth>24)fail('يوجد تكرار دائري أو عميق في مراجع العناصر.');
  if(instanceCost.has(n)){
   const x=instanceCost.get(n);if(x.depth+depth>24)budget();return x
  }
  mark.add(n);
  const cost={nodes:1,bytes:(n.getAttribute('d')||n.getAttribute('points')||'').length,depth:0};
  for(const ch of uses.has(n)?[uses.get(n)]:n.children){
   const q=measure(ch,depth+1);
   cost.nodes+=q.nodes;cost.bytes+=q.bytes;cost.depth=Math.max(cost.depth,1+q.depth);
   if(cost.nodes>10000||cost.bytes>200000)budget()
  }
  mark.delete(n);instanceCost.set(n,cost);return cost
 }
 measure(out);
 for(const start of linked.keys()){
  mark.clear();
  for(let n=start;n;n=linked.get(n)){if(mark.has(n)||mark.size>=8)fail('تحقّق من مراجع التدرّجات في الملف.');mark.add(n)}
 }
 if(!out.hasAttribute('viewBox')){
  const dim=k=>{const v=out.getAttribute(k);return v&&!v.endsWith('%')?Number(v.replace(/px$/,'')):0};
  const w=dim('width'),h=dim('height');if(!(w>0&&h>0))fail('أضف viewBox أو عرضًا وارتفاعًا محدّدين في ملف SVG.');
  out.setAttribute('viewBox','0 0 '+w+' '+h)
 }
 out.setAttribute('width','512');out.setAttribute('height','512');
 return new XMLSerializer().serializeToString(out)
}

// Editable leaf layers live in board coordinates. Preserve opacity and clipping
// at group level so overlaps are composited once. Presentation values inherited
// by a shape become actual attributes, so edits don't leak to its siblings.
function initImportLayers(s,m){
 const norm=mat().translate(256,256).scale(512/448).translate(-256,-256).multiply(m);
 const [, ,iw,ih]=s.getAttribute('viewBox').split(/\s+/).map(Number),diag=Math.hypot(iw,ih)/Math.SQRT2;
 const colorCtx=document.createElement('canvas').getContext('2d');
 const colorFix=(n,key)=>{
  const val=n.getAttribute(key);
  if(!val||!colorCtx||/^(?:#|url|none|currentcolor|inherit|unset|revert|initial)/i.test(val))return;
  colorCtx.fillStyle='#000000';colorCtx.fillStyle=val;
  if(/^#[\da-f]{6}$/i.test(colorCtx.fillStyle))n.setAttribute(key,colorCtx.fillStyle)
 };
 const presentation='fill fill-rule fill-opacity clip-rule stroke stroke-opacity stroke-width stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin stroke-miterlimit color shape-rendering'.split(' ');
 const geo='path,rect,circle,ellipse,polygon,polyline,line',names={path:'مسار',rect:'مستطيل',circle:'دائرة',ellipse:'شكل بيضاوي',polygon:'مضلّع',polyline:'خط منكسِر',line:'خط'};
 const resources='defs,clipPath,linearGradient,radialGradient',defs=svgEl('defs',{},art),shapes=new Map(),layers=[];
 for(const n of A(geo+',defs g',s))if(n.id)shapes.set(n.id,n);
 for(const n of A(resources,s)){
  if(n.parentElement?.closest(resources))continue;
  if(n.localName==='defs')for(const child of n.children)defs.append(child.cloneNode(true));
  else defs.append(n.cloneNode(true))
 }
 for(const t of A('stop',defs))colorFix(t,'stop-color');
 for(const u of A('use',defs)){
  const id=(u.getAttribute('href')||'').slice(1),target=shapes.get(id);
  if(target&&!kid(defs,id))defs.append(target.cloneNode(true))
 }
 const local=n=>{
  const tr=n.transform?.baseVal?.consolidate()?.matrix;
  return tr?DOMMatrix.fromMatrix(tr):mat()
 };
 const prop=(el,inherited)=>{
  const copy={...inherited};
  for(const k of presentation)if(el.hasAttribute(k))copy[k]=el.getAttribute(k);
  return copy
 };
 const take=(el,outer,parent,props,sourceName='',hidden=false,visibility='visible')=>{
  if(el.matches(resources))return;
  const tag=el.localName,ownName=el.getAttribute('data-source-name')||'';
  let m=outer.multiply(local(el)),dst=parent;
  const style=prop(el,props),clip=el.getAttribute('clip-path'),opacity=el.getAttribute('opacity');
  hidden=hidden||el.getAttribute('display')==='none';
  visibility=el.getAttribute('visibility')||visibility;
  if(tag==='svg'||tag==='g'){
   if(opacity!==null&&Number(opacity)!==1)dst=svgEl('g',{opacity},dst);
   if(clip&&clip!=='none'){
    // A transform around the clipping group keeps clip geometry in its source
    // coordinate system while the editor sees ordinary board coordinates.
    const clipped=svgEl('g',{'clip-path':clip,transform:strM(m)},dst);
    dst=svgEl('g',{transform:strM(m.inverse())},clipped)
   }
   for(const child of el.children)take(child,m,dst,style,ownName||sourceName,hidden,visibility);
   return
  }
  const length=(k,extent)=>{
   const val=el.getAttribute(k)||'0';
   return parseFloat(val)*(val.endsWith('%')?extent/100:1)
  };
  const target=tag==='use'?shapes.get((el.getAttribute('href')||'').slice(1)):null;
  if(target?.localName==='g'&&!target.querySelector('use')&&!clip){
   const moved=m.translate(length('x',iw),length('y',ih));
   if(opacity!==null&&Number(opacity)!==1)dst=svgEl('g',{opacity},dst);
   take(target,moved,dst,style,ownName||sourceName,hidden,visibility);
   return
  }
  const ref=target?.localName==='g'?null:target;
  let shape=(ref||el).cloneNode(true),alpha=opacity;
  if(ref){
   if(clip&&clip!=='none')shape.setAttribute('clip-path',clip);
   if(ref.hasAttribute('opacity'))alpha=Number(alpha??1)*Number(ref.getAttribute('opacity'));
   m=m.translate(length('x',iw),length('y',ih)).multiply(local(ref));
   hidden=hidden||ref.getAttribute('display')==='none';
   visibility=ref.getAttribute('visibility')||visibility
  }
  const inherited=prop(shape,style);
  for(const [key,v] of Object.entries(inherited))shape.setAttribute(key,v);
  if(!shape.hasAttribute('fill'))shape.setAttribute('fill','#000000');
  for(const k of ['fill','stroke'])colorFix(shape,k);
  for(const [k,extent] of Object.entries({x:iw,width:iw,cx:iw,rx:iw,x1:iw,x2:iw,y:ih,height:ih,cy:ih,ry:ih,y1:ih,y2:ih,r:diag,'stroke-width':diag})){
   const v=shape.getAttribute(k);if(v?.endsWith('%'))shape.setAttribute(k,parseFloat(v)*extent/100)
  }
  for(const k of ['id','data-source-name','display','visibility','transform','opacity'])shape.removeAttribute(k);
  const g=svgEl('g',{transform:strM(m)});g.append(shape);
  const n=layers.length+1,typed=names[shape.localName]||(tag==='use'?'مجموعة مشتركة':'طبقة');
  const label=ownName||((sourceName?sourceName+' · ':'')+typed+' '+n);
  const l=addWrap(g,label,mat(),dst);
  if(hidden||visibility!=='visible')l.style.display='none';
  if(alpha!==null)l.setAttribute('opacity',alpha);
  layers.push(l)
 };
 take(s,norm,art,{});
 // Pick a visible central feature, avoiding a canvas-sized backing rectangle.
 let best=-Infinity,active=null;
 for(const l of layers){
  if(l.style.display==='none'||Number(l.getAttribute('opacity')??1)===0)continue;
  const b=bounds(l),span=Math.max(b.w,b.h),dist=Math.hypot(b.cx-256,b.cy-256);
  const score=Math.min(span,320)-3*dist-(span>=505&&Q('rect',l)?1e4:0);
  if(score>=best){best=score;active=l}
 }
 selected=(active||layers[0])?.dataset.l||'';
 syncLinks()
}
