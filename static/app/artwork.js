const imageMap=new Map(),finishCache=new Map(),tintCache=new Map(),waiting=new Set();
function remember(bucket,key,url,limit=420){
 if(bucket.size>=limit)bucket.delete(bucket.keys().next().value);
 bucket.set(key,url);return url
}
function sourceKey(a,k,night=prefs.dark){return night&&a.images[k+'Dark']?k+'Dark':k}
function familySrc(a,k=prefs.theme,night=prefs.dark){return a.images[sourceKey(a,k,night)]}
function recolor(a,sty,src,colors,dark,source,frozenEngine){
 const group=sourceKey(a,sty,dark),baseStyle=frozenEngine||(sty==='extra'?sty:engine(sty));
 const cacheKey=[a.id,group,src,(source||[]).join(','),...colors].join('.');
 if(tintCache.has(cacheKey))return tintCache.get(cacheKey);
 let task=(async()=>{
  const im=new Image();im.src=src;await im.decode();
  const cvs=document.createElement('canvas');cvs.width=cvs.height=src.startsWith('/static/thumb/')?196:baseStyle==='naht'?448:336;
  const ctx=cvs.getContext('2d',{willReadFrequently:true});const z=cvs.width/Math.max(im.naturalWidth,im.naturalHeight),w=im.naturalWidth*z,h=im.naturalHeight*z;ctx.drawImage(im,(cvs.width-w)/2,(cvs.height-h)/2,w,h);
  const img=ctx.getImageData(0,0,cvs.width,cvs.height),d=img.data;
  const rgb=x=>[1,3,5].map(n=>parseInt(x.slice(n,n+2),16));
  const from=(source||a.repaint?.[group]||a.tones[group]).map(rgb),to=from.map((_,i)=>rgb(colors[i%colors.length]));
  if(baseStyle==='classic'&&from.length===2&&colors.length===1)to[1]=(.285*to[0][0]+.56*to[0][1]+.155*to[0][2])>205?[32,35,51]:[255,255,255];
  const clamp=x=>Math.max(0,Math.min(1,x));
  const lum=c=>.285*c[0]+.56*c[1]+.155*c[2],L=from.map(lum),T=to.map(lum);
  const maps=new Map();
  for(let j=0;j<d.length;j+=4){
   if(!d[j+3])continue;
   const r=d[j],g=d[j+1],b=d[j+2],h=(r<<16)|(g<<8)|b;
   let out=maps.get(h);
   if(!out){
    const y=.285*r+.56*g+.155*b;
    let wt=0,red=0,green=0,blue=0;
    for(let i=0;i<from.length;i++){
      const q=from[i],t=to[i],ratio=y/(L[i]||1),high=clamp((y-L[i])/Math.max(25,255-L[i]));
      const shade=clamp(ratio),beta=baseStyle==='naht'||baseStyle==='raff'?.53:.92;
      const dd=(r-q[0]*shade-(255-q[0])*high)**2+(g-q[1]*shade-(255-q[1])*high)**2+(b-q[2]*shade-(255-q[2])*high)**2+beta*(y-L[i])**2;
      let w=1/((dd+75)*(dd+75)),tint=high;
      if(baseStyle==='classic'&&from.length===2){w=i===0?1-clamp((y-183)/64):clamp((y-183)/64);if(i===1)tint=0}
      wt+=w;red+=w*(t[0]*shade+(255-t[0])*tint);green+=w*(t[1]*shade+(255-t[1])*tint);blue+=w*(t[2]*shade+(255-t[2])*tint)
    }
    out=[red/wt,green/wt,blue/wt];maps.set(h,out)
   }
   d[j]=out[0];d[j+1]=out[1];d[j+2]=out[2]
  }
  ctx.putImageData(img,0,0);return cvs.toDataURL('image/webp',.975)
 })();
 return remember(tintCache,cacheKey,task,80)
}
function packURL(c,role='preview',frozen=null){
 const sha=frozen?.pack||appData(c.appId).artwork[c.style];
 const slot=c.kind==='native'?'native':c.idea+'-'+c.variant;
 return '/media/artwork/'+sha+'/'+c.style+'/'+slot+'/'+role
}
function art(c,small=false,frozen=null){
 if(c.artworkId){
   const a=frozen?.app||appData(c.appId),night=prefs.dark&&c.style==='nuqta';
   const record=frozen?.record||a.sheets[c.style][c.kind==='native'?'native':c.idea+'-'+c.variant];
   if(record.id!==c.artworkId)throw Error('مرجع الرسم غير مطابق');
   const tile=small&&c.style==='naht'&&c.palette==='default';
   const src=packURL(c,night?'dark':'preview',frozen)+(tile?'?size=144':'');
   const from=record.colors||a.tones[sourceKey(a,c.style)];
   return [src,c.palette==='default'?null:()=>recolor(a,c.style,src,c.colors,night,from,c.style)]
 }
 const night=prefs.dark,a=frozen?.app||appData(c.appId),k=c.style,s=frozen?.engine||engine(k),palette=c.colors,key=[a.slug,frozen?.token||designId(c),s,k,...palette].join('.');
 if(c.ref){
    const group=sourceKey(a,k),full=a.images[group];
    const src=small&&/^\/static\/art\/(naht|raff)\//.test(full)?'/static/thumb/'+s+'/'+a.slug+'.webp':full;
    if(c.palette==='default'&&!a.repaint?.[group])return [src];
    return [src,()=>recolor(a,k,src,palette,night,null,s)];
 }
 const token=frozen?.token||a.ideas[c.idea-1][2+c.variant][1],shape=token.replace('!',''),extra=frozen?frozen.extra:extraFor(a.id,c.idea,c.variant,k);
 if(extra){
   const src=(prefs.dark&&extra.dark)||extra.url;
   return [src,c.palette==='default'?null:()=>recolor(a,'extra',src,palette,night,extra.colors)]
 }
 if(finishCache.has(key))return [finishCache.get(key)];
 const idx=a.id===14?Number(shape.replace('pos','')):(frozen?.index||designId(c));
 const pigment=[palette[0],palette[1]||(s==='classic'?'#FFFFFF':palette[0]),palette[2]||palette[0]];
 if(a.id===14){
  if(s==='naht')return [nahtModels[idx],c.palette==='default'&&k===s?null:()=>NahtPaint.url(idx,pigment.slice(0,2))];
  if(s==='raff')return [models[idx-1],c.palette==='default'&&k===s?null:()=>ModelPaint.url(idx-1,pigment)];
 }
 const svg=s==='raff'||s==='naht'?reliefURL(shape,s,pigment):'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(a.id===14?drawMark(idx,s,pigment):graphicSVG(shape,s,pigment));
 return [remember(finishCache,key,svg)]
}
let paintSeq=0;
const jobs=new Map();
function revisionArt(c,frozen){
 if(!c?.appId||c.ref||c.artworkId)return null;
 const entry=frozen?frozen.extra:extraFor(c.appId,c.idea,c.variant,c.style);
 return entry?.model?entry:null
}
function hasScene(c,frozen){
 const a=frozen?.app||appData(c.appId);
 return c.style==='naht'&&(!!revisionArt(c,frozen)||!!c.artworkId||c.ref==='naht'&&a?.orbit&&!a.customImages?.includes('naht'))
}
function sceneSource(c,frozen){
 if(frozen)return {group:boot.group.id,slug:frozen.app.slug};
 return boot.group?{version:boot.id,choice:c}:{round:boot.id,choice:c}
}
function openScene(c,frozen,apply,start){
 const a=frozen?.app||appData(c.appId);
 const slot=c.kind==='native'?'native':c.idea+'-'+c.variant;
 const edited=revisionArt(c,frozen);
 const origin=edited?edited.view:c.artworkId?(frozen?.record||a.sheets.naht[slot]).view:a.view;
 return Naht.open({source:sceneSource(c,frozen),url:edited?edited.model:c.artworkId?packURL(c,'model',frozen):a.orbit,
   compressed:!edited&&!c.artworkId,origin,start:start||frozen?.view,dark:prefs.dark,save:boot.savedViews,apply,
   current:boot.group?72:sz,label:boot.group?'تطبيق على العنصر':'استخدام هذه الزاوية'})
}
// Share in-flight requests in this account's page. Never cache a rejected render.
const sceneJobs=new Map(),sceneCache=new Map(),sceneQueue=[];
let activeScenes=0;
function startSceneJob(){
 if(activeScenes>=2||!sceneQueue.length)return;
 activeScenes++;
 sceneQueue.shift()().finally(()=>{activeScenes--;startSceneJob()})
}
function thumbnail(source,view){
 const dark=prefs.dark,key=JSON.stringify(['preview',source,view,dark]);
 if(sceneCache.has(key))return Promise.resolve(sceneCache.get(key));
 if(!sceneJobs.has(key)){
  const task=new Promise((resolve,reject)=>{
   sceneQueue.push(()=>Naht.request(source,'preview',{view,dark}).then(resolve,reject));
   startSceneJob()
  }).then(blob=>remember(sceneCache,key,blob,24)).finally(()=>sceneJobs.delete(key));
  sceneJobs.set(key,task)
 }
 return sceneJobs.get(key)
}
function mark(c,props='',frozen=null,view=frozen?.view){
 if(view&&hasScene(c,frozen)){
  const source=sceneSource(c,frozen);
  const k=++paintSeq;
  const snapshot=structuredClone(source);
  jobs.set(k,async()=>URL.createObjectURL(await thumbnail(snapshot,view)));
  const [fallback]=art(c,false,frozen);
  return '<img draggable="false" alt="معاينة الزاوية" data-fallback="'+E(fallback)+'" data-view data-render="'+k+'" '+props+'>'
 }
 let [src,work]=art(c,props.includes('familyIcon')||props.includes('data-thumb'),frozen);
 if(c.artworkId)props+=' data-artwork="'+E(c.artworkId)+'"'+(props.includes('familyIcon')?' loading="lazy"':'');
 if(work){let k=++paintSeq;jobs.set(k,work);props+=' data-render="'+k+'"'}
 return '<img draggable="false" alt="" src="'+src+'" '+props+'>'
}
function paint(root=document){
 for(const im of root.querySelectorAll('img[data-render]')){
  const key=+im.dataset.render;
  if(!jobs.has(key))continue;
  const job=jobs.get(key);jobs.delete(key);
  const p=job().then(async u=>{
   try{if(im.isConnected){im.src=u;await im.decode()}}
   finally{if(u.startsWith('blob:'))URL.revokeObjectURL(u)}
  }).catch(()=>{
   if(im.hasAttribute('data-view')){
    if(!im.isConnected)return;
    im.removeAttribute('data-view');im.src=im.dataset.fallback;
    im.alt='معاينة بديلة من زاوية المصدر';notify('تعذّر عرض الزاوية. تظهر معاينة بديلة من المصدر.');return
   }
   if(im.isConnected){if(!im.dataset.artwork&&im.closest('#launchGrid'))im.src='/static/app/neutral.svg';notify('تعذّر تحديث لون الصورة. أعد اختيار اللوحة.')}
  }).finally(()=>{im.removeAttribute('data-render');waiting.delete(p)});
  waiting.add(p)
 }
}
const check=()=>`<i class="tick">${ui('check')}</i>`;
const swatch=arr=>`<span class="swatch">${arr.map(h=>`<i style="background:${h}"></i>`).join('')}</span>`;

