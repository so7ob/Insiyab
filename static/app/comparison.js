// Comparison is a view of this account's submitted choice. Never enter the editor
// or construct a new vote. The selected launcher family defines "original".
function comparisonButton(){
 return `<button type="button" class="compareButton" data-do="compareMode" aria-pressed="false" aria-label="مقارنة الرموز" title="اضغط هنا ثم اختر تطبيقًا، أو اضغط Ctrl وانقر على رمزه">
 <svg width="18" height="18" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2v20M9 5H5a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h4M15 5h4a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-4"/><path d="M6 8h3v8H6z" fill="currentColor" stroke="none"/></svg>
 <span>مقارنة</span><kbd dir="ltr">Ctrl</kbd></button>`
}
function armComparison(on){
 const btn=main.querySelector('[data-do=compareMode]');
 if(!btn)return;
 btn.setAttribute('aria-pressed',String(on));
 btn.querySelector('span').textContent=on?'إلغاء':'مقارنة';
 if(on)notify('اختر أي تطبيق لمقارنة رمزه باختيارك المحفوظ');
 else $('toast').hidden=true;
}
function compareIcon(id){
 if(route!=='home'||!eligibleApps.some(a=>a.id===id))return;
 armComparison(false);
 const choice=saved(id)?.choice;
 // A runoff has no family selector. Use the chosen finalist's family,
 // falling back to the family of the first candidate before voting.
 const style=runoff?(choice||boot.shortlist[id][0]).style:prefs.theme;
 const base=original(id,style);
 const same=choice&&!saved(id)?.viewVote&&choice.artworkId===base.artworkId&&choice.style===base.style&&choice.idea===base.idea&&choice.variant===base.variant
     &&(choice.palette==='default'||choice.colors.join()===base.colors.join());
 const side=(c,primary)=>{
  const label=primary?'الرمز الأصلي':'اختياري المحفوظ';
  // An uploaded image can have its own pixels and no recolouring map.
  // In that case the editor's default swatches are not its actual colours.
  const a=appData(id);
  const raw=c&&c.palette==='default'&&(c.ref?
     (a.customApp||a.customImages?.includes(c.style))&&!a.repaint?.[sourceKey(a,c.style)]:
     !!extraFor(id,c.idea,c.variant,c.style));
  const content=c?`<div class="cmpStage">${mark(c,'',null,primary?null:saved(id)?.viewVote?.view)}</div>
   <div class="cmpCaption"><b>${styleNames[c.style]}</b><span>${designName(c)}</span>
   <div class="cmpPalette">${raw?'':swatch(c.colors)}<span>${raw?'ألوان الصورة الأصلية':palName(c)}</span></div></div>`:
   `<div class="cmpStage cmpEmpty"><span>${unfinished(id)?'لديك مسودة فقط':'لم تحفظ اختيارًا بعد'}</span></div>
   <div class="cmpCaption"><span>${locked?'أُغلقت الجولة':isOpen?'سيظهر هنا اختيارك بعد حفظه':'معاينة قبل التصويت'}</span></div>`;
  return `<section class="${primary?'cmpOriginal':'cmpSelected'}" aria-label="${label}"><h3>${label}</h3>${content}</section>`
 };
 show('comparison','مقارنة الرموز · '+app(id),
    `<p class="center">تستخدم المقارنة آخر تصويت محفوظ في هذه الجولة.</p><div class="iconComparison" data-size="large">${side(base,true)}${side(choice,false)}</div>
    <div class="cmpFooter"><div role="group" aria-label="حجم المعاينة" class="sizes">
    <button data-do="cmpSize" data-val="large" aria-pressed="true">مكبّر</button>
    <button data-do="cmpSize" data-val="72" aria-pressed="false">٧٢ بكسل</button>
    <button data-do="cmpSize" data-val="32" aria-pressed="false">٣٢ بكسل</button></div>
    ${same?'<p>اختيارك يطابق الأصل</p>':''}</div>`, 'cmpDialog');
 paint(modal)
}
function resizeComparison(btn){
 if(dialog!=='comparison')return;
 modal.querySelector('.iconComparison').dataset.size=btn.dataset.val;
 for(const item of query('[data-do=cmpSize]',modal))item.setAttribute('aria-pressed',String(item===btn))
}
document.addEventListener('keydown',e=>{
 if(route!=='home'||modal.open||e.isComposing)return;
 if(e.key==='Escape'){armComparison(false);return}
 const tile=e.target.closest('#launchGrid .app[data-do=app]');
 if(tile&&(e.ctrlKey||e.metaKey)&&e.key==='Enter'){
  e.preventDefault();if(!e.repeat)compareIcon(+tile.dataset.index)
 }
});

function orderButton(){
 const label=prefs.legacyOrder?'استعادة الترتيب الموحّد':'استخدام الترتيب القديم';
 return `<button type="button" class="orderButton" data-do="oldOrder" aria-label="${label}" title="${label}" aria-pressed="${prefs.legacyOrder}">
 <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="M4 6h10M4 12h7M4 18h4M18 4v16m-4-4 4 4 4-4"/></svg></button>`
}
