let nodeSub='move',pointPath=null,initialSelection=[],multiMode=false,panKey=false;
const subtools={move:['تحريك','MousePointer2','اسحب النقاط، واضغط Shift لتحديد أكثر من نقطة.'],add:['إضافة نقطة','Plus','انقر على حافة المسار لإدراج نقطة مع الحفاظ على الانحناء.'],remove:['حذف نقطة','Minus','انقر على نقطة لحذفها. يمكنك التراجع عن كل حذف.'],bend:['ثني','Spline','اسحب الخط بين نقطتين لتعديل الانحناء مباشرة.'],marquee:['إطار تحديد','BoxSelect','اسحب إطارًا حول النقاط ثم اختر «تحريك».']};
function pointMatrix(){return pointPath?.isConnected?work.getScreenCTM().inverse().multiply(pointPath.getScreenCTM()):mat()}
function primaryPoint(){
 const p=pathCtl?.getPoint();return p?new DOMPoint(p.x,p.y).matrixTransform(pointMatrix()):{x:0,y:0}
}
function nudgeActual(x,y){
 if(!pathCtl)return;
 const m=pointMatrix().inverse();if(Number.isFinite(m.a))pathCtl.nudge(x*m.a+y*m.c,x*m.b+y*m.d)
}
function rememberPoints(){if(pathCtl&&tool==='node')rememberNode={id:selected,idx:currentPath,points:pathCtl.selectedIndices}}
function syncPointPanel(){
 if(!pathCtl||tool!=='node')return;
 rememberPoints();
 const n=pathCtl.selectedIndices.length,p=primaryPoint(),count=pathCtl.count;
 if($('anchorCount'))$('anchorCount').textContent=n+' / '+count;
 if($('pointN'))$('pointN').textContent='النقطة '+(pathCtl.selected+1);
 for(let k of ['x','y']){const el=$('anchor'+k);if(el&&document.activeElement!==el)el.value=fmt(p[k])}
 if($('toggleClosed'))$('toggleClosed').textContent=pathCtl.closed?'فتح المسار':'إغلاق المسار';
 for(let e of A('[data-minpts]',prop))e.disabled=n<+e.dataset.minpts;
 if($('currentHint'))$('currentHint').textContent=nodeSub==='move'&&n>1?'تحريك '+n+' نقاط معًا':subtools[nodeSub][2];
}
function nodeAction(a){
 if(!pathCtl)return;
 if(a==='insertHere'){const c=rightClickSpot;if(!c||!pathCtl.insertHere(c.idx,c.x,c.y))toast('اختر موضعًا بين نقطتين');return}
 if(a==='link'){linkCorners=!linkCorners;pathCtl.linkRounds(linkCorners);properties();return}
 if(a==='all'){pathCtl.selectMany([...Array(pathCtl.count).keys()]);return}
 if(a==='prev'||a==='next'){pathCtl.select((pathCtl.selected+(a==='prev'?-1:1)+pathCtl.count)%pathCtl.count);return}
 if(a==='toggleClosed'&&glassLayer())return;
 if(!['insertMid','straight','curve','toggleClosed','symmetric','alignx','aligny','distributex','distributey','remove','corner','smooth'].includes(a))return;
 const ok=/^(align|distribute)/.test(a)?pathCtl[a.slice(0,-1)](a.slice(-1)):pathCtl[a]();
 if(!ok)return toast('حدّد نقطة أو مقطعًا مناسبًا للعملية');
 syncPointPanel()
}
function modeNode(m){
 if(mode3||!subtools[m])return;
 if(manyActive()){clearMany();layers()}
 if(tool!=='node'||!pathCtl){
  if(!layer()||layer().dataset.lock||layer().style.display==='none')return toast('حدّد طبقة ظاهرة وغير مقفلة من الرسم أولًا');
  nodeSub=m;tab='props';prop.scrollTop=0;nodeMode()
 }else{
  nodeSub=m;tab='props';pathCtl.mode(m);toolbar();properties();syncPointPanel()
 }
 if(tool==='node'&&m!=='move')pane()
}
function nodeInspector(l){
 const numPoint=k=>`<label class="field"><span>${k.toUpperCase()}</span><input type="number" id="anchor${k}" aria-label="إحداثي النقطة ${k}" step=".1" min="-4096" max="4096"></label>`;
 const btn=(k,t,n='',min=0)=>`<button data-go="nodeAct:${k}" class="textbtn" data-minpts="${min}">${icon(n)}${t}</button>`;
 const stopMark=glassLayer(l)||saleBar(l)?I('restoreShape','RotateCcw','استعادة هندسة هذه الطبقة فقط','sm'):'';
 const isR=glassLayer(l);
 const paths=pathsFor(l),select=paths.length>1?`<select id="pathSel">${paths.map((_,i)=>`<option value="${i}" ${i===currentPath?'selected':''}>المسار ${i+1}</option>`).join('')}</select>`+gap:'';
 return grp('تحرير المسار',select+`<div class="grid2 modeList">${Object.entries(subtools).filter(([k])=>k!=='move').map(([k,[t,i]])=>B('mode:'+k,t,i,'textbtn '+(k===nodeSub?'on':''))).join('')}</div>
 <p id="currentHint" class="miniHelp">${subtools[nodeSub][2]}</p><div class="spread"><div class="row">${I('nodeAct:prev','ChevronRight','النقطة السابقة','sm')}<b id="pointN"></b>${I('nodeAct:next','ChevronLeft','النقطة التالية','sm')}</div><span class="counter" id="anchorCount" dir="ltr"></span></div>
 <div class="grid2" dir="ltr">${numPoint('x')+numPoint('y')}</div>`+gap+
 `<div class="grid3 nodeKind">${btn('corner','حادة')+btn('smooth','ناعمة')+btn('symmetric','متناظرة')}</div>`+gap+
 `<button class="linkCorner wide ${linkCorners?'on':''}" data-go="nodeAct:link" aria-pressed="${linkCorners}">${icon(linkCorners?'Link2':'Unlink2')} تحريك طرفي الانحناء معًا ${icon(linkCorners?'Check':'')}</button>`,
 B('pointer','تم','Check','txt'))+
 (isR?grp('تحديد جزء من السهم',ribbonGroupHTML(),stopMark):saleBar(l)?grp('',B('restoreShape','استعادة شكل العمود','RotateCcw','outlined wide')):'')+
 grp('المقطع التالي',`<div class="grid2">${btn('straight','مستقيم','Minus')+btn('curve','منحنى','Spline')}</div>`+gap+B('nodeAct:insertMid','نقطة في منتصف المقطع','Plus','textbtn wide')+(!isR?gap+'<button data-go="nodeAct:toggleClosed" class="textbtn wide" id="toggleClosed"></button>':''))+
 grp('ترتيب النقاط',`<div class="grid2">${btn('aligny','صف أفقي','AlignCenterVertical',2)+btn('alignx','صف رأسي','AlignCenterHorizontal',2)+btn('distributex','توزيع أفقي','',3)+btn('distributey','توزيع رأسي','',3)}</div>`,B('nodeAct:all','تحديد الكل','','txt'))+
 `<div class="tip">استخدم Alt أثناء سحب نقطة لتحريكها منفردة. تحرّك الأسهم النقاط بكسلًا واحدًا، ومع Shift عشرة بكسلات.</div>`
}
prop.addEventListener('change',e=>{
 if(!['anchorx','anchory'].includes(e.target.id)||!pathCtl||!e.target.value)return;
 const p=primaryPoint(),x=e.target.id==='anchorx',v=clamp(Number(e.target.value),-4096,4096);
 if(Number.isFinite(v))nudgeActual(x?v-p.x:0,x?0:v-p.y)
});
function beginNodes(l,p,refs,overlay){
 pointPath=p;
 const initial=rememberNode?.id===selected&&rememberNode.idx===currentPath?rememberNode.points:null;
 const obj=editPathHandles(p,overlay,{mode:nodeSub,size:unit(),color:'#7150df',linkRounds:linkCorners,skipRoundStart:glassLayer(l),selectedIndices:initial,selected:glassLayer(l)?10:0,
 onChange:d=>{
  if(glassLayer(l))setLandmarks(l,d);else for(const n of refs)n.setAttribute('d',d);
  syncLinks();syncPointPanel();preview()
 },onSelect:()=>syncPointPanel(),onEnd:()=>{changed();layers();syncPointPanel()},onLimit:e=>toast(e==='endpoint'?'اختر موضعًا بين نقطتين':'يحتاج المسار إلى عدد أدنى من النقاط')});
 pathCtl=obj;syncPointPanel();return obj
}
function drawInspector(){
 return grp(({pen:'قلم المنحنيات',pencil:'رسم حر',line:'خط مستقيم'})[tool],`<p class="tiny">${tool==='pen'?'انقر لإنشاء زاوية، أو اضغط واسحب لإنشاء منحنى. انقر على أول نقطة لإغلاق المسار.':tool==='line'?'اسحب من بداية الخط إلى نهايته. اضغط Shift لتثبيت زاوية الميل.':'ارسم على اللوحة بالماوس أو باللمس. يتحوّل الرسم بعد رفع الإصبع إلى مسار قابل لتحرير النقاط.'}</p>`+gap+(tool==='pen'?B('penClose','إغلاق وتعبئة','Pentagon','textbtn wide')+gap+B('penEnd','إنهاء مفتوح','Check','outlined wide')+gap+B('undoDraw','إزالة آخر نقطة','Undo2','textbtn wide')+gap:'')+B('penCancel','إلغاء','X','textbtn wide'))
}
function vectorTools(){
 const tools=$('tools'),bar=$('contextbar'),n=tool==='node',sub=k=>'mode:'+k;
 const btn=(k,i,t,opt=false)=>I(k,i,t,(opt?'optional ':'')+(tool===k||n&&sub(nodeSub)===k?'on':''));
 tools.innerHTML=btn('pointer','MousePointer2','تحديد وتحريك (V)')+btn('mode:move','MousePointerClick','تحديد النقاط (A)')+
 B('mode:add','إضافة نقطة','Plus','addPoint '+(n&&nodeSub==='add'?'on':''))+btn('mode:remove','Minus','حذف نقطة بالنقر عليها')+btn('mode:bend','Spline','ثني مقطع بالسحب (B)')+btn('mode:marquee','BoxSelect','تحديد نقاط بإطار (M)',true)+sep+
 btn('pen','PenTool','قلم المنحنيات (P)')+btn('pencil','Pencil','رسم حر (N)')+btn('line','Slash','خط مستقيم (L)',true)+btn('shape','Shapes','الأشكال')+sep+btn('hand','Hand','تحريك اللوحة (H)')+
 I('moreDraw','Ellipsis','أدوات إضافية','moreDraw');
 const part=(k,t)=>B('piece:'+k,t,'','tinyGroup');
 if(n){
  bar.innerHTML=B('mode:move','تحريك','Move',nodeSub==='move'?'on':'')+btn('mode:marquee','BoxSelect','تحديد بإطار')+sep+I('nodeAct:insertMid','BetweenHorizontalStart','إدراج نقطة وسط المقطع')+I('corner','Diamond','تحويل إلى زاوية حادة')+I('smooth','Spline','تنعيم')+I('nodeAct:symmetric','GitFork','مقابض متناظرة')+I('removeNode','Trash2','حذف النقطة')+sep+B('pointer','تم','Check','on');return
 }
 if(isDrawing()){
  bar.innerHTML=(tool==='pen'?I('undoDraw','Undo2','إلغاء النقطة الأخيرة')+B('penEnd','مسار مفتوح','Check','on')+B('penClose','إغلاق وتعبئة','Pentagon','')+sep:'')+B('penCancel','إلغاء','X','');return
 }
 if(manyActive()){
  bar.innerHTML=B('multi:group','تجميع','Group','')+B('multi:ungroup','فك','Ungroup','')+sep+I('multi:duplicate','Copy','تكرار التحديد')+I('multi:delete','Trash2','حذف التحديد','danger')+I('multi:clear','X','إلغاء التحديد');return
 }
 bar.innerHTML=tool==='hand'?B('pointer','العودة للتحديد','MousePointer2',''):!layer()?B('shape','إضافة شكل','Plus',''):(glassLayer()?part('head','رأس السهم')+sep:'')+I('duplicate','Copy','تكرار الطبقة (Ctrl D)')+I('raise','BringToFront','تقديم')+I('lower','SendToBack','تأخير')+sep+I('flipx','FlipHorizontal2','عكس أفقي')+I('flipy','FlipVertical2','عكس عمودي')+sep+I('delete','Trash2','حذف الطبقة','danger')
}
function advancedCommand(k,x,el){
 if(mode3)return false;
 const l=layer();let result=true;
 switch(k){
 case 'mode':modeNode(x);break;
 case 'node':modeNode('move');break;
 case 'nodeAct':nodeAction(x);break;
 case 'corner':case 'smooth':case 'removeNode':nodeAction(k==='removeNode'?'remove':k);break;
 case 'multi':manyAction(x);break;
 case 'mtoggle':multiToggle(x);break;
 case 'manyMode':multiMode=!multiMode;layers();if(multiMode)toast('اختر الطبقات من القائمة لتحديدها معًا');break;
 case 'restoreShape':if(glassLayer(l))resetRibbonShape(l);if(saleBar(l))resetBar(l);break;
 case 'glassMode':glassMode=x;fillIndex=stopIndex=0;properties();break;
 case 'glassDefault':resetGlassPaint(l);break;
 case 'piece':ribbonSet(x);break;
 case 'freeBar':modeNode('move');break;
 case 'line':case 'pen':case 'pencil':clearMany();startDrawing(k);break;
 case 'penClose':finishDrawing(false,true);break;
 case 'penEnd':finishDrawing();break;
 case 'penCancel':finishDrawing(true);break;
 case 'undoDraw':undoDrawingPoint();break;
 case 'moreDraw':popup(el,B('mode:marquee','تحديد بإطار','BoxSelect','')+B('line','خط مستقيم','Slash','')+B('pencil','رسم حر','Pencil','')+B('hand','تحريك اللوحة','Hand','')+B('shape','الأشكال','Shapes',''));break;
 case 'shape':popup(el,[['rect','مستطيل','Square'],['ellipse','دائرة','Circle'],['triangle','مثلث','Triangle'],['star','نجمة','Star'],['diamond','مُعيّن','Diamond']].map(([id,n,i])=>B('add:'+id,n,i,'')).join('')+B('line','خط مستقيم','Slash',''));break;
 case 'duplicate':case 'delete':case 'raise':case 'lower':case 'flipx':case 'flipy':if(manyActive())manyAction(k);else result=false;break;
 default:result=false;
 }
 return result
}
