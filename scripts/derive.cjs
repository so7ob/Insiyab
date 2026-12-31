// Export scene nodes, preserving the original BIN chunk, primitives, UVs and material extensions.
const {prepare3} = require('../static/naht/engine3.js');

function pose(scene,range,p,lid){
 const {radius,offset,unit,pivot}=scene,deg=Math.PI/180;
 const [cx,cy,cz]=range.center,[px,py]=pivot;
 const u=Math.cos(p.rx*deg),v=Math.sin(p.rx*deg),a=Math.cos(p.ry*deg),b=Math.sin(p.ry*deg);
 const k=Math.cos(p.rz*deg),m=Math.sin(p.rz*deg);
 const t=range.lid?(18-lid)*deg:0,cs=Math.cos(t),sn=Math.sin(t);
 const matrix=[];
 // Apply the same affine map as adjust() to the axes (w=0) and origin (w=1).
 for(let i=0;i<16;i+=4){
  const w=range.matrix[i+3];
  const [x,y,z]=range.center.map((c,j)=>((range.matrix[i+j]-offset[j]*w)/radius-c*w)*p.scale);
  const X=x*k*a+y*(k*b*v-m*u)+z*(k*b*u+m*v)+(cx-px)*w;
  const Y=x*m*a+y*(m*b*v+k*u)+z*(m*b*u-k*v)+(cy-py)*w;
  const Z=-x*b+y*a*v+z*a*u+cz*w;
  const moved=[cs*X-sn*Y+(px+p.x*unit)*w,sn*X+cs*Y+(py+p.y*unit)*w,Z+p.z*unit*w];
  matrix.push(...moved.map((q,j)=>q*radius+offset[j]*w),w)
 }
 return matrix
}

function paint(doc,prim,p,variants){
 if(p.color===null&&p.rough===null&&p.metallic===null)return;
 const key=JSON.stringify([prim.material,p.color,p.rough,p.metallic]);
 if(!variants.has(key)){
  doc.materials??=[];
  const mat=structuredClone(doc.materials[prim.material]||{}),pbr=mat.pbrMetallicRoughness??={};
  if(p.color){
   const rgb=[1,3,5].map(j=>parseInt(p.color.slice(j,j+2),16)/255)
    .map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4);
   pbr.baseColorFactor=[...rgb,pbr.baseColorFactor?.[3]??1];
   if(mat.extras?.base)mat.extras.base=pbr.baseColorFactor
  }
  if(p.rough!==null)pbr.roughnessFactor=p.rough;
  if(p.metallic!==null)pbr.metallicFactor=p.metallic;
  variants.set(key,doc.materials.push(mat)-1)
 }
 prim.material=variants.get(key)
}

module.exports=function derive(src,opts,model){
 const {scene}=prepare3(src,opts);
 const raw=Buffer.from(src),size=raw.readUInt32LE(12);
 const doc=JSON.parse(raw.subarray(20,20+size).toString('utf8'));
 if(doc.animations||doc.skins||scene.ranges.length!==model.parts.length)throw Error('Unsupported mesh');
 const nodes=[],meshes=[],variants=new Map();
 for(const [i,r] of scene.ranges.entries()){
  const p=model.parts[i];
  if(p.hidden)continue;
  const base=doc.nodes[r.info.node],original=doc.meshes[base.mesh];
  const primitive=structuredClone(original.primitives[r.info.primitive]);
  paint(doc,primitive,p,variants);
  nodes.push({name:base.name,extras:base.extras,mesh:meshes.length,matrix:pose(scene,r,p,model.lid)});
  meshes.push({...original,primitives:[primitive]})
 }
 if(!nodes.length)throw Error('Empty scene');
 doc.scenes=[{nodes:nodes.map((n,i)=>i)}];doc.scene=0;doc.nodes=nodes;doc.meshes=meshes;
 const json=Buffer.from(JSON.stringify(doc)),aligned=(json.length+3)&~3;
 const buf=Buffer.concat([raw.subarray(0,20),json,Buffer.alloc(aligned-json.length,32),raw.subarray(20+size)]);
 buf.writeUInt32LE(buf.length,8);buf.writeUInt32LE(aligned,12);
 return buf
}
