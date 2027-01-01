// Only revision pointers live in this tab. All artwork and choices come from boot/store.
const previewPrefix='insiyab-preview:'+boot.previewScope+':'+boot.userId+':';
const previewKey=previewPrefix+boot.id;
const explicitDrafts=new Map();
let personalPreviewActive=false,explicitPick=false;
try{
 for(const key of Object.keys(sessionStorage)){
  if(key.startsWith('insiyab-preview:')&&!key.startsWith(previewPrefix))sessionStorage.removeItem(key)
 }
 const state=JSON.parse(sessionStorage.getItem(previewKey)||'{}');
 personalPreviewActive=state?.active===true;
 if(isOpen)for(const {id} of eligibleApps){
  const row=store.get(id);
  if(row?.draft&&state?.revisions?.[id]===row.revision)explicitDrafts.set(id,row.revision)
 }
}catch{} // Memory-only operation if browser storage is unavailable.
function rememberPreview(){
 try{
  if(personalPreviewActive||explicitDrafts.size){
   sessionStorage.setItem(previewKey,JSON.stringify({active:personalPreviewActive,revisions:Object.fromEntries(explicitDrafts)}))
  }else sessionStorage.removeItem(previewKey)
 }catch{}
}
function personalChoice(id){
 const row=store.get(id);
 if(isOpen&&row?.draft&&explicitDrafts.get(id)===row.revision)return row.draft.choice;
 return row?.submitted?.choice
}
function trackChoice(row,explicit){
 if(explicit&&row.draft)explicitDrafts.set(row.appId,row.revision);
 else explicitDrafts.delete(row.appId);
 rememberPreview()
}
function personalTab(){
 return `<div class="personalSlot"><button type="button" class="familyBtn personalTab" data-do="personalPreview"
 aria-pressed="${personalPreviewActive}" title="معاينة رموزك فقط" aria-description="معاينة رموزك فقط">
 <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><path d="m14 18 2.5 2.5 5-6"/></svg>
 <span>اختياراتي فقط</span></button></div>`
}
function neutralMark(id){
 const source=boot.previewSources[id]||{};
 const url=(prefs.dark&&source.dark)||source.url;
 const fit=Math.min(1,(source.size||1.15)*.71)*100;
 return `<img class="familyIcon neutralIcon" style="--fit:${fit}%" draggable="false" alt="" src="${E(url||'/static/app/neutral.svg')}">`
}
// A deleted or inaccessible upload must not reveal an unrelated participating style.
main.addEventListener('error',event=>{
 const image=event.target;
 if(image.matches?.('img.neutralIcon')&&!image.src.endsWith('/static/app/neutral.svg')){
  image.src='/static/app/neutral.svg'
 }
},true);
window.addEventListener('pageshow',event=>{if(event.persisted)location.reload()});
