// One POS drawing, several treatments. No global IDs or resources outside this SVG.
function drawMark(id, style, colors,variant=0) {
  const {parts,spot}=symbolGeometry(+id), [a,b,c]=colors.map(v=>/^#[0-9a-f]{6}$/i.test(v)?v:'#444444');
  const W='#ffffff',K='#101224',scan=[5,6,8].includes(+id);
  function mix(u,v,t){
    let h='#';
    for(let x=1;x<=5;x+=2)h+=Math.round(parseInt(u.slice(x,x+2),16)*(1-t)+parseInt(v.slice(x,x+2),16)*t).toString(16).padStart(2,'0');
    return h;
  }
  const bright=(u,t)=>mix(u,W,t),deep=(u,t)=>mix(u,K,t);
  const active=k=>k==='glass'||k==='edge', solid=k=>!active(k)&&k!=='light';
  const use=(i,attr='')=>'<use xlink:href="#'+i+'" '+attr+'/>';
  const path=i=>'<path id="p'+i+'" fill-rule="evenodd" clip-rule="evenodd" d="'+parts[i].d+'"/>';
  const stamp=(i,fill,other='')=>use('p'+i,'fill="'+fill+'" '+other);
  const url=k=>'url(#'+k+')';
  const fillAll=(tones,attr=()=>'',fn=()=>true)=>parts.map(({k},i)=>fn(k,i)?stamp(i,tones[k],attr(k,i)):'').join('');
  let defs=parts.map((_,i)=>path(i)).join(''),body='';
  function grad(key,xy,stops) {
    const [x,y,u,v]=xy;
    defs+='<linearGradient id="'+key+'" x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'">'+stops.map(([offset,color,opacity])=>'<stop offset="'+offset+'" stop-color="'+color+'"'+(opacity===undefined?'':' stop-opacity="'+opacity+'"')+'/>').join('')+'</linearGradient>';
    return url(key);
  }
  function filter(k,recipe){
    defs+='<filter id="'+k+'" filterUnits="userSpaceOnUse" x="-12" y="-12" width="144" height="144" color-interpolation-filters="sRGB">'+recipe+'</filter>';
    return 'filter="'+url(k)+'"';
  }
  function shadow(key,col,op,dy,blur){
    return filter(key,'<feGaussianBlur in="SourceAlpha" stdDeviation="'+blur+'"/><feOffset dy="'+dy+'" result="moved"/><feComposite in="moved" in2="SourceAlpha" operator="out" result="shade"/><feFlood flood-color="'+col+'" flood-opacity="'+op+'"/><feComposite in2="shade" operator="in"/>');
  }
  function clip(key,indices){
    defs+='<clipPath id="'+key+'" clip-rule="evenodd">'+indices.map(i=>use('p'+i,'clip-rule="evenodd"')).join('')+'</clipPath>';
    return 'clip-path="'+url(key)+'"';
  }
  function diamond(x,y,r,color) {
    const s=(r*.7071).toFixed(3);
    return '<rect x="'+(x-s)+'" y="'+(y-s)+'" width="'+s*2+'" height="'+s*2+'" rx="'+(r*.22).toFixed(2)+'" fill="'+color+'" transform="rotate(45 '+x+' '+y+')"/>';
  }
  const diag=[0,0,1,1], slant=[.27,0,.72,1],row=[0,.6,1,.4];
  if(style==='odoo'){
    const t={base:a,dark:deep(a,.36),alt:b,glass:b,edge:c,light:bright(b,.76)};
    let prev=[];
    parts.forEach(({k},i)=>{
      body+=stamp(i,t[k]);
      if(solid(k))prev.push(i);
      else if(active(k)&&prev.length){
        const overlap=mix(c,deep(mix(a,b,.38),.38),.28);
        body+='<g '+clip('cross'+i,prev)+'>'+stamp(i,k==='glass'?overlap:deep(c,.21))+'</g>';
      }
    });
  }else if(style==='nuqta'){
    const t={base:a,alt:b,dark:deep(a,.35),glass:b,edge:a,light:W};
    const [x,y,r]=spot;
    let ink=fillAll(t,k=>active(k)?'stroke="#fff" stroke-width="1.7" stroke-linejoin="round" paint-order="stroke"'+(scan?' opacity=".71"':''):'');
    const dot=c;
    defs+='<mask id="gap" maskUnits="userSpaceOnUse" x="0" y="0" width="120" height="120"><rect width="120" height="120" fill="white"/>'+diamond(x,y,r+1.85,'black')+'</mask>';
    body='<g mask="url(#gap)">'+ink+'</g>'+diamond(x,y,r,dot);
  }else if(style==='classic'){
    const base=mix(a,'#949294',.18);
    const bg=grad('bg',slant,[[0,bright(base,.18)],[1,deep(base,.12)]]);
    defs+='<clipPath id="tile"><rect x="2" y="2" width="116" height="116" rx="6"/></clipPath>';
    const under=parts.map(({k},i)=>k==='light'?'':use('p'+i)).join('');
    defs+='<g id="sil" transform="translate(60 60) scale(.765) translate(-60 -60)">'+under+'</g>';
    const shadowLine=Array.from({length:43},(_,j)=>use('sil','x="'+(-1.5*(j+1))+'" y="'+(1.5*(j+1))+'"')).join('');
    const t={base:b,dark:deep(b,.14),alt:b,glass:b,edge:deep(b,.09),light:deep(base,.19)};
    body='<g clip-path="url(#tile)"><rect x="2" y="2" width="116" height="116" fill="'+bg+'"/><g fill="'+deep(base,.7)+'" opacity=".27">'+shadowLine+'</g>'+use('sil','fill="'+deep(base,.63)+'" opacity=".72" y="2"')+'<g transform="translate(60 60) scale(.765) translate(-60 -60)">'+fillAll(t,k=>active(k)?'stroke="'+deep(base,.22)+'" stroke-linejoin="round" stroke-width="3" paint-order="stroke"':'')+'</g></g>';
  }else if(style==='v3'){
    const tint=grad('silk',[.07,.75,.93,.25],[[0,mix(b,a,.26),.91],[.27,bright(b,.31),.795],[.47,bright(b,.09),.755],[.81,b,.855],[1,bright(b,.28),.885]]);
    body=fillAll({base:a,dark:deep(a,.16),alt:bright(a,.05),glass:tint,edge:mix(a,b,.63),light:W},k=>k==='light'?'opacity=".76"':'');
  }else{
    const modern=style==='v4',frost=style==='tadakhul',one=style==='v1';
    const warm=/^#[def][0-9a-f][0-8]/i.test(a);
    const shadowInk=warm?'#850D02':K;
    const mat=(name,u)=>grad(name,slant,[[0,bright(u,modern ? .108 : .18)],[.44,u],[1,mix(u,shadowInk,modern ? .175 : .19)]]);
    const feel=frost?[[0,bright(b,.9),.98],[.16,bright(b,.5),.91],[.39,b,.63],[.64,b,.73],[.85,bright(b,.3),.85],[1,bright(b,.78),.96]]:
      one?[[0,mix(b,a,.4),.82],[.16,bright(b,.54),.69],[.46,mix(b,a,.18),.62],[.64,b,.77],[.90,bright(b,.48),.8],[1,b,.85]]:
      modern?[[0,bright(b,.42),.93],[.27,bright(b,.11),.65],[.53,b,.47],[.81,mix(b,a,.13),.82],[1,mix(b,a,.36),.96]]:
      [[0,mix(b,a,.35),.75],[.225,bright(b,.57),.71],[.35,bright(b,.51),.60],[.58,mix(b,a,.23),.73],[.76,b,.80],[.89,bright(b,.49),.63],[1,b,.86]];
    const t={base:mat('base',a),alt:mat('alt',bright(a,modern ? .07 : .12)),dark:mat('dark',mix(a,shadowInk,.345)),glass:grad('glass',frost?diag:modern?[.21,.03,.76,.95]:one?row:[0,.2,.97,.77],feel),edge:mat('edge',mix(a,b,.6)),light:W};
    const edge=grad('rim',slant,[[0,W,.93],[.18,W,.5],[.56,W,.06],[.84,b,.09],[1,mix(a,b,.61),.46]]);
    const blur=filter('diffuse','<feGaussianBlur stdDeviation="'+(frost?3.1:one?1.9:modern?1.14:1.28)+'"/>');
    const shade=!frost&&shadow('touch',mix(a,shadowInk,.76),modern ? .42 : one ? .28 : .19,modern?2.2:one?2.7:1.9,modern?2.4:one?2.5:1.8);
    const gleam=modern&&grad('glint',[.01,.08,.94,.48],[[0,W,.01],[.14,W,.08],[.23,W,.18],[.33,W,.024],[.69,W,.01],[.82,W,.13],[.95,W,.02]]);
    const highlight=modern&&filter('topLight','<feGaussianBlur in="SourceAlpha" stdDeviation=".8"/><feOffset dx=".5" dy=".85" result="rise"/><feComposite in="SourceAlpha" in2="rise" operator="out" result="top"/><feFlood flood-color="white" flood-opacity=".58"/><feComposite in2="top" operator="in"/>');
    const ground=[];
    let buried=0,clipped='',frosted='';
    parts.forEach(({k},i)=>{
      if(k==='light'){body+=stamp(i,W,'opacity="'+(modern ? .70 : .84)+'"');return}
      if(solid(k)){ground.push(i);body+=stamp(i,t[k]);return}
      if(k==='edge'){body+=stamp(i,t[k],'opacity=".93"');return}
      if(ground.length){
        if(buried!==ground.length){
          buried=ground.length;
          clipped=clip('seat'+i,ground);
          defs+='<g id="layer'+i+'">'+ground.map(j=>stamp(j,t[parts[j].k])).join('')+'</g>';
          frosted=use('layer'+i,blur);
        }
        if(modern)body+='<g '+clipped+'>'+use('p'+i,shade)+'</g>';
        if(!frost&&!modern)body+=use('p'+i,shade);
        body+='<g '+clip('glass'+i,[i])+'><rect width="120" height="120" fill="white" opacity="'+(frost ? .78 : modern ? .43 : one ? .58 : .42)+'"/>'+frosted+'</g>';
      }
      body+=stamp(i,t[k],frost?'':'stroke="'+edge+'" stroke-linejoin="round" stroke-width="'+(modern ? .6 : one ? .79 : .65)+'"');
      if(modern)body+=stamp(i,gleam)+use('p'+i,highlight);
    });
  }
  return '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="512" height="512" viewBox="0 0 120 120"><defs>'+defs+'</defs>'+body+'</svg>';
}
