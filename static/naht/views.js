// Common dialog for a single, version-bound drawing. Never writes a ballot.
const Naht = (()=>{
 const schema='insiyab.view/1';
 function view(azimuthDeg,elevationDeg,zoom=1){
  if(![azimuthDeg,elevationDeg,zoom].every(Number.isFinite)||Math.abs(azimuthDeg)>360||
    Math.abs(elevationDeg)>89.39||zoom<.48||zoom>2.7)throw Error('تحقّق من قيم الزاوية');
  return {schema,azimuthDeg:Math.round(((azimuthDeg%360+360)%360)*100)/100%360,
   elevationDeg:Math.max(-89.38,Math.min(89.38,Math.round(elevationDeg*100)/100)),zoom:+zoom.toFixed(4)}
 }
 const camera=v=>({az:v.azimuthDeg,el:v.elevationDeg,zoom:v.zoom});
 const from=c=>view(c.az,c.el,c.zoom);
 const button=(id,label)=>`<button type="button" data-angle="${id}">${label}</button>`;
 const axes=[['azimuthDeg','الدوران الأفقي',-360,360],['elevationDeg','الارتفاع',-89.38,89.38],['zoom','التقريب',.48,2.7]];
 async function request(source,op,params={},signal){
  const result=await fetch('/views/',{method:'POST',signal,headers:{'Content-Type':'application/json',
   'X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},body:JSON.stringify({source,op,...params})});
  if(!result.ok||result.redirected)throw Error((await result.json().catch(()=>null))?.error||'تعذّر فتح المجسّم. أعد المحاولة.');
  return op==='preview'?result.blob():result.json()
 }
 const modules=new Map();
 function load(name){
  if(!modules.has(name))modules.set(name,new Promise((resolve,reject)=>{
   const script=document.createElement('script');script.src='/static/naht/'+name+'.js';
   script.onload=resolve;script.onerror=()=>{modules.delete(name);reject(Error('تعذر تحميل العارض'))};
   document.head.append(script)
  }));
  return modules.get(name)
 }
 async function open({source,url,compressed,origin,start,save=true,apply,label='تطبيق على البطاقة',dark=false,current=72}){
  const box=document.createElement('dialog'),base=view(...origin);
  let currentView=start||base,held,engine,rows=[],timer,pending,blobURL,valid=false;
  const find=s=>box.querySelector(s),buttons=items=>items.map(v=>button(...v)).join('');
  box.className='view-controls';box.setAttribute('aria-label','ضبط الزاوية');
  box.innerHTML=`<div class="vrow"><strong>ضبط الزاوية</strong></div><div class="view-body">
  <div class="vscene"><canvas></canvas></div><div class="vrow">
  ${buttons([['front','أمام'],['side','جانب'],['above','أعلى'],['diagonal','مائل'],['base','الزاوية الأصلية'],['in','+'],['out','−']])}</div>
  ${axes.map(([key,t,min,max])=>`<label>${t} ${['range','number'].map(type=>`<input aria-label="${t}" data-axis="${key}" dir="ltr" type="${type}" min="${min}" max="${max}" step=".01">`).join('')}</label>`).join('')}
  <div class="vrow">${button('hold','تثبيت مؤقت')+button('recall','استدعاء')}</div>
  <div class="vrow vthumb"></div>
  ${save?`<details><summary>زواياي</summary><p class="view-help">حفظ خاص بك. اختر زاوية محفوظة لتحديثها أو تسميتها أو تفضيلها أو حذفها.</p><div class="vrow"><select aria-label="زواياي"></select>
  ${buttons([['last','آخر زاوية محفوظة'],['save','حفظ في زواياي'],['edit','تحديث'],['rename','تسمية'],['favorite','المفضّل'],['delete','حذف']])}</div></details>`:''}
  </div><footer><p role="status">جارٍ تجهيز المجسّم…</p>
  <div class="vrow">${apply?button('apply',label):''}${button('cancel','إلغاء')}</div></footer>`;
  document.body.append(box);box.showModal();
  const status=msg=>find('[role=status]').textContent=msg;
  const manage=()=>{
   if(!save)return;
   for(const key of ['edit','rename','favorite','delete'])find('[data-angle='+key+']').disabled=!find('select').value;
   find('[data-angle=last]').disabled=!rows.length
  };
  manage();
  const disable=b=>{valid=!b;if(apply)find('[data-angle=apply]').disabled=b};
  disable(true);
  const controller=new AbortController();
  box.onclose=()=>{controller.abort();pending?.abort();clearTimeout(timer);engine?.destroy();if(blobURL)URL.revokeObjectURL(blobURL);box.remove()};
  function sync(v){
   currentView=v;
   for(const n of box.querySelectorAll('[data-axis]'))if(document.activeElement!==n||n.type==='range')n.value=v[n.dataset.axis];
   disable(true);clearTimeout(timer);pending?.abort();find('.vthumb').replaceChildren();
   timer=setTimeout(async()=>{
    pending=new AbortController();
    const signal=pending.signal;
    try{
     status('جارٍ تجهيز المعاينة…');
     const blob=await request(source,'preview',{view:v,dark},signal);
     if(signal.aborted||!box.open)return;
     if(blobURL)URL.revokeObjectURL(blobURL);
     blobURL=URL.createObjectURL(blob);
     const thumbs=[...new Set([24,32,48,64,current])].map(size=>{
      const im=new Image(size,size);im.src=blobURL;im.alt=size+'px';return im
     });
     await Promise.all(thumbs.map(i=>i.decode()));if(signal.aborted||!box.open)return;
     find('.vthumb').replaceChildren(...thumbs);disable(false);status(apply&&!source.group&&!source.version?'تُطبّق على البطاقة. احفظ التصويت لإرسالها.':'المصغّرات بتأطير آمن. يُحفظ التكبير للعارض.')
    }catch(e){if(!signal.aborted){
      status(e.message);find('.vthumb').innerHTML=button('retry','إعادة المحاولة')
     }}
   },320)
  }
  function set(v){engine?.setViewState(v);if(engine)sync(v)}
  function list(data,id){
   rows=data.views;const select=find('select');
   select.replaceChildren(new Option('اختر زاوية',''),...rows.map(v=>new Option((v.favorite?'★ ':'')+v.name,v.id)));
   select.value=String(id||'');manage()
  }
  box.oninput=e=>{
   const input=e.target;if(!input.dataset.axis||!input.value||!input.validity.valid)return;
   const next={...currentView,[input.dataset.axis]:input.valueAsNumber};
   set(view(...axes.map(([k])=>next[k])))
  };
  box.onchange=e=>{
   if(e.target.tagName==='SELECT'){manage();if(e.target.value)set(rows.find(v=>v.id===+e.target.value).view)}
   if(e.target.dataset.axis)e.target.value=currentView[e.target.dataset.axis]
  };
  box.onclick=async e=>{
   const k=e.target.closest('button')?.dataset.angle;
   if(!k)return;
   if(k==='cancel'){box.close();return}
   if(!engine)return;
   const preset={front:[0,0],side:[90,0],above:[0,89],diagonal:[35,35],base:origin}[k];
   if(preset)return set(view(...preset));
   if(k==='retry')return sync(currentView);
   if(k==='hold'){held=currentView;status('ثُبّتت الزاوية مؤقتًا');return}
   if(k==='recall')return held?set(held):status('ثبّت زاوية أولًا');
   if(k==='last'&&rows.length){find('select').value=rows[0].id;manage();return set(rows[0].view)}
   if(k==='in'||k==='out')return set({...currentView,zoom:Math.min(2.7,Math.max(.48,currentView.zoom*(k==='in'?1.12:1/1.12)))});
   if(k==='apply'){if(valid){apply(currentView);box.close()}return}
   const row=rows.find(v=>v.id===+find('select').value);
   if(!row&&k!=='save')return status('اختر زاوية أولًا');
   const data=k==='save'?{}:{id:row.id};
   if(k==='save'||k==='rename'){
    data.name=prompt('اسم الزاوية',k==='rename'?row.name:'')?.trim();if(!data.name)return
   }
   if(k==='edit'||k==='save')data.view=currentView;
   if(k==='favorite')data.favorite=!row.favorite;
   if(k==='delete'&&!confirm('حذف الزاوية من زواياي؟'))return;
   const library=find('details');
   library.inert=true;
   try{
    const reply=await request(source,k==='delete'?'delete':'save',data,controller.signal);
    if(box.open){list(reply,reply.selected);status('تم تحديث زواياي')}
   }catch(error){if(box.open)status(error.message)}
   finally{library.inert=false}
  };
  try{
   const signal=controller.signal;
   const [response,saved]=await Promise.all([fetch(url,{signal}),save?request(source,'list',{},signal):null]);
   if(!response.ok)throw Error('ملف المجسّم غير متاح');
   let raw=await response.arrayBuffer();
   if(compressed)raw=decompress(new Uint8Array(raw));
   if(!box.open)return;
   if(saved)list(saved);
   const opts={azimuth:origin[0],elevation:origin[1],dark,onViewChange:sync};
   const colors=source.choice?.palette&&source.choice.palette!=='default'?source.choice.colors:null;
   let cv=find('canvas');
   try{
    const atlas=compressed?null:await embeddedPaint(raw,colors);
    if(!box.open)return;
    engine=wishViewer(cv,raw,{...opts,atlas,onError:()=>{disable(true);status('توقف العارض. أعد الفتح.')}})
   }catch{
    await load('engine3');await load('soft');if(!box.open)return;
    const replacement=document.createElement('canvas');cv.replaceWith(replacement);cv=replacement;
    const cpu=soft3D(cv,raw,{...opts,onCamera:c=>sync(from(c))});
    const parts=colors?cpu.parts.map(p=>({color:/chrome|metal/i.test(p.material)?null:colors[/second|edge|accent/i.test(p.material)?1:0]||colors[0]})):null;
    engine={destroy:cpu.destroy,getViewState:()=>from(cpu.getCamera()),setViewState:v=>cpu.set({camera:camera(v),dark,parts})}
   }
   set(start||rows.find(v=>v.favorite)?.view||base)
  }catch(e){if(box.open)status('تعذّر العرض. '+e.message)}
 }
 return {view,camera,from,open,request}
})();
