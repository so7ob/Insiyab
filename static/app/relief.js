// Raised alternative emblems. All relief, lighting and coverage are computed locally.
const reliefURL=(()=>{
  const N=224,L=N*N, make=n=>{const c=document.createElement('canvas');c.width=c.height=n;return c.getContext('2d',{willReadFrequently:true})};
  const mask=make(N),stage=make(N),result=make(240),frame=stage.createImageData(N,N);
  const region=new Uint8Array(L),queue=new Int32Array(L),edge=new Float32Array(L),ridge=new Float32Array(L),blur=new Float32Array(L),height=new Float32Array(L);
  const clamp=x=>x<0?0:x>1?1:x,curve=x=>x>=1?1:x<=0?0:1-(1-x)*(1-x)*(1-x);
  function path([kind,a]){
    let p=new Path2D();
    if(kind==='path')return new Path2D(a.d);
    if(kind==='line'){p.moveTo(+a.x1,+a.y1);p.lineTo(+a.x2,+a.y2)}
    else if(kind==='rect'){const r=+(a.rx||a.ry||0);if(p.roundRect)p.roundRect(+a.x,+a.y,+a.width,+a.height,r);else p.rect(+a.x,+a.y,+a.width,+a.height)}
    else if(kind==='circle'||kind==='ellipse')p.ellipse(+a.cx,+a.cy,+(a.r||a.rx),+(a.r||a.ry),0,0,Math.PI*2);
    else return new Path2D('M'+a.points+(kind==='polygon'?'z':''));
    return p;
  }
  // Two chamfer fields give a continuous outer bevel and a finer inset for the internal details.
  function distance(d){
    for(let i=N+1;i<L-N-1;i++)if(d[i]>0)d[i]=Math.min(d[i],d[i-1]+1,d[i-N]+1,d[i-N-1]+1.414,d[i-N+1]+1.414);
    for(let i=L-N-2;i>N;i--)if(d[i]>0)d[i]=Math.min(d[i],d[i+1]+1,d[i+N]+1,d[i+N-1]+1.414,d[i+N+1]+1.414);
  }
  function raster(key,round,secondary,colors){
    const nodes=glyphs[key]||glyphs.Circle, ctx=mask, thick=round?19:12, slope=round?.35:.49;
    const lightPlate=/Calendar|Card|Clipboard|Book|File|Sheet|Notebook|Notepad|Scroll|Clock|Watch|Timer|Mail|Receipt|Newspaper|Ticket|Document|Pages|Table(?!t)|Panel|List|Contact|SquarePen/.test(key);
    const glass=/Monitor|Laptop|Smartphone|Tablet|Screen|Search|Camera|Gauge|Shield|QrCode|Tv|Computer|Badge|CircleCheck|CircleUser/.test(key);
    const human=/^User|^Person|^Contact|^Baby|^Hand|^Armchair|^Bell|^Cloud/.test(key);
    const seam=/Egg|Settings|UsersRound|Boxes|CarFront|Calendar|Contact|File|Ticket|Notebook|Receipt|Mail|Tablet|Book|Clock|Watch|Clipboard|Message|Circle|Shield|Square|Smartphone|Monitor|Badge|Timer|Scan|Folder|Camera/.test(key);
    const thin=/Hash|Check$|Plus$|^Arrow|^X$|^List|^Equal$|Corner|^Underline|^Divide$|Percent|^Share|^Zap$|^Git|^Align|^Menu$/.test(key)&&nodes.length<=5&&!seam;
    let w=(nodes.length>=7?1.76:nodes.length>=5?1.96:2.24)+(thin?.62:0)+(round?.16:0);
    if(key==='Check'||key==='Plus'||key==='X'||key==='Minus')w=3.55;
    const scale=8.06, slant=round?.143:.19,lean=round?-.038:-.098;
    ctx.resetTransform();ctx.clearRect(0,0,N,N);ctx.translate(N*.5,N*.5);ctx.transform(scale,scale*slant,scale*lean,scale*.943,0,0);ctx.translate(-12,-12);
    ctx.lineJoin='round';ctx.lineCap='round';ctx.lineWidth=w;
    let biggest=0,best=0;
    for(let i=0;i<nodes.length;i++){
      const [t,a]=nodes[i],area=t==='rect'?a.width*a.height:t==='circle'?Math.PI*a.r*a.r:t==='path'?a.d.length:0;
      if(area>biggest){best=i;biggest=area}
    }
    let paths=nodes.map(path);
    if(human||/Package|^Car|^Truck|^Box|^Factory|^Bike|^Heart|^Bus|^Briefcase|^Calendar|^File|^Monitor|^Book|^Mail|^Clipboard/.test(key)){
      ctx.fillStyle='#00ff00';
      for(let i=0;i<paths.length;i++)if(nodes[i][0]==='path'&&nodes[i][1].d.length>18)ctx.fill(paths[i]);
    }
    for(let i=0;i<nodes.length;i++){
      const [t,a]=nodes[i],small=i!==best&&(t==='path'?a.d.length<40:t==='line'||t==='circle'||t==='polyline');
      ctx.strokeStyle=human||/Car|^Truck|^Hash|^Share|^Package|^Fingerprint/.test(key)?(/Car|^Truck/.test(key)&&t==='circle'||key==='Hash'&&i>=2||key==='PackageCheck'&&i===1||key==='Share2'&&t==='circle'||/^HandPlatter/.test(key)&&i===3?'#ff0000':'#000'):(small&&seam)||(!seam&&nodes.length>1&&(i===nodes.length-1&&i!==best||i===0&&best>0&&nodes.length>2||key==='Hash'&&i>=2))?'#ff0000':'#000';
      ctx.stroke(paths[i]);
    }
    const data=ctx.getImageData(0,0,N,N).data,o=region;
    let x0=N,y0=N,x1=0,y1=0;
    for(let i=0;i<L;i++){
      if(data[4*i+3]<115){o[i]=0;continue}
      o[i]=data[4*i+1]>122?2:data[4*i]>127?3:1;
      const x=i%N,y=(i/N)|0;
      if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;
    }
    function fill(start,mark){
      let q=1;queue[0]=start;o[start]=mark;
      for(let a=0;a<q;a++){
        const i=queue[a];
        if(o[i+1]===0)o[queue[q++]=i+1]=mark;
        if(o[i-1]===0)o[queue[q++]=i-1]=mark;
        if(o[i+N]===0)o[queue[q++]=i+N]=mark;
        if(o[i-N]===0)o[queue[q++]=i-N]=mark;
      }
      return q;
    }
    fill(0,8);
    let fields=0;
    for(let i=0;i<L;i++)if(o[i]===0){
      const area=fill(i,2);
      if(area<80||/Hash|^Key|^Glasses|^Paperclip|^Link|^Infinity|^AtSign/.test(key)){
        for(let j=0;j<area;j++)o[queue[j]]=8;
      }else fields+=area;
    }
    const D=edge,T=ridge,R=blur,H=height,pix=frame.data;
    for(let i=0;i<L;i++){
      const k=o[i];
      D[i]=k!==8?200:0;
      T[i]=k!==8&&k===o[i-1]&&k===o[i+1]&&k===o[i-N]&&k===o[i+N]?120:0;
    }
    distance(D);distance(T);
    const main=secondary?colors[1]:colors[0],aux=secondary?colors[0]:colors[1],ivory=[249,247,242],dark=colors[2]||main.map(x=>.48*x);
    const coating=lightPlate?ivory:glass?aux:main;
    const pure=fields<300&&!human;
    const inlay=lightPlate?aux:glass||seam||/Bubbles|Circle|Message/.test(key)?ivory:aux;
    const depth=round?7:3.4;
    for(let i=0;i<L;i++){
      const t=o[i];
      if(t===8){H[i]=-1;continue}
      const d=D[i],r=T[i];
      H[i]=depth*curve((d-.12)/(round?12:6.5))+.032*Math.min(27,d)+(t===2?(lightPlate||glass?2.1:.38):t===3?3.1:0)*curve((r+.3)/(round?8:4.7));
    }
    let width=x1-x0+1,tall=y1-y0+1;
    if(width<=0||tall<=0)return;
    pix.fill(0);
    // Compact binomial smoothing removes quantization from the sub-pixel normals.
    for(let i=N*2;i<L-N*2;i++)R[i]=(H[i-2]+H[i+2]+4*(H[i-1]+H[i+1])+6*H[i])*(1/16);
    for(let i=N*2;i<L-N*2;i++)H[i]=(R[i-2*N]+R[i+2*N]+4*(R[i-N]+R[i+N])+6*R[i])*(1/16);
    const mix=round?.32:.14; const details=/(Package|Egg|MessageSquareHeart|HeartHandshake|Handshake|^CarFront|Thermometer|Armchair|Boxes|^Box|^Bus|^Van|^Factory|Columns|^Brush|^Medal|^Award|^Grid|^Coins|^Settings|^Layers|^TestTube|^TestTubes|^Tractor|^Microscope|^CookingPot|^Database|^Globe|^Earth|^UserRoundCheck|^Building|^Gem|^Receipt|^ShoppingBag|^Tag|^Tags|^Picture|^Bike|^Van|Sparkle|Hand|Truck|Cog|Send|PhoneCall|Workflow|Puzzle|^Map|^Building|^Chart|Book|Image|^Mic|^Frame)/.test(key), person=/^Users?$|^UserRound$/.test(key);
    for(let y=y0;y<=y1;y++)for(let x=x0,i=y*N+x0;x<=x1;x++,i++){
      const t=o[i];if(t===8)continue;
      let dx=(H[i+1]-H[i-1])*.23+(H[i+1-N]+H[i+1+N]-H[i-1-N]-H[i-1+N])*.135;
      let dy=(H[i+N]-H[i-N])*.23+(H[i+N-1]+H[i+N+1]-H[i-N-1]-H[i-N+1])*.135;
      const u=(x-x0)/width,v=(y-y0)/tall;
      const l=(.42*dx+.67*dy+.67)/Math.sqrt(1+dx*dx+dy*dy), spec=(.258*dx+.387*dy+.886)/Math.sqrt(1+dx*dx+dy*dy);
      let m=t===1?main:t===2?coating:inlay; if(person&&v<.47)m=aux; if(details&&t===2&&m===main)m=aux;
      let shade=1.08-.12*u-.117*v+(l-.67)*(round?.46:.36);
      if(t===2&&T[i]<6)shade-=(glass||lightPlate?.105:.04)*clamp(1-T[i]/6);
      if(t===1&&D[i]>4&&T[i]<6)shade-=(glass||lightPlate?.16:.05)*clamp(1-T[i]/6);
      const gleam=clamp((spec-.90)*10),band=u+v*.78;
      let white=.072*clamp(1.1-u-v)+.012+gleam*gleam*(round?.37:.49);
      if(!round&&t!==3){
        white+=.17*clamp((.875-band)*58)*clamp(1.4-1.1*band)+.12*clamp(1-Math.abs(.66-band)*4.1);
      }
      if(round)white+=.10*clamp(1-Math.abs(.67-band)*4.6);
      if(t===2&&m===main)white+=.042;
      let f=4*i;
      for(let c=0;c<3;c++){
        const tint=(pure&&t===1||(!pure&&t===2&&!glass&&!lightPlate&&!seam))?clamp((u+v-.75)*.91)*mix:0;
        const albedo=m[c]+(aux[c]-m[c])*tint;
        pix[f+c]=albedo*shade*(1-white)+255*white;
      }
      pix[f+3]=255;
    }
    // Sweep only silhouette generators into the back plane. Keep the front face crisp.
    for(let y=y0;y<=y1;y++)for(let x=x0,i=N*y+x0;x<=x1;x++,i++){
      const t=o[i];if(t===8||o[i+1]!==8&&o[i-N]!==8&&o[i-N+1]!==8)continue;
      let dx=0,dy=0;
      for(let k=-3;k<=3;k++){
        dx+=D[i-3+k*N]-D[i+3+k*N];dy+=D[i-3*N+k]-D[i+3*N+k];
      }
      const top=clamp(-dy/(Math.hypot(dx,dy)+.01)),albedo=t===3&&pure?inlay:main;
      for(let b=0;b<=thick;b++){
        let xx=x+b,yy=y-Math.round(b*slope);
        if(xx>=N||yy<0)break;
        let pos=yy*N+xx;
        if(o[pos]!==8)continue;
        const z=b/thick;
        let q=.69+.31*top-.11*z+(.13+top*.09)*clamp(1-Math.abs(.36-z)*3);
        for(let c=0;c<3;c++)pix[pos*4+c]=(albedo[c]*(1-(round?.27:.08))+dark[c]*(round?.27:.08))*q+top*top*32;
        pix[pos*4+3]=255;
      }
    }
    // Only smooth transitions between materials or the transparent surround.
    for(let i=N+1;i<L-N-1;i++){
      const a=i*4, center=pix[a+3], f=pix[a-1]+pix[a+7]+pix[a-N*4+3]+pix[a+N*4+3];
      if(center===255&&f<1020)pix[a+3]=f>800?237:195;
      else if(center===0&&f>=226){
        const near=pix[a-1]>160?a-4:pix[a+7]>160?a+4:pix[a-N*4+3]>160?a-N*4:a+N*4;
        pix[a]=pix[near];pix[a+1]=pix[near+1];pix[a+2]=pix[near+2];pix[a+3]=f>=425?62:28;
      }
    }
    stage.putImageData(frame,0,0);
    const fullW=Math.min(N-x0,width+thick),fullH=Math.min(y1+1,tall+Math.ceil(thick*slope));
    return [x0,y1+1-fullH,fullW,fullH];
  }
  return function reliefURL(key,style,colors){
    const parts=key.split('+'),rgb=colors.map(h=>[parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)]);
    const c=result;c.clearRect(0,0,240,240);c.imageSmoothingEnabled=true;c.imageSmoothingQuality='high';
    for(let j=0;j<parts.length;j++){
      const rect=raster(parts[j],style==='raff',!!j,rgb);
      if(!rect)continue;
      const [sx,sy,w,h]=rect;
      const d=(j?99:parts.length>1?179:199)/Math.max(w,h),x=(j?178:parts.length>1?104:120)-w*d/2,y=(j?179:parts.length>1?103:119)-h*d/2;
      c.shadowColor=j?'rgba(9,22,46,.39)':'rgba(21,29,46,.14)';c.shadowBlur=j?5:4;c.shadowOffsetY=j?4:3;
      c.drawImage(stage.canvas,sx,sy,w,h,x,y,w*d,h*d);
    }
    return c.canvas.toDataURL('image/png');
  };
})();
