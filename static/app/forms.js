// The first choice is the exact source tile. Every other slot describes a CAD or SVG view of a distinct shape.
function symbolGeometry(n){
 if(n===5)return geometry(2);
 if(n===6)return alternative(2);
 if(n===9)return geometry(4);
 if(n===10)return geometry(6);
 if(n===11)return geometry(10);
 if(n===13)return geometry(7);
 if(n===14)return geometry(3);
 if(n===17)return geometry(8);
 if(n>4)return freshGeometry(n);
 const parts=[];
 const part=(k,d)=>parts.push({k,d}),solid=d=>part('base',d),shade=d=>part('dark',d),glass=d=>part('glass',d);
 function round(x,y,w,h,r){
  return 'M'+(x+r)+' '+y+'h'+(w-2*r)+'a'+r+' '+r+' 0 0 1 '+r+' '+r+'v'+(h-2*r)+'a'+r+' '+r+' 0 0 1 -'+r+' '+r+'h-'+(w-2*r)+'a'+r+' '+r+' 0 0 1 -'+r+' -'+r+'v-'+(h-2*r)+'a'+r+' '+r+' 0 0 1 '+r+' -'+r+'Z'
 }
 if(n===2){
  // A radial awning. One continuous curved crown with three lobes.
  solid('M7 75C7 45.73 30.73 22 60 22H60C89.27 22 113 45.73 113 75V80C113 89.39 105.39 97 96 97S79 89.39 79 80V79H41V80C41 89.39 33.39 97 24 97S7 89.39 7 80Z');
  shade('M7 74H41V80A17 17 0 0 1 7 80ZM79 74H113V80A17 17 0 0 1 79 80Z');
  glass('M60 22C72 22 79 50 79 74V80C79 90.49 70.49 99 60 99S41 90.49 41 80V74C41 50 48 22 60 22Z');
  return {parts,spot:[60,79,5.1]}
 }
 if(n===3){
  // A serving window drawn with negative space. The sill balances the three scalloped folds.
  shade('M18 41H102V87H92V48H28V87H18Z');
  solid(round(9,82,102,18,7));
  solid('M10 48Q10 44 12.2 40L22.2 23Q25 18 31 18H48L42 48V51C42 59.84 34.84 67 26 67C17.16 67 10 59.84 10 51Z M72 18H89Q95 18 97.8 23L107.8 40Q110 44 110 48V51C110 59.84 102.84 67 94 67C85.16 67 78 59.84 78 51V48Z');
  glass('M48 18H72L78 48V51C78 60.94 69.94 69 60 69S42 60.94 42 51V48Z');
  return {parts,spot:[60,91,5.2]}
 }
 if(n===4){
  // The handle belongs to the bag, the coloured top edge belongs to the shop.
  shade('M37 44V31C37 1 83 1 83 31V44H73V31C73 14 47 14 47 31V44Z');
  solid('M20 46H100V91C100 101 94 107 84 107H36C26 107 20 101 20 91Z');
  const left='M10 59Q10 55 12 51L20 36Q22.2 32 27 32H44L35 58V61A12.5 12.5 0 0 1 10 61Z';
  const right='M60 32H78L85 58V61A12.5 12.5 0 0 1 60 61Z';
  const middle='M42 32H60V61A12.5 12.5 0 0 1 35 61V58Z';
  const last='M76 32H93Q97.8 32 100 36L108 51Q110 55 110 59V61A12.5 12.5 0 0 1 85 61V58Z';
  shade(middle+last);glass(left+right);
  return {parts,spot:[60,89,5.3]}
 }
 throw Error('Invalid symbol')
}
