const tab=await openDoc('pcb'),layout=await snapshot(),nets=netcheck(layout);
requireOK((await tracks()).length===0,'pre-existing tracks');
const before=await rats();
async function segment(net,a,b){
 const [x,y]=a,[u,v]=b;
 if(x===u&&y===v)return;
 requireOK(x===u||y===v||Math.abs(x-u)===Math.abs(y-v),'non-45 segment');
 const wire=await eda.pcb_PrimitiveLine.create(net,1,x,y,u,v,cfg.trackMil,false);
 requireOK(wire,'route creation failed');
}
async function trace(net,pa,pb){
 requireOK(pa[1]===net&&pb[1]===net,'cross-net route blocked');
 const [,,x,y]=pa,[,,u,v]=pb;
 const dx=u-x;
 requireOK(Math.abs(dx)<v-y,'outside routing corridor');
 const y0=y+Math.floor((v-y-Math.abs(dx))/2);
 const pts=[[x,y],[x,y0],[u,y0+Math.abs(dx)],[u,v]];
 if(!dx)return segment(net,[x,y],[u,v]);
 for(let j=1;j<pts.length;j++)await segment(net,pts[j-1],pts[j]);
}
for(const g of cfg.groups){
 for(const i of [0,1]){
  const pads=[layout[g.port].pins[2*i],layout[g.caps[i]].pins[0],layout[g.crystal].pins[i],layout[g.bias].pins[i]];
  for(let j=1;j<pads.length;j++)await trace(pads[0][1],pads[j-1],pads[j]);
 }
}
const after=await rats(),lines=await tracks(),vias=(await eda.pcb_PrimitiveVia.getAll()).length;
const lengthMM=lines.reduce((v,[n,l,x,y,u,w])=>v+Math.hypot(x-u,y-w),0)*.0254;
const error=after!==4||vias!==0||!lines.length||lines.some(l=>l[1]!==1);
return {msg:'顶层 '+lines.length+' 段 · '+vias+' 过孔 · 飞线 '+before+' → '+after,lines,lengthMM,after,before,vias,image:await photo(tab),error:error?'route audit failed':null};
