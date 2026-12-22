(()=>{
'use strict';
const timing={
 // Paint, border, route, marker, text, legend and animated dashed line.
 structure:[.16,.38,.55,1.20,1.18,2.15,.38],
 zones:[.16,.38,.55,1.20,1.18,2.15,.38],
 roads:[.16,.38,.16,.64,1.02,2.36,.28],
 freight:[1.04,1.08,.10,1.62,1.42,2.12,.10],
 pedestrians:[1.30,1.36,.10,1.86,1.66,2.42,.12],
 traffic:[.16,.38,.10,.64,1.02,2.36,.10]
};
const roles=['paint','border','road','marker','text','legend','dash','axis','ball'];
function stitch(svg,profile){
 const t=timing[profile],traffic=!['structure','zones'].includes(profile);
 const count={}, vb=svg.viewBox.baseVal, scale=vb.width/1190.55;
 const root=svg.getCTM();
 if(!root||!root.a||!root.d)throw new Error('No SVG view box');
 const inverse=root.inverse(),nodes=[],ns='http://www.w3.org/2000/svg';
 for(const node of svg.querySelectorAll('path,rect,circle,ellipse,line,polyline,polygon,use,text,image')){
  if(node.closest('defs,clipPath,mask,symbol,pattern'))continue;
  const rect=node.getBBox(),matrix=inverse.multiply(node.getCTM());
  const pt=new DOMPoint(rect.x+rect.width/2,rect.y+rect.height/2).matrixTransform(matrix);
  const w=(Math.abs(rect.width*matrix.a)+Math.abs(rect.height*matrix.c))/scale;
  const h=(Math.abs(rect.width*matrix.b)+Math.abs(rect.height*matrix.d))/scale;
  const x=(pt.x-vb.x)/vb.width,y=(pt.y-vb.y)/vb.height;
  const stroke=node.getAttribute('stroke'),dash=node.getAttribute('stroke-dasharray');
  const width=parseFloat(node.getAttribute('stroke-width')||'1');
  const label=node.hasAttribute('data-text')||node.localName==='text'||(node.localName==='use'&&node.getAttribute('href')?.includes('font'));
  const legend=x<.19 && y>.67 && w<210 && h<90;
  let kind=roles.indexOf(node.getAttribute('data-role'));
  if(kind<0){
   if(legend)kind=5;
   else if(label)kind=4;
   else if(node.localName==='image'||node.localName==='use'){
    if(profile==='structure' && (Math.max(w,h)>Math.min(w,h)*4 || Math.max(w,h)<50))kind=7;
    else kind=w+h>100?0:4;
   }
   else if(stroke&&stroke!=='none'){
    if((profile==='freight'||profile==='pedestrians') && width<=3.1)kind=1;
    else if(dash && dash!=='none')kind=6;
    else if(node.localName==='path'&&w+h>75&&width>=2)kind=2;
    else if(traffic&&width>=4&&w+h<48)kind=8;
    else kind=1;
   }else if(w+h>82 || w*h>1200)kind=0;
   else kind=profile==='structure'?7:3;
  }
  let length=0;
  if(kind===2 && node.getTotalLength)length=node.getTotalLength()/scale;
  nodes.push({node,x,y,w,h,kind,width,dash,length,label});
 }
 if(!nodes.length)throw new Error('Empty drawing');
 const origin=new Map();
 for(const o of nodes){
  const {node,kind,width,dash,length,label}=o;
  const n=count[kind]||0;count[kind]=n+1;
  const step=([(profile==='freight'||profile==='pedestrians') ? .045 : .1,.02,.08,.05,.08,.02,traffic ? .016:.03,.024,.05])[kind];
  let d=(t[kind]??(kind===7 ? .42:1.1))+Math.min(n*step,kind===4 ? .95:1.12);
  if(kind===4||kind===5){
   const row=Math.round(o.y*42)+'/'+kind;
   if(origin.has(row))d=origin.get(row);else origin.set(row,d);
  }
  const g=document.createElementNS(ns,'g');
  g.setAttribute('class','da-node da-'+roles[kind]);
  g.style.setProperty('--delay',d.toFixed(3)+'s');
  node.replaceWith(g);g.append(node);
  if(kind===6){
   const seq=(dash||'8 6').split(/[ ,]+/).map(parseFloat).filter(Number.isFinite);
   const period=seq.reduce((a,b)=>a+b,0)*(seq.length%2?2:1)||14;
   node.setAttribute('stroke-dasharray',dash||'8 6');
   node.removeAttribute('stroke-dashoffset');
   g.style.setProperty('--period',period+'px');
   g.style.setProperty('--cycle',Math.max(.38,period/(traffic?16:14)).toFixed(3)+'s');
  }
  if(kind!==2||!length) continue;
  const duration=profile==='traffic' ? .78:Math.min(1.45,Math.max(.55,length/540));
  const clone=traffic && node.localName==='path'&&length>90&&!node.getAttribute('d').includes('M0 0H0Z')?node.cloneNode(false):null;
  node.setAttribute('pathLength','100');
  node.classList.add('da-road');
  g.classList.remove('da-road');
  g.style.setProperty('--duration',duration.toFixed(3)+'s');
  if(clone){
   clone.removeAttribute('id');clone.removeAttribute('pathLength');
   clone.setAttribute('class','da-tracer');
   if(profile==='traffic'){
    // Same approved path, three independent repeating layers: wave, wake, spark.
    for(const [seq,cycle,weight,alpha,offset] of [
     ['96 120',1.85,.94,.18,0],['54 162',1.85,.68,.25,26],
     ['48 60',1.05,.42,.24,0],['2 106',1.05,.68,.8,46],
     ['.9 107.1',1.05,.48,.68,35],['.5 107.5',1.05,.36,.48,24],
     ['.3 107.7',1.05,.24,.4,14],['.2 107.8',1.05,.16,.25,5],
     ['.5 53.5',.76,.36,.95,20]
    ]){
     const line=clone.cloneNode(false);
     line.style.setProperty('--period',(cycle===1.85?216:108)+'px');
     line.style.setProperty('--cycle',cycle+'s');
     line.style.setProperty('--delay',(d+duration*.84)+'s');
     line.style.setProperty('--start',-offset+'px');
     line.style.strokeOpacity=alpha;line.style.strokeLinecap='round';
     line.setAttribute('stroke-dasharray',seq);
     line.setAttribute('stroke-width',width*weight);
     g.after(line);
    }
    continue;
   }
   if(profile==='freight'){
    clone.style.setProperty('--period','16px');
    clone.style.setProperty('--cycle','.8s');
    clone.style.setProperty('--delay',(d+duration*.84)+'s');
    clone.setAttribute('stroke-dasharray','8 8');
    clone.setAttribute('stroke-width',width*.72);
    g.after(clone);
    continue;
   }
   const period=Math.max(11,Math.min(28,width*2.6));
   clone.style.setProperty('--period',period+'px');
   clone.style.setProperty('--delay',(d+duration*.84).toFixed(3)+'s');
   clone.setAttribute('stroke-dasharray',period/3+' '+period*2/3);
   clone.setAttribute('stroke-width',width*.56);
   g.after(clone);
  }
 }
}
for(const box of document.querySelectorAll('#deck .da-stage')){
 const slide=box.closest('.slide'),svg=box.querySelector('svg.da-vector'),bar=box.querySelector('.da-controls');
 const buttons=[...bar.querySelectorAll('[data-da-select]')];
 const toggle=bar.querySelector('[data-da-toggle]');
 const frames=[...box.querySelectorAll('.da-frame>img')];
 let ticket=0,prepared=false,failed=false;
 function reset(){
  box.classList.remove('da-ready','da-selected');
  frames.forEach(el=>el.classList.remove('da-choice'));
  box.dataset.layers=box.dataset.auto;
  if(toggle)toggle.setAttribute('aria-pressed',String(box.dataset.layers==='on'));
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.daSelect===box.dataset.finish)));
 }
 async function entered(){
  const id=++ticket;reset();
  if(failed){box.dataset.layers='on';return;}
  if(!slide.classList.contains('active'))return;
  try{
   await Promise.all(frames.map(im=>im.decode()));
   if(id!==ticket||box.classList.contains('da-selected'))return;
   if(svg&&!prepared){stitch(svg,box.dataset.profile);prepared=true;}
   box.classList.add('da-ready');
  }catch(err){
   if(ticket!==id)return;
   failed=true;box.classList.add('da-failed');box.dataset.layers='on';box.classList.remove('da-ready');
   console.warn('Diagram fallback',slide.dataset.pageId,err);
  }
 }
 for(const type of ['pointerdown','touchstart','keydown','click'])bar.addEventListener(type,e=>e.stopPropagation());
 buttons.forEach(b=>b.addEventListener('click',()=>{
  box.classList.add('da-selected');
  frames.forEach((im,i)=>im.classList.toggle('da-choice',i===+b.dataset.daSelect));
  buttons.forEach(k=>k.setAttribute('aria-pressed',String(k===b)));
 }));
 toggle?.addEventListener('click',()=>{
  box.dataset.layers=box.dataset.layers==='on'?'off':'on';
  toggle.setAttribute('aria-pressed',String(box.dataset.layers==='on'));
 });
 let active=slide.classList.contains('active');
 new MutationObserver(()=>{
  if(active!==slide.classList.contains('active')){active=!active;entered();}
 }).observe(slide,{attributes:true,attributeFilter:['class']});
 entered();
}
})();
