// One ephemeral map per editing session. A confirmed snapshot alone enters the draft.
const anglesByArt=new Map(),angleGrades=new Map();
function angleId(c){
 if(hasScene(c))return c.artworkId||revisionArt(c)?.identity||appData(c.appId).slug+'/native/naht/legacy'
}
const angleEligible=c=>boot.angleVoting&&!!angleId(c);
const angleKey=(id,v)=>JSON.stringify([id,v.azimuthDeg,v.elevationDeg]);
const directionLabel=v=>`<bdi>${v.azimuthDeg}° / ${v.elevationDeg}° · ×${v.zoom}</bdi>`;
function startAngles(){
 anglesByArt.clear();angleGrades.clear();rememberAngle()
}
function rememberAngle(){
 const v=draft.viewVote;
 if(!v)return;
 anglesByArt.set(v.artworkId,v);angleGrades.set(angleKey(v.artworkId,v.view),v.stars)
}
function switchAngle(c){
 rememberAngle();delete draft.viewVote;
 const id=angleId(c);
 if(id&&anglesByArt.has(id))draft.viewVote=anglesByArt.get(id)
}
function angleChange(){
 explicitPick=true;changed();preview();ratePanel()
}
function adjustAngle(stars=null){
 const c=selection,id=angleId(c);
 const apply=isOpen&&angleEligible(c)?view=>{
  if(selection!==c||route!=='vote')return;
  const value=angleGrades.get(angleKey(id,view))||null;
  draft.viewVote={schema:'insiyab.view-vote/1',confirmed:true,artworkId:id,view,stars:stars||value};
  rememberAngle();angleChange()
 }:null;
 openScene(c,null,apply,draft.viewVote?.view)
}
function rateAngle(n){
 const v=draft.viewVote;
 if(!isOpen||!angleEligible(selection))return;
 if(!v)return adjustAngle(n);
 if(!$('preview').querySelector('img[data-view]')?.naturalWidth)return adjustAngle(n);
 v.stars=v.stars===n?null:n;rememberAngle();angleChange()
}
function clearAngle(){
 if(!isOpen)return;
 const v=draft.viewVote;
 if(!v)return;
 anglesByArt.delete(v.artworkId);angleGrades.delete(angleKey(v.artworkId,v.view));
 delete draft.viewVote;angleChange()
}
function directionPanel(part){
 if(!part.directions?.length)return '';
 const key=ranking==='votes'?'popular':'highest';
 const rows=part.directions.map((g,i)=>[g,i]).sort(([a],[b])=>Number(b[key])-Number(a[key])||
   (ranking==='votes'?b.votes-a.votes:(b.avg||0)-(a.avg||0)));
 return `<section class="box section"><h2>اتجاهات نحت</h2>
 <p>يُرتّب كل رسم بصورة مستقلة. تُجمع اتجاهات تبعد حتى ١٠ درجات عن ممثلها. التكبير لا يغيّر الاتجاه.</p>
 ${rows.map(([r,i])=>`<article class="angle-result">${mark(r.choice,'width="72" height="72"',null,r.view)}
 <div><b>${designName(r.choice)} · ${directionLabel(r.view)}</b>
 ${r[key]?`<strong>${key==='popular'?'الأكثر اختيارًا':'الأعلى تقييمًا'}</strong>`:''}
 <p>${num(r.votes)} مؤيد · ${num(r.n)} مقيّم · ${meanLabel(r)} ★ ${r.eligible?'':' · دون النصاب'}</p></div>
 ${boot.admin&&locked&&boot.angleVoting&&angleId(part.approved||{})===r.source.artworkId?
 `<select id="angle-${i}" aria-label="اتجاه مقدّم">${r.members.map((v,j)=>`<option value="${j}">${v.azimuthDeg}° / ${v.elevationDeg}° ×${v.zoom}</option>`).join('')}</select>
 <button class="ghost" data-do="approveAngle" data-val="${i}">اعتماد الزاوية</button>`:''}</article>`).join('')}</section>`
}
async function approveAngle(i){
 const p=tally.apps[groupApp],r=p.directions[i],view=r.members[+$('angle-'+i).value];
 if(!confirm('اعتماد هذه الزاوية للتصميم المعتمد؟'))return;
 try{
  p.approvedView=(await api('direction/'+groupApp+'/',{view})).approvedView;
  renderResults(true);notify('اعتُمد الاتجاه')
 }catch(e){notify(e.message)}
}
