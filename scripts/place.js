const tab=await openDoc('pcb'), all=await comps(), index=Object.fromEntries(all.map(c=>[c.getState_Designator(),c]));
const old=await snapshot();netcheck(old);
const expected={}, loadY=cfg.loadYMil??340;
async function move(ref,x,y,angle=0,lock=false){
 const c=index[ref]; requireOK(c&&!c.getState_PrimitiveLock(),'missing or locked '+ref);
 await eda.pcb_PrimitiveComponent.modify(c.getState_PrimitiveId(),{x,y,rotation:angle,primitiveLock:lock});
 expected[ref]=[x,y,angle,lock];
}
for(const g of cfg.groups)await move(g.port,g.center,160,0,true);
const anchor=await snapshot();
for(const g of cfg.groups){
 const x=g.center, compact=cfg.style;
 await move(g.crystal,x,535);
 await move(g.bias,x,760);
 for(let j=0;j<2;j++)await move(g.caps[j],x+(j?1:-1)*(compact?150:240),compact?loadY:300,j?0:180);
}
for(const g of cfg.groups){
 const x=g.center;
 const labels=[[g.port,x-225,160],[g.crystal,x-280,535],[g.bias,x-234,760],[g.caps[0],x-(cfg.style?305:240),cfg.style?loadY:392],[g.caps[1],x+(cfg.style?305:240),cfg.style?loadY:392]];
 for(const [ref,tx,ty] of labels){
  const attrs=await eda.pcb_PrimitiveAttribute.getAll(index[ref].getState_PrimitiveId());
  for(const a of attrs.filter(a=>a.getState_Key()==='Designator')){
   await eda.pcb_PrimitiveAttribute.modify(a.getState_PrimitiveId(),{x:tx,y:ty,rotation:0,alignMode:5,fontSize:32,lineWidth:5});
  }
 }
 for(const [y,s,h] of [[902,'QUARTZ   /   '+g.domain,48],[58,'IN    G    OUT',32]])
 await eda.pcb_PrimitiveString.create(3,x,y,s,'default',h,6,5,0,false,0,false,true);
}
await pause(250);
const layout=await snapshot(),nets=netcheck(layout);
for(const [id,[x,y,a,lock]] of Object.entries(expected)){
 const u=layout[id];requireOK(Math.abs(u.x-x)<0.01&&Math.abs(u.y-y)<.01&&(u.angle+360)%360===a&&u.fixed===lock,'placement failed '+id+JSON.stringify(u));
}
for(const g of cfg.groups)requireOK(JSON.stringify(anchor[g.port])===JSON.stringify(layout[g.port]),'locked header moved');
const ratlines=await rats();
return {msg:'锁定两组接口 · '+(cfg.style?'对齐信号焊盘，缩短晶体支路':'对照组采用宽松间距'),layout,nets,ratlines,image:await photo(tab)};
