const $=id=>document.getElementById(id),Q=(s,p=document)=>p.querySelector(s),A=(s,p=document)=>Array.from(p.querySelectorAll(s));
const boot=JSON.parse($('editorBoot').textContent),db=boot.apps,keys=Object.keys(db),styles=boot.styles,short=['sales','pos','crm','meeting-rooms','calendar','discuss','knowledge','kitchen-display'];
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),icon=n=>icons[n]||'',I=(go,n,title,cl='')=>`<button class="ic ${cl}" data-go="${go}" title="${esc(title)}" aria-label="${esc(title)}">${icon(n)}</button>`,
B=(go,txt,n='',cl='textbtn')=>`<button class="${cl}" data-go="${go}">${icon(n)}${esc(txt)}</button>`,
gap='<div class="spacer"></div>',sep='<span class="div"></span>',grp=(name,content,extra='')=>`<section class="group">${name?`<div class="spread"><h3>${name}</h3>${extra}</div>`:''}${content}</section>`,
round=n=>Math.round(n*100)/100,clamp=(x,a,b)=>Math.min(b,Math.max(x,a)),fmt=n=>round(Number(n)||0),uid=()=>('i'+Date.now().toString(36)+Math.random().toString(36).slice(2,7)),img=s=>'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(s),copy=x=>JSON.parse(JSON.stringify(x)),
swatches=['#ef5128','#ff845c','#fbb945','#ffe49c','#1ad3bb','#187a70','#31b9ee','#0967ba','#9a5081','#fa838f','#6745db','#443380','#112e4c','#617385','#171721','#ffffff'],
num=(id,label,v,min=-2048,max=2048,step=.1,u='')=>`<label class="field">${label?(label.startsWith('@')?icon(label.slice(1)):`<span>${label}</span>`):''}<input aria-label="${esc(id)}" data-f="${id}" type="number" step="${step}" min="${min}" max="${max}" value="${fmt(v)}">${u?`<i>${u}</i>`:''}</label>`,
range=(id,label,v,min,max,step=1,unit='')=>`<div class="range"><span>${label}</span><input dir="ltr" data-f="${id}" aria-label="${label}" type="range" step="${step}" min="${min}" max="${max}" value="${fmt(v)}" style="--p:${clamp((v-min)/(max-min),0,1)*100}%">${num(id,'',v,min,max,step,unit)}</div>`,
colorField=(id,v)=>`<label class="field colorfield"><input aria-label="اللون" data-f="${id}" type="color" value="${v}" style="--color:${v}"><input aria-label="رمز اللون" data-hex="${id}" type="text" value="${v.toUpperCase()}" maxlength="7" spellcheck="false"></label>`,
palette=(v,id='color')=>`<div class="palette">${swatches.map(c=>`<button title="${c}" aria-label="${c}" class="${c===v?'sel':''}" data-go="sw:${id}:${c}" style="--color:${c}"></button>`).join('')}</div>`,
switches=(opts,active,action)=>`<div class="segment">${opts.map(([id,t])=>B(action+':'+id,t,'',active===id?'on':'')).join('')}</div>`;
const ns='http://www.w3.org/2000/svg',art=$('art'),sel=$('selection'),desk=$('desk'),work=$('work'),board=$('board'),prop=$('props'),modal=$('modal');
let app='sales',style='v1',slot='n',mode3=false,pack,engine=null,model=null,selected='',tool='pointer',tab='props',aspect=true,snap=true,zoom=1,dx=0,dy=0,bg='white',sides='',drag=null,pathCtl=null,stopIndex=0,gradientKey='',historyBack=[],historyNext=[],committed='',busy=false,savetime,docTitle='',docId='',customSVG='',source='',mem={},copies={},recent={},dirty=false,software=false,manualSnap=null,previewFrame=0,nodeN=0,activeVector={},localOK=true;
const prefix='insiyab.editor.'+boot.user+'.',cache={};
function load(key,fallback){try{return JSON.parse(localStorage.getItem(prefix+key))??fallback}catch{return fallback}}
function store(key,value){try{localStorage.setItem(prefix+key,JSON.stringify(value))}catch{}}
let baseline='',tt;function toast(msg){clearTimeout(tt);$('toast').textContent=msg;$('toast').hidden=false;tt=setTimeout(()=>$('toast').hidden=true,2850)}
function pop(title,content,sz=''){hidePop();$('modtitle').textContent=title;$('content').innerHTML=content;modal.className=sz;if(!modal.open)modal.showModal();$('content').scrollTop=0}
function hidePop(){$('popup').hidden=true}
function popup(anchor,html){let p=$('popup');p.innerHTML=html;p.hidden=false;let a=anchor.getBoundingClientRect();p.style.left=clamp(a.left+a.width/2-p.offsetWidth/2,8,innerWidth-p.offsetWidth-8)+'px';p.style.top=(a.bottom+p.offsetHeight+8<innerHeight?a.bottom+6:Math.max(9,a.top-p.offsetHeight-7))+'px'}
function pane(which=''){sides=which;for(let s of ['right','left'])$(s).classList.toggle('open',which===s);$('shade').hidden=!which}
function boardBG(k){bg=k;board.className=k;$('bg').classList.toggle('on',k!=='white');if(mode3&&engine)renderModel();store('bg',k)}
function docName(){return docTitle|| (customSVG?'رمز مستورد':db[app].n)}
function designName(){
 if(customSVG)return 'ملف SVG';
 const [i,j]=slot.split('-');
 return slot==='n'?'أيقونة النمط':pack.ideas[i-1]?.s[j]||slot
}
function state(){return JSON.stringify({v:mode3?model:art.innerHTML})}
function changed(){
 if(busy)return;const next=state();if(next===committed)return;
 if(committed){historyBack.push(committed);if(historyBack.length>60)historyBack.shift()}
 historyNext=[];committed=next;afterChange()
}
function afterChange(){dirty=true;mark(false);clearTimeout(savetime);savetime=setTimeout(persist,420);histBtns();preview()}
function histBtns(){$('undo').disabled=!historyBack.length;$('redo').disabled=!historyNext.length}
function undo(fwd=false){const a=fwd?historyNext:historyBack,b=fwd?historyBack:historyNext;if(!a.length)return;b.push(committed);committed=a.pop();restore(committed);afterChange()}
function restore(raw){clearMany();rememberNode=null;const o=JSON.parse(raw);if(mode3){model=o.v;renderModel()}else{stopNodes();art.innerHTML=o.v;resolveSelected();if(isSale())syncLinks()}gradientKey='';stopIndex=0;refresh()}
function resizeScene(){
 let r=desk.getBoundingClientRect(),s=Math.max(110,Math.floor(Math.min(r.width-80,r.height-195,mode3?760:690)));
 if(innerWidth<640)s=Math.max(110,Math.min(r.width-38,r.height-175));if(innerWidth<=960&&innerHeight<=580)s=Math.max(90,Math.min(r.width-85,r.height-52));
 $('boardwrap').style.width=s*(mode3?1:zoom)+'px';$('boardwrap').style.transform=`translate(-50%,-50%) translate(${mode3?0:dx}px,${mode3?0:dy}px)`;
 $('zm').textContent=Math.round((mode3?model?.camera.zoom||1:zoom)*100)+'%';
 if(!mode3&&art.children.length){if(isDrawing())repaintDrawing();else selection()}
}
function resizeZoom(f){if(mode3){if(f===0)model.camera.zoom=1;else model.camera.zoom=clamp(model.camera.zoom*f,.48,2.7);renderModel();changed();properties()}else{if(!f){zoom=1;dx=dy=0}else zoom=clamp(zoom*f,.32,3.5)}resizeScene()}
function renderTop(){
 $('docName').textContent=docName();$('docName').title=docName();$('docStyle').innerHTML=esc(customSVG?'ملف SVG':styles[style])+icon('ChevronDown');
 for(const id of ['flat','three']){const on=(id==='three')===mode3;$(id).classList.toggle('on',on);$(id).setAttribute('aria-pressed',on)}
 $('filename').textContent=designName();$('format').textContent=mode3?(software?'GLB · CPU':'GLB · 3D'):raster?current.source.mime.slice(6).toUpperCase()+' · '+current.source.size.join(' × '):'SVG  ·  512 × 512';
 $('snap').hidden=mode3;$('snap').classList.toggle('on',snap);
 const list=short.filter(k=>db[k]);if(!list.includes(app)&&db[app])list.splice(7,1,app);
 $('quick').innerHTML=list.map(k=>`<button class="${k===app&&!customSVG?'on':''}" title="${esc(db[k].n)}" data-go="app:${k}"><img src="${esc(quickIcon(k))}" alt="${esc(db[k].n)}"></button>`).join('');
 $('styleChooser').innerHTML=`<button data-go="${'variants'}">${icon(mode3?'Box':'Shapes')}<span>${mode3?'مجسّمات نحت':customSVG?'تصفّح رموز المكتبة':'اختيار الفكرة والنمط'}</span>${icon('ChevronDown')}</button>`;
 histBtns()
}
// A library tile and its quick shortcut must describe the same source.
function quickIcon(k,as3=mode3){
 if(k===app&&as3===mode3&&!customSVG&&current.source?.url)return current.source.url;
 const entry=db[k],target=targetVector(k);
 const image=as3?entry.thumb:target.url||entry.icons[target.s];
 return image||entry.icon||'/static/app/neutral.svg'
}
function artURL(){return img(`<svg xmlns="${ns}" xmlns:xlink="http://www.w3.org/1999/xlink" width="512" height="512" viewBox="0 0 512 512">${art.innerHTML}</svg>`)}
function preview(){cancelAnimationFrame(previewFrame);previewFrame=requestAnimationFrame(()=>{
 if(busy)return;
 let url=mode3?engine?.snapshot():artURL(); if(!url)return;
 for(const i of A('#sizes img'))i.src=url;
})}
function refresh(){toolbar();layers();if(!mode3)selection();properties();preview()}
function flipTab(t){tab=t;prop.scrollTop=0;properties()}
function choose(k){
 if(!mode3&&multiUseGroup(k))return;clearMany();rememberNode=null;nodeSub='move';glassMode='all';
 if(mode3){selected=Number(k);if(tab==='scene')tab='material';}
 else{selected=k;currentPath=0;fillIndex=0;stopIndex=0;gradientKey='';if(tab!=='props')tab='props';if(tool==='node')tool='pointer';selection()}
 prop.scrollTop=0;toolbar();layers();properties()
}
