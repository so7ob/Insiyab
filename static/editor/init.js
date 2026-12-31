$('sizes').innerHTML=[24,32,48,64].map(i=>'<div><img width="'+i+'" height="'+i+'" alt="">'+i+' px</div>').join('');
window.addEventListener('resize',()=>{if(innerWidth>960)pane();resizeScene()});
new ResizeObserver(()=>resizeScene()).observe(desk);
try{setTheme(localStorage.getItem("insiyab-mode")==="dark")}catch{setTheme(false)}boardBG(load('bg','white'));
const initial=boot.initial;
app=initial.app||(db.sales?'sales':keys[0]);
enter(app,initial.style,initial.slot||'n',initial.project?{id:Number(initial.project)}:initial.group?{group:Number(initial.group)}:null);
