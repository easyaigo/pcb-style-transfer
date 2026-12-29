// Optional negative test on this new, isolated design only. Never save a live fault.
const tab=await openDoc('pcb');
const clean=await audit();
requireOK(!fail(clean),'cannot test on a failing board');
const [s,t]=clean.layout[cfg.groups[0].port].pins;
requireOK(s[1]!==t[1] && s[3]===t[3] && t[2]-s[2]===100,'unexpected test pair');
let fault,observed,image,removed;
try {
 fault=await eda.pcb_PrimitiveLine.create(s[1],1,s[2],s[3],t[2],t[3],cfg.trackMil,false);
 requireOK(fault,'test line not created');
 await eda.pcb_PrimitivePour.rebuildAllCopperRegions();await pause(600);
 observed=await boardCheck();image=await photo(tab);
} finally {
 if(fault){
  removed=await eda.pcb_PrimitiveLine.delete(fault.getState_PrimitiveId());
  await eda.pcb_PrimitivePour.rebuildAllCopperRegions();await pause(650);
 }
}
const restored=await audit();
const stable=['lines','nets','layout','pours','vias','stack'].every(k=>JSON.stringify(clean[k])===JSON.stringify(restored[k]));
// Never continue to save on an unrelated clearance error.
const items=observed.issues.flatMap(g=>g.list?.flatMap(k=>k.list || []) || []);
let sawPad=false;
const exact=items.every(v=>{
 const pair=Object.fromEntries([v.obj1,v.obj2].map(o=>[o.typeName,o.suffix]));
 if(pair['TH Pad'])sawPad=true;
 return v.errorType==='Clearance Error' && v.layer==='Top Layer'
   && pair.Track?.startsWith('(IN_A): ')
   && (pair['TH Pad']||pair.Hole)==='(GND_A): '+cfg.groups[0].port+'_2'
   && v.explanation?.param?.minDistance==='0mil';
});
const ok=exact && sawPad && observed.issues.every(g=>g.name==='Clearance Error') && observed.issues.length>0 && observed.drc===false && removed && stable && !fail(restored);
return {observed,image,removed,stable,restored,expectedPair:[s[1],t[1]],msg:'试错 · DRC '+observed.issues.length+' 项 · 撤销测试线后 '+restored.issues.length+' 项',error:ok?null:'fault or recovery unverified'};
