const tab=await openDoc('pcb');
requireOK(!(await eda.pcb_PrimitivePour.getAll()).length,'pre-existing copper zones');
const e=cfg.edgeMil,mid=cfg.splitGapMil/2,layout=await snapshot();
netcheck(layout);
for(const [i,g] of cfg.groups.entries()){
 const a=i===0?e:800+mid,b=i===0?800-mid:1600-e;
 for(const layer of [15,16,2,1]){
   const poly=eda.pcb_MathPolygon.createPolygon(['R',a,1000-e,b-a,1000-2*e,0,0]);
   const net=layout[g.port].pins[1][1];
   requireOK(await eda.pcb_PrimitivePour.create(net,layer,poly,'solid',false,net+'_L'+layer,i,8,false),'pour creation failed');
 }
}
const rebuilt=await eda.pcb_PrimitivePour.rebuildAllCopperRegions();await pause(800);
const ratlines=await rats(),fills=(await eda.pcb_PrimitivePoured.getAll()).length;
await eda.pcb_Layer.selectLayer(15);
const image=await photo(tab);
requireOK(ratlines===0 && fills===8 && rebuilt?.length===8,'incomplete fills or remaining rats');
await eda.pcb_Layer.selectLayer(1);
return {ratlines,fills,rebuilt:rebuilt?.length,image,msg:'四层分区铺铜 · '+fills+' 块填充 · 剩余飞线 '+ratlines};
