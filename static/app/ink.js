// Builds each proposal as a self-contained vector with an editable palette.
const graphicSVG=(()=>{
 const parts=new Map();
 const darken=(c,t)=>mix(c,'#12142b',t), light=(c,t)=>mix(c,'#FFFFFF',t);
 function mix(a,b,t){return '#'+[1,3,5].map(i=>Math.round(parseInt(a.slice(i,i+2),16)*(1-t)+parseInt(b.slice(i,i+2),16)*t).toString(16).padStart(2,'0')).join('')}
 function shape(name){
  if(parts.has(name))return parts.get(name);
  const s=document.createElementNS('http://www.w3.org/2000/svg','svg');
  s.setAttribute('viewBox','0 0 24 24');s.style.cssText='position:fixed;width:24px;height:24px;visibility:hidden;inset:0;pointer-events:none';
  s.innerHTML=glyphs[name].map(([n,attrs])=>'<'+n+' '+Object.entries(attrs).map(([k,v])=>k+'="'+v+'"').join(' ')+'/>').join('');
  document.body.append(s);let bb=s.getBBox();
  const e=[...s.children].map((c,i)=>{let box=c.getBBox(),d=c.getAttribute('d')||'';
    return {s:c.outerHTML,box,closed:['rect','circle','ellipse','polygon'].includes(c.localName)||/[zZ]/.test(d),area:box.width*box.height,i}
  }).sort((a,b)=>b.area-a.area);
  let scale=Math.min(1.28,20/Math.max(10,bb.width,bb.height));
  const obj={e,tf:'translate(12 12) scale('+scale.toFixed(4)+') translate('+(-bb.x-bb.width/2)+' '+(-bb.y-bb.height/2)+')'};
  parts.set(name,obj);s.remove();return obj
 }
 return function(key,sty,cols){
 const [a,b,c=darken(a,.2)]=cols,names=key.split('+'),dot=sty==='nuqta',flat=sty==='odoo',retro=sty==='classic',silk=sty==='v1',frost=sty==='tadakhul';
 const W='#fff',fill=x=>'url(#'+x+')',use=(n,more='')=>'<use xlink:href="#'+n+'" '+more+'/>';
 let defs='',body='';
 function grad(k,x,stops){
  defs+='<linearGradient id="'+k+'" gradientUnits="userSpaceOnUse" '+x+'>'+stops.map(([p,z,o=1])=>'<stop offset="'+p+'" stop-color="'+z+'" stop-opacity="'+o+'"/>').join('')+'</linearGradient>';return fill(k)
 }
 const diag='x1="4" y1="2" x2="18" y2="22"',across='x1="2" y1="16" x2="21" y2="7"';
 const mat=flat||dot?a:grad('mat',diag,[[0,light(a,.13)],[.43,a],[1,darken(a,silk?.24:.12)]]);
 const top=flat||dot?b:grad('top',across,frost?[[0,light(b,.64),.94],[.48,b,.79],[1,light(b,.54),.96]]:silk?[[0,b,.86],[.28,light(b,.52),.96],[.52,b,.8],[.87,light(b,.38)],[1,b]]:[[0,mix(a,b,.24)],[.42,b,.84],[1,light(b,.35)]]);
 const rim=grad('layer',diag,[[0,light(b,.8),.96],[.54,b,.62],[1,b,.96]]);
 const edge=flat?c:darken(a,.26);
 function draw(name,mini){
  let {e,tf}=shape(name),closed=e[0].closed,thk=(mini?2.8:dot?2.65:2.33);
  let main='',detail='',outline='';
  for(const [idx,item] of e.entries()){
    const {s,area,box}=item;
    const inner=idx>0&&closed&&box.x>=e[0].box.x-.1&&box.y>=e[0].box.y-.1&&box.x+box.width<=e[0].box.x+e[0].box.width+.1&&box.y+box.height<=e[0].box.y+e[0].box.height+.1&&area<e[0].area*.8;
    const broad=item.closed&&area>11,ace=idx!==0&&(inner||idx%2||area<e[0].area*.65),paint=mini?(idx===0?top:edge):ace?top:mat;
    const thick=(broad?1.35:inner?1.96:thk);
    let colour=inner&&idx%3===0&&(area<12||!item.closed)?W:paint;
    const face='<g stroke="'+colour+'" stroke-width="'+thick+'" fill="'+(broad?colour:'none')+'">'+s+'</g>';
    if(idx===0)main+=face;else detail+=face;
    outline+='<g stroke-width="'+(mini?3:2.5)+'" fill="none">'+s+'</g>'
  }
  let suffix=mini?'e':'f';
  defs+='<g id="sil'+suffix+'" transform="'+tf+'">'+outline+'</g>';
  let sweep=flat?'<path d="M0 21 20 1H25V25H0Z" fill="'+b+'"/><path d="M0 21 20 1 13 16Z" fill="'+c+'"/>':dot?'<path d="M-3 30 30 -3V28Z" fill="'+b+'"/>':frost?'<path d="M1 21C8 13 17 15 24 5V25H0Z" fill="'+rim+'"/>':silk?'<path d="M-3 13C6 24 12 5 25 8L26 16C12 10 6 31-4 20Z" fill="'+top+'"/><path d="M-3 13C6 24 12 5 25 8" stroke="white" stroke-width=".24" opacity=".45" fill="none"/>':'<path d="M0 22Q7 13 12 13T26 2V26H0Z" fill="'+top+'"/>';
  const accent=!mini&&(!closed||e.length===1||(!e.some((x,i)=>i&&x.area>12)))||!mini&&closed&&e.length>1&&sty!=='nuqta';
  const mask='<g transform="'+tf+'" stroke="white" stroke-width="'+(closed&&e[0].area>11?1.35:thk)+'" fill="'+(closed&&e[0].area>11?'white':'none')+'">'+e[0].s+'</g>';
  const comp='<g transform="'+tf+'">'+main+'</g>';
  defs+='<mask id="m'+suffix+'" maskUnits="userSpaceOnUse" x="-2" y="-2" width="28" height="28">'+mask+'</mask>';
  return comp+(accent?'<g mask="url(#m'+suffix+')" opacity="'+(closed&&e.length>1?.34:1)+'">'+sweep+'</g>':'')+'<g transform="'+tf+'">'+detail+'</g>'
 }
 let primary=draw(names[0],false),sec=names[1]?draw(names[1],true):'';
 const single=!sec,tf=single?'':'translate(.8 .6) scale(.79)',st='translate(13.3 12.5) scale(.465)';
 if(retro){
  let bg=grad('bg',diag,[[0,light(a,.21)],[.7,a],[1,darken(a,.13)]]);
  defs+='<clipPath id="tile"><rect x="-1" y="-1" width="26" height="26" rx="1.6"/></clipPath><g id="ink" transform="translate(2.4 2.4) scale(.8)"><g transform="'+tf+'">'+use('silf')+'</g>'+(sec?'<g transform="'+st+'">'+use('sile')+'</g>':'')+'</g>';
  body='<g clip-path="url(#tile)"><rect x="-1" y="-1" width="26" height="26" fill="'+bg+'"/><g stroke="#111122" opacity=".26">'+Array.from({length:39},(_,j)=>use('ink','x="-'+(j+1)*.44+'" y="'+(j+1)*.44+'"')).join('')+'</g>'+use('ink','stroke="'+b+'"')+'</g>'
 }else{
  const point=dot?'<rect x="17.5" y=".9" width="5.3" height="5.3" transform="rotate(45 20.15 3.55)" rx=".92" fill="'+c+'" stroke="white" stroke-width=".75"/>':'';
  body='<g transform="'+tf+'">'+primary+'</g>'+(sec?'<g transform="'+st+'">'+use('sile','stroke="white" style="filter:drop-shadow(0 0 .65px white)"')+sec+'</g>':'')+point;
 }
 return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="336" height="336" viewBox="'+(retro?'-1 -1 26 26':'-2 -2 28 28')+'" stroke-linecap="round" stroke-linejoin="round"><defs>'+defs+'</defs>'+body+'</svg>'
 }
})();
