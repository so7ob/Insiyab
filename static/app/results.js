function scoresInline(r){
 const {scores}=describe(r);
 return fields.map(f=>`<span>${dims[f]} <b>${!applicable(r.choice).includes(f)?'لا ينطبق':scores[f]?num(scores[f]):'لم يُقيّم'}</b>${scores[f]?star:''}</span>`).join('')+(r.viewVote?`<span>زاوية المجسّم ${directionLabel(r.viewVote.view)} · ${r.viewVote.stars||'لم تُقيّم'} ★</span>`:'')
}
function ratingName(f,k,aid){
 if(f==='icon'&&k.includes('/')){
  const a=appData(aid);
  for(const [s,sheet] of Object.entries(a.sheets||{})){
   const slot=keys(sheet).find(n=>sheet[n].id===k);
   if(!slot)continue;
   const [i,v]=slot.split('-').map(Number);
   const title=slot==='native'?a.native[s][2]:a.ideas[i-1][2+v][0];
   return title+' · '+styleNames[s]+' · '+E(k.split('/').at(-1))
  }
  return E(k)
 }
 if(k.startsWith('ref-')&&visibleStyles.includes(k.slice(4)))return nativeSlot(aid,k.slice(4))[2]+' · '+styleNames[k.slice(4)];
 if(f==='style'&&Object.hasOwn(styles,k))return styles[k][0];
 if(f==='idea'&&/^idea-([0-9]+)$/.test(k))return appData(aid).ideas[+k.slice(5)-1][0];
 if(f==='icon'&&/^(mark)-([0-9]+)-[0-9]+$/.test(k)){
  const [kind,id,v]=k.split('-');
  return designName({appId:aid,idea:+id,variant:+v})
 }
 if(f==='palette'&&/^hex-#[0-9A-F]{6}(,#[0-9A-F]{6}){0,5}$/.test(k))return k.slice(4).split(',').join(' · ');
 return k
}
function scoreList(r){
 const final=tags(r.choice);
 return fields.flatMap(f=>Object.entries(r.ratings[f]).map(([key,stars])=>({field:f,category:dims[f],key,name:ratingName(f,key,r.appId),stars,selected:final[f]===key})))
}
function extraStars(r){
 const extra=scoreList(r).filter(x=>!x.selected);
 if(!extra.length)return '';
 return `<details class="otherVotes"><summary>تقييمات البدائل (${num(extra.length)})</summary>${extra.map(x=>`<div class="row between"><b>${x.category}</b><span dir="auto">${E(x.name)}</span><span>${num(x.stars)} ${star}</span></div>`).join('')}</details>`
}


let groupApp=0,tally=null,ranking='votes',winnerMode='avg';
const selectedRows=(rows,by=ranking)=>rows.filter(r=>by==='votes'?r.votes>0:r.eligible)
 .sort((a,b)=>b[by]-a[by]||b.n-a.n);
function leaders(rows,by=ranking){
 const chosen=selectedRows(rows,by);
 return chosen.filter(r=>r[by]===chosen[0][by])
}
const meanLabel=r=>r.avg?num(r.avg.toFixed(2)):'—';
function badge(r){
 return `<span class="scorePill">${meanLabel(r)} <i>★</i></span><small>${num(r.n)} تقييم · ${num(r.votes)} اختيار</small>`
}
function infoLine(c){
 return `<span>${ideaName(c)} · ${styleNames[c.style]}</span>${swatch(c.colors)}`
}
const fileBar=scope=>`<div class="fileBar">${['xlsx','csv','json'].map(t=>`<a class="ghost" href="${endpoint}export/${scope}/${t}/">${t==='xlsx'?'Excel':t.toUpperCase()}</a>`).join('')}</div>`;
function summary(){
 header('mine');resumeButton();
 const list=eligibleApps.filter(a=>unfinished(a.id)||saved(a.id));
 main.innerHTML=`<div class="wrap report"><div class="reportHead"><div><h1>تقييماتي</h1>
 <p>حفظت ${num(mine().length)} من ${num(totalApps)} بطاقة · المسودات خاصة بك حتى تضغط حفظ.</p></div>${boot.admin&&mine().length?fileBar('mine'):''}</div>
 ${list.length?`<div class="mineGrid">${list.map(({id})=>{
 const d=unfinished(id),r=d?card(id,d):saved(id);
 return `<article class="box myCard"><div class="pairTitle">${mark(r.choice,'',null,r.viewVote?.view)}<div><h3>${app(id)}</h3><small>${d?saved(id)?'تعديل غير مقدّم':'مسودة':'محفوظ'} · ${fmt(store.get(id).modified)}</small><p>${designName(r.choice)} · ${styleNames[r.choice.style]}</p></div></div>
 <div class="miniStars">${scoresInline(r)}</div><div class="pairBtns"><button class="ghost" data-do="app" data-index="${id}">${locked?'عرض':d?'متابعة':'تعديل'}</button>${saved(id)?`<button class="text" data-do="entry" data-val="${id}">البطاقة المحفوظة</button>`:''}</div></article>`
 }).join('')}</div>`:'<div class="box empty"><h2>لم تبدأ التقييم بعد</h2><button class="primary" data-do="home">اختيار تطبيق</button></div>'}</div>`;
 paint(main)
}
function showRecord(id){
 const r=saved(id);
 show('entry',app(id),`<div class="detailVote">${mark(r.choice,'',null,r.viewVote?.view)}<h3>${designName(r.choice)}</h3>${infoLine(r.choice)}
 <div class="miniStars">${scoresInline(r)}</div><p>${E(r.note)}</p>${extraStars(r)}${boot.admin?`<a class="ghost" href="${endpoint}export/mine/json/?app=${id}">حفظ ملف النتيجة</a>`:''}</div>`);
 paint(modal)
}
async function loadResults(view){
 header(view);resumeButton();
 if(!boot.canSee){
  main.innerHTML=`<div class="wrap report"><div class="box empty">${ui('chart')}<h2>${boot.visibility==='after'?'تظهر النتائج بعد إغلاق الجولة':'النتائج متاحة للمشرفين فقط'}</h2><p>يمكنك مراجعة بطاقاتك من «تقييماتي».</p><button class="ghost" data-do="summary">تقييماتي</button></div></div>`;
  return false;
 }
 main.innerHTML='<div class="empty">جارٍ تجميع النتائج…</div>';
 try{tally=await api('results/');return route===view}
 catch(e){if(route===view)main.innerHTML=`<div class="empty">${E(e.message)}<button class="ghost" data-do="refresh">إعادة المحاولة</button></div>`;return false}
}
async function results(){if(await loadResults('results'))renderResults()}
function appSelect(){
 return `<select id="groupId" aria-label="نتائج التطبيق"><option value="0">نظرة عامة</option>${eligibleApps.map(a=>`<option value="${a.id}" ${groupApp===a.id?'selected':''}>${a.full} (${num(tally.apps[a.id].count)})</option>`).join('')}</select>`
}
const sorting=()=>`<div class="switch ranks">${[['votes','الأكثر اختيارًا'],['avg','الأعلى تقييمًا']].map(([k,t])=>`<button data-do="sort" data-val="${k}" aria-pressed="${ranking===k}">${t}</button>`).join('')}</div>`;
function renderResults(keep=false){
 const y=scrollY,rr=tally,byApp=rr.apps[groupApp];
 const metric=[['المشاركون',rr.users],['بطاقات محفوظة',rr.count],['أكملوا حفظ البطاقات',rr.complete],['تطبيقات مؤهلة بالنجوم من '+num(keys(rr.apps).length),rr.eligibleApps]];
 main.innerHTML=`<div class="wrap report"><div class="reportHead"><div><h1>نتائج التصويت</h1><p>${E(boot.title)} · الحد الأدنى لترتيب النجوم ${num(rr.minimum)}</p></div>
 <div class="reportActions"><button class="ghost" data-do="refresh">تحديث</button>${boot.admin&&isOpen&&!runoff?'<button class="ghost" data-do="import">استيراد سابق</button>':''}
 ${boot.admin?fileBar('all'):''}<button class="primary" data-do="winners">شاشة الفائزين</button></div></div>
 <div class="metrics">${metric.map(([label,n])=>`<div class="box"><b>${num(n)}</b><span>${label}</span></div>`).join('')}</div>
 <div id="breakdown" class="reportHead"><div class="reportActions">${appSelect()}${groupApp?'<button class="text" data-do="allStyles">كل التطبيقات</button>':''}</div>${sorting()}</div>
 ${byApp?appReport(byApp):roundReport(rr)}
 <details class="rule box"><summary>كيف تُحسب النتائج؟</summary><p>لكل مشارك بطاقة واحدة لكل تطبيق في هذه الجولة. كل اختيار نهائي يُحتسب مرة، وتدخل نجوم البدائل في بندها أيضًا. تبقى الدرجة غير المحدّدة خارج المتوسط.</p>
 <p>تُرتّب التركيبة الكاملة بمتوسط البنود المنطبقة (ثلاثة لأيقونة النمط المستقلة وأربعة للبدائل) للبطاقات المكتملة الدرجات التي اختارتها. تدخل في عدد الاختيارات حتى إن ترك المشارك بعض البنود بلا نجوم. عند ترتيب الأنماط إجمالًا، نحسب متوسط كل مشارك للنمط عبر التطبيقات ثم متوسط المشاركين بالتساوي. ينطبق النصاب على ترتيب النجوم. يظل التعادل ظاهرًا.</p></details></div>`;
 paint(main);if(keep)scrollTo(0,y)
}
function ranked(items,f,aid=0){
 const sorted=selectedRows(items),top=leaders(items),none=ranking==='avg'?'لم يكتمل نصاب النجوم.':'لا اختيارات بعد.';
 if(!sorted.length)return `<p class="noData">${none}</p>`;
 return `<div class="rankList">${sorted.map((r,i)=>{
 let c=r.choice,label=f==='combos'?designName(c):ratingName(f,r.key,aid),picture='';
 if(f==='style')c=original(aid||referenceApp,r.key);
 if(f==='palette')picture=swatch(r.key.slice(4).split(','));
 else if(c&&f!=='idea')picture=mark(c);
 const first=top.includes(r),tie=first&&top.length>1;
 return `<div class="rankItem ${first?'first':''}"><b class="rankNum">${num(sorted.findIndex(x=>x[ranking]===r[ranking])+1)}</b>${picture}<div class="rankName"><b dir="auto">${label}</b>${tie?'<em>تعادل</em>':''}${f==='combos'?infoLine(c):''}</div>
 <div class="stat">${badge(r)}</div>${f==='combos'?`<button class="text" data-do="inspectChoice" data-val="${r.key}">معاينة</button>`:''}</div>`
 }).join('')}</div>`
}
function roundReport(rr){
 return `<div class="reportGrid"><div class="box section"><h2>ترتيب الأنماط</h2><p>عدد الاختيارات عبر التطبيقات ومتوسط نجوم المشاركين.</p>${ranked(rr.styles,'style')}</div>
 <div class="box section"><h2>توزيع النجوم</h2><div class="distribution"><div></div>${[1,2,3,4,5].map(i=>`<b>${num(i)} ★</b>`).join('')}
 ${fields.map(f=>`<span>${dims[f]}</span>${rr.hist[f].map(x=>`<span style="background:color-mix(in srgb,var(--accent) ${Math.round(32*x/Math.max(...rr.hist[f],1))}%,transparent)">${num(x)}</span>`).join('')}`).join('')}</div>
 <h2>أقل التطبيقات مشاركة</h2>${[...eligibleApps].sort((a,b)=>rr.apps[a.id].count-rr.apps[b.id].count).slice(0,6).map(a=>`<button class="participate" data-do="rankApp" data-val="${a.id}">${a.full}<progress value="${rr.apps[a.id].count}" max="${Math.max(1,rr.users)}"></progress>${num(rr.apps[a.id].count)}</button>`).join('')}</div></div>
 <section class="box section"><h2>النتائج حسب التطبيق</h2><div class="rankApps">${eligibleApps.map(a=>`<button data-do="rankApp" data-val="${a.id}">${mark(original(a.id,prefs.theme),'data-thumb')}<b>${a.ar}</b><small>${num(rr.apps[a.id].count)}</small></button>`).join('')}</div></section>`
}
function appReport(part){
 return `<section class="box section"><h2>${app(groupApp)} · التصاميم المختارة</h2><p>${num(part.count)} بطاقة · يتم ترتيب كل تصميم بألوانه ونمطه كما اختاره المشاركون.</p>
 ${part.approved?`<div class="approvedLine">${mark(part.approved,'',null,part.approvedView)} ${part.approvedView?'معاينة مركّبة بالزاوية المعتمدة · ':''}معتمد · ${designName(part.approved)} · ${styleNames[part.approved.style]}</div>`:''}
 ${boot.admin&&locked?'<p>يمكنك اعتماد تصميم من زر «معاينة».</p>':''}${ranked(part.combos,'combos',groupApp)}</section>
 ${directionPanel(part)}
 <div class="reportGrid">${fields.map(f=>`<section class="box section"><h2>${dims[f]}</h2>${ranked(part[f],f,groupApp)}</section>`).join('')}</div>
 ${boot.staff?`<section class="box section"><h2>ملاحظات المشاركين · ${num(part.notes.length)}</h2>${part.notes.map(n=>`<div class="comment"><b>${E(n.name)} · ${fmt(n.at)}</b><p>${E(n.note)}</p></div>`).join('')}</section>`:''}`
}
function inspectChoice(k){
 const p=tally.apps[groupApp],r=p.combos.find(t=>+t.key===k),c=r.choice;
 show('inspect',app(groupApp),`<div class="detailVote">${mark(c)}<h3>${designName(c)}</h3>${infoLine(c)}<bdi>${c.colors.join(' · ')}</bdi><div>${badge(r)}</div>
 ${boot.admin&&locked?`<button class="primary" data-do="approve" data-val="${k}">${p.approved?'تحديث الاعتماد':'اعتماد هذا التصميم'}</button>`:''}</div>`);paint(modal)
}
async function approve(k){
 const p=tally.apps[groupApp],choice=p.combos.find(t=>+t.key===k).choice;
 if(p.approved&&!confirm('استبدال التصميم المعتمد لهذا التطبيق؟'))return;
 try{await api('approve/'+groupApp+'/',{choice});if(angleId(p.approved||{})!==angleId(choice))p.approvedView=null;p.approved=choice;hide();renderResults(true);notify('اعتمدت الإدارة هذا التصميم.')}catch(e){notify(e.message)}
}
async function loadFiles(files){
 const fd=new FormData();for(const f of files)fd.append('files',f);
 try{const r=await api('import/',fd);await results();notify(r.message)}catch(e){notify(e.message)}
}
const winnerModes={avg:'الأعلى تقييمًا',votes:'الأكثر اختيارًا',mine:'اختياراتي',approved:'المعتمدة من الإدارة'};
async function winners(){if(await loadResults('winners'))renderWinners()}
function winning(id){
 const p=tally.apps[id];
 if(winnerMode==='mine')return [saved(id)?.choice].filter(Boolean);
 if(winnerMode==='approved')return [p.approved].filter(Boolean);
 return leaders(p.combos,winnerMode).map(r=>r.choice)
}
function winnerView(id){
 return winnerMode==='mine'?saved(id)?.viewVote?.view:winnerMode==='approved'?tally.apps[id]?.approvedView:null
}
function winnerReason(id){
 const part=tally.apps[id];
 if(winnerMode==='mine')return 'لم تحفظ تصويتًا لهذا التطبيق.';
 if(winnerMode==='approved')return 'لم تعتمد الإدارة تصميمًا لهذا التطبيق بعد.';
 if(!part.count)return 'لا توجد بطاقات محفوظة لهذا التطبيق.';
 return 'لم يبلغ أي تصميم نصاب النجوم. الحد الأدنى للتركيبة نفسها هو '+num(tally.minimum)+' من البطاقات مكتملة الدرجات.'
}
function winnerSummary(){
 if(winnerMode==='mine')return 'تظهر اختياراتك المحفوظة فقط. المسودات خاصة بك.';
 if(winnerMode==='approved')return Object.values(tally.apps).some(p=>p.approved)?
  'تظهر التصاميم المعتمدة فقط.':'لم تعتمد الإدارة أي تصميم بعد.';
 if(!tally.count)return 'لا توجد بطاقات محفوظة في الجولة حتى الآن.';
 if(winnerMode==='votes')return 'الترتيب بعدد الاختيارات حتى دون نجوم. يتعادل أصحاب العدد نفسه.';
 if(!Object.values(tally.apps).some(p=>p.combos.some(c=>c.eligible)))
  return 'لم تبلغ أي تركيبة نصاب النجوم. الحد الأدنى للتركيبة نفسها هو '+num(tally.minimum)+' من البطاقات مكتملة الدرجات. يمكنك عرض «الأكثر اختيارًا».';
 return 'الترتيب بمتوسط النجوم للتركيبات التي بلغت النصاب. يتعادل أصحاب المتوسط نفسه.'
}
function renderWinners(){
 header('winners');
 main.innerHTML=`<div class="launch winLaunch"><div class="winHead"><div class="switch">${keys(winnerModes).map(k=>`<button data-do="winnerMode" data-val="${k}" aria-pressed="${winnerMode===k}">${winnerModes[k]}</button>`).join('')}</div>
 <p role="status"><strong>${winnerModes[winnerMode]}</strong> · ${winnerSummary()}</p>
 <p>اضغط على التطبيق لمراجعة النتيجة. الدائرة المتقطعة تعني عدم وجود نتيجة${winnerMode==='avg'?' مستوفية للنصاب':''}.</p></div>
 <div class="apps ${prefs.tiles?'boxed':'bare'}" id="launchGrid">${eligibleApps.map(a=>{
 const list=winning(a.id),c=list[0],old=c&&engine(c.style)==='classic',fit=c?.ref?(a.size[c.style]||1.15)*72:82;
 return `<button class="app" data-do="winnerInfo" data-val="${a.id}"><span class="tile${old?' intrinsic':''}">${c?mark(c,'class="familyIcon" style="--fit:'+(old?100:fit)+'%"',null,winnerView(a.id)):'<span class="winNone"></span>'}${list.length>1?`<small class="tieNote">تعادل ${num(list.length)}</small>`:''}</span><span class="appLabel">${a.ar}</span></button>`
 }).join('')}</div></div>`;
 paint(main)
}
function winnerInfo(id){
 const list=winning(id);
 show('winner',app(id),`<p>${list.length>1?'تعادل · '+winnerModes[winnerMode]:winnerModes[winnerMode]}</p>${list.map(c=>`<div class="detailVote">${mark(c,'',null,winnerView(id))}<h3>${designName(c)}</h3>${infoLine(c)}</div>`).join('')||'<p>'+winnerReason(id)+'</p>'}
 <button class="primary wide" data-do="rankApp" data-val="${id}">تفاصيل نتائج التطبيق</button>`);paint(modal)
}

