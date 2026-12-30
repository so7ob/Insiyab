/* نحت · Keep studio shading and separate the housing from the active surfaces.
   The original render remains the source for every palette change. */
const NahtPaint=(()=>{
  const originals=['#EF5128','#FCB54A'], layers=new Map(), previews=new Map();
  const clamp=x=>Math.max(0,Math.min(1,x));
  function ease(x){x=clamp(x);return x*x*(3-2*x)}
  function load(index){
    if(layers.has(index))return layers.get(index);
    const work=new Promise((resolve,reject)=>{
      const img=new Image();
      img.onerror=()=>reject(new Error('تعذّر فتح مجسّم الرمز.'));
      img.onload=()=>{
        try{
          const canvas=document.createElement('canvas'), w=canvas.width=img.naturalWidth,h=canvas.height=img.naturalHeight;
          const ctx=canvas.getContext('2d',{willReadFrequently:true});
          ctx.drawImage(img,0,0);
          const raw=ctx.getImageData(0,0,w,h).data,mask=new Uint8Array(w*h),tone=new Uint8Array(w*h);
          for(let j=0,k=0;k<raw.length;k+=4,j++){
            if(!raw[k+3])continue;
            const r=raw[k],g=raw[k+1],b=raw[k+2];
            // Amber, peach and ivory grade into each other. Saturated red
            // highlights stay on the shell, including its bright thin bevel.
            const hue=(g-b)/Math.max(12,r-b);
            const amber=ease((hue-.273)/.123)*ease((g-58)/58);
            const peach=index===13 ? ease((g-118)/38)*ease((b-65)/35) : ease((g-129)/50)*ease((hue-.153)/.12);
            mask[j]=Math.round(255*Math.max(amber,peach));
            tone[j]=Math.round(.37*r+.5*g+.13*b);
          }
          resolve({w,h,raw,mask,tone});
        }catch(err){reject(err)}
      };
      img.src=nahtModels[index];
    });
    layers.set(index,work);
    work.catch(()=>layers.delete(index));
    return work
  }
  function ramp(hex,accent){
    const out=new Float32Array(768);
    const rgb=[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16));
    // Leave headroom on both ends for highlights and occlusion even when
    // the user explicitly chooses white, black or two equal colours.
    const lum=.28*rgb[0]+.57*rgb[1]+.15*rgb[2];
    const mid=accent?185:139;
    for(let i=0;i<3;i++){
      let base=rgb[i]*(1-.185*ease((lum-176)/79));
      base+=((accent ? .17 : .055)+.068*ease((60-lum)/60))*(255-base);
      for(let t=0;t<256;t++){
        const high=clamp((t-mid)/(255-mid));
        out[t*3+i]=t<=mid ? base*Math.pow(t/mid,accent?1.3:1.45)
          : base+(255-base)*Math.pow(high,accent?1.15:1.33);
      }
    }
    return out
  }
  function url(index,colors){
    if(!nahtModels[index])return Promise.reject(new Error('لا توجد صورة لهذا الرمز.'));
    const pair=originals.map((v,i)=>/^#[\da-f]{6}$/i.test(colors?.[i])?colors[i].toUpperCase():v);
    const keepA=pair[0]===originals[0],keepB=pair[1]===originals[1];
    if(keepA&&keepB)return Promise.resolve(nahtModels[index]);
    const id=index+pair.join('');
    if(previews.has(id))return previews.get(id);
    const work=load(index).then(({w,h,raw,mask,tone})=>{
      const a=ramp(pair[0],false),b=ramp(pair[1],true);
      const c=document.createElement('canvas');c.width=w;c.height=h;
      const ctx=c.getContext('2d'),f=ctx.createImageData(w,h),d=f.data;
      for(let j=0,k=0;k<d.length;k+=4,j++){
        const alpha=raw[k+3];if(!alpha)continue;
        const s=mask[j]/255,t=tone[j]*3;
        for(let i=0;i<3;i++)d[k+i]=(1-s)*(keepA?raw[k+i]:a[t+i])+s*(keepB?raw[k+i]:b[t+i]);
        d[k+3]=alpha
      }
      ctx.putImageData(f,0,0);
      return c.toDataURL(w>700?'image/webp':'image/png',.96)
    });
    previews.set(id,work);work.catch(()=>previews.delete(id));
    if(previews.size>48)previews.delete(previews.keys().next().value);
    return work
  }
  return {url}
})();
