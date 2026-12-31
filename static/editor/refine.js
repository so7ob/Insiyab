async function importLocal(f){
 if(!f||busy)return;
 try{
  if(f.size>262144||!/\.svg$/i.test(f.name))throw Error('اختر ملف SVG لا يتعدّى ٢٥٦ كيلوبايت.');
  const clean=cleanImport(await f.text());
  if(busy)return;
  if(isDrawing())finishDrawing(true);
  if(!await enter(app,'import','user',null,clean))return;
  if(!customSVG||!vLayers().length||!committed)throw Error('تعذّر تجهيز طبقات قابلة للتحرير من هذا الملف.');
  docTitle=f.name.replace(/\.svg$/i,'').slice(0,55);
  renderTop();toast('فُتح الملف · '+vLayers().length+' '+(vLayers().length>=3&&vLayers().length<=10?'طبقات':'طبقة')+' · احفظه باسم للاحتفاظ بنسخة في رموزي.')
 }catch(e){
  modal.close();
  pop('تعذّر فتح ملف SVG',`<p>${esc(e.message)}</p><p class="tiny">يمكنك فتح الرسومات المتجهة ذات المسارات والأشكال والتدرجات الداخلية. لم يتغير الملف على جهازك.</p><div class="modactions">${B('file','اختيار ملف آخر','FolderOpen','prime')+B('close','إغلاق','','outlined')}</div>`,'small')
 }
}
document.addEventListener('dragover',e=>{
 if(!e.dataTransfer?.types.includes('Files'))return;
 e.preventDefault();e.dataTransfer.dropEffect='copy';desk.classList.add('dropping')
});
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)desk.classList.remove('dropping')});
document.addEventListener('drop',e=>{
 desk.classList.remove('dropping');if(!e.dataTransfer?.types.includes('Files'))return;
 e.preventDefault();importLocal(e.dataTransfer.files[0])
},true);
document.addEventListener('paste',e=>{
 if(e.target.closest('input,textarea,[contenteditable]')||modal.open||busy)return;
 const data=e.clipboardData;
 const svg=Array.from(data.files).find(t=>t.name.toLowerCase().endsWith('.svg')),s=svg?'':(data.getData('image/svg+xml')||data.getData('text/plain')).trim();
 if(svg||/^(?:<\?xml[^?]*\?>\s*)?<svg[\s>]/i.test(s)){
  e.preventDefault();importLocal(svg||new File([s],'رسم ملصق.svg',{type:'image/svg+xml'}))
 }
});
let rightClickSpot=null;
desk.addEventListener('contextmenu',e=>{
 if(mode3||tool!=='node'||!pathCtl)return;
 const item=e.target.closest('[data-pathedit][data-idx]');if(!item)return;
 e.preventDefault();
 const edge=item.dataset.pathedit==='edge',idx=Number(item.dataset.idx);
 rightClickSpot={x:e.clientX,y:e.clientY,idx};
 pathCtl.select(idx);
 const go=(k,n,i)=>B(k,n,i,'');
 const common=go('nodeAct:straight','مقطع مستقيم','Minus')+go('nodeAct:curve','مقطع منحني','Spline');
 const content=edge?go('nodeAct:insertHere','إضافة نقطة هنا','Plus')+go('nodeAct:insertMid','نقطة في المنتصف','BetweenHorizontalStart')+common+go('mode:bend','ثني المقطع','Spline'):go('corner','زاوية حادة','Diamond')+go('smooth','منحنى ناعم','Spline')+go('nodeAct:symmetric','مقابض متناظرة','GitFork')+go('removeNode','حذف النقطة','Trash2');
 popup({getBoundingClientRect:()=>({left:e.clientX-87,width:180,top:e.clientY,bottom:e.clientY})},content)
});
document.addEventListener('keydown',e=>{
 if(e.code==='Space'&&!modal.open&&!mode3&&!isDrawing()&&!e.target.closest('input,textarea,select,[contenteditable]')){
  e.preventDefault();panKey=true;desk.classList.add('panning')
 }
});
function panStop(){panKey=false;desk.classList.remove('panning')}
window.addEventListener('blur',panStop);
document.addEventListener('keyup',e=>{if(e.code==='Space')panStop()});
desk.addEventListener('pointerdown',e=>{
 if(mode3||(!panKey&&e.button!==1)||e.target.closest('button')||isDrawing()||drag)return;
 e.preventDefault();e.stopImmediatePropagation();drag={action:'pan',id:e.pointerId,x:e.clientX,y:e.clientY,dx,dy};
 desk.setPointerCapture(e.pointerId)
},true);
