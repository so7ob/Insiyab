/* Per-material recolouring of the transparent studio renders. The decomposed
   light field is shared by every palette, including the custom colour preview. */
const ModelPaint=(()=>{
  const sources=new Map(),results=new Map();
  const defaults=['#265CF4','#08BDBB','#212C50'];
  const clamp=v=>Math.min(1,Math.max(0,v));
  function prepare(index){
    if(sources.has(index)) return sources.get(index);
    const task=new Promise((resolve,reject)=>{
      const im=new Image();
      im.onload=()=>{
        try {
          const c=document.createElement('canvas');
          c.width=im.naturalWidth;c.height=im.naturalHeight;
          const ctx=c.getContext('2d',{willReadFrequently:true});
          ctx.drawImage(im,0,0);
          const data=ctx.getImageData(0,0,c.width,c.height).data;
          const light=new Float32Array(data.length);
          for(let i=0;i<data.length;i+=4){
            if(!data[i+3]) continue;
            const r=data[i],g=data[i+1],b=data[i+2],ch=Math.max(1,b-r);
            // Cyan differs in hue. Indigo and midnight differ in both
            // brightness and chroma. Soft weights preserve mixed edge pixels.
            const hue=(g-r)/ch, cobaltHue=.315-.17*clamp((r-20)/108);
            const teal=clamp((hue-cobaltHue-.055)/(.86-cobaltHue));
            const white=clamp((53-ch)/33)*clamp((r-37)/47);
            const bright=clamp((b-98)/83);
            const c1=(1-teal)*(1-white)*bright,c2=teal*(1-white),c3=(1-teal)*(1-white)*(1-bright);
            const hi1=clamp((r-29)/224),hi2=clamp((r-5)/251),hi3=clamp((r-16)/242);
            light[i]  = c1*(1-hi1)*clamp((b-hi1*255)/(244*(1-hi1)+.1));
            light[i+1]= c2*(1-hi2)*Math.min(1.06,Math.max(0,(Math.max(b,g)-hi2*255)/(193*(1-hi2)+.1)));
            light[i+2]= c3*(1-hi3)*Math.min(1.04,Math.max(0,(b-hi3*255)/(79*(1-hi3)+.1)));
            light[i+3]=(c1*hi1+c2*hi2+c3*hi3)*255;
            if(white){
              data[i]=Math.round(white*r);data[i+1]=Math.round(white*g);data[i+2]=Math.round(white*b);
            } else data[i]=data[i+1]=data[i+2]=0;
          }
          resolve({data,light,w:c.width,h:c.height});
        }catch(e){reject(e)}
      };
      im.onerror=()=>reject(new Error('تعذّر فتح صورة الرمز'));
      im.src=models[index];
    });
    sources.set(index,task);
    task.catch(()=>sources.delete(index));
    return task;
  }
  function url(index,colors){
    const palette=defaults.map((value,j)=>/^#[0-9a-f]{6}$/i.test(colors?.[j])?colors[j].toUpperCase():value);
    if(defaults.every((v,j)=>v===palette[j])) return Promise.resolve(models[index]);
    const key=index+palette.join('');
    if(results.has(key))return results.get(key);
    const task=prepare(index).then(({data,light,w,h})=>{
      const c=document.createElement('canvas');c.width=w;c.height=h;
      const ctx=c.getContext('2d');
      const frame=ctx.createImageData(w,h),out=frame.data;
      const [r1,g1,b1,r2,g2,b2,r3,g3,b3]=palette.flatMap(hex=>[1,3,5].map(k=>parseInt(hex.slice(k,k+2),16)));
      for(let i=0;i<data.length;i+=4){
        if(!data[i+3])continue;
        const s=light[i],t=light[i+1],u=light[i+2],v=light[i+3];
        out[i]=data[i]+s*r1+t*r2+u*r3+v;
        out[i+1]=data[i+1]+s*g1+t*g2+u*g3+v;
        out[i+2]=data[i+2]+s*b1+t*b2+u*b3+v;
        out[i+3]=data[i+3];
      }
      ctx.putImageData(frame,0,0);
      return c.toDataURL('image/png');
    });
    results.set(key,task);
    task.catch(()=>results.delete(key));
    if(results.size>90)results.delete(results.keys().next().value);
    return task;
  }
  return {url};
})();
