// This module is prepended to each stage by run.py.
const cfg=__CLI__.args, pause=ms=>new Promise(r=>setTimeout(r,ms)), editor=eda.dmt_EditorControl;
function requireOK(ok,txt){if(!ok)throw Error(txt)}
async function openDoc(kind){
 const ready=await eda.dmt_Project.waitForReady(undefined,35000);
 requireOK(ready,'project readiness timed out');
 const docs=kind==='sch'?await eda.dmt_Schematic.getAllSchematicPagesInfo():await eda.dmt_Pcb.getAllPcbsInfo();
 requireOK(docs?.length===1,'Expected a single document, found '+docs?.length);
 const tab=await editor.openDocument(docs[0].uuid);
 await editor.activateDocument(tab||docs[0].uuid);
 requireOK(await editor.waitForDocumentReady(tab||docs[0].uuid,40000),'document not ready');
 await pause(320);return tab;
}
async function b64(file){
 const a=new Uint8Array(await file.arrayBuffer());let s='';
 for(let n=0;n<a.length;n+=8192)s+=String.fromCharCode(...a.subarray(n,n+8192));return btoa(s);
}
async function photo(tab,mode='pcb'){
 if(mode==='sch')await editor.zoomToRegion(-20,1190,850,-20,tab);
 else if(mode==='pcb')await eda.pcb_Document.zoomToBoardOutline();
 else await editor.zoomToAllPrimitives(tab);
 await pause(700);
 const im=await editor.getCurrentRenderedAreaImage(tab);
 return im?await b64(im):null;
}
const comps=()=>eda.pcb_PrimitiveComponent.getAll();
async function snapshot(){
 let layout={};
 for(const c of await comps()){
 const des=c.getState_Designator(), ps=await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId());
 layout[des]={x:c.getState_X(),y:c.getState_Y(),angle:c.getState_Rotation(),fixed:c.getState_PrimitiveLock(),pins:ps.map(p=>[p.getState_PadNumber(),p.getState_Net(),p.getState_X(),p.getState_Y()]).sort()};
 }
 return layout;
}
async function rats(){await pause(500);return (await eda.pcb_Document.getRatlines({limit:200})).total}
async function boardCheck(){const issues=await eda.pcb_Drc.check(true,false,true),drc=await eda.pcb_Drc.check(true,false,false);return {issues,drc,ratlines:await rats()}}
function netcheck(layout){
 const mapping={};let count=0;
 for(const g of cfg.groups){
   const [ip,ground,op]=layout[g.port].pins.map(p=>p[1]);
   requireOK(ip==='IN_'+g.domain && op==='OUT_'+g.domain && ground==='GND_'+g.domain,'header net mismatch');
   for(const [des,nets] of [[g.crystal,[ip,op]],[g.bias,[ip,op]],[g.caps[0],[ip,ground]],[g.caps[1],[op,ground]],[g.port,[ip,ground,op]]]){
     const pins=layout[des].pins;requireOK(pins.length===nets.length,'pad count unexpected');
     for(const [idx,n] of nets.entries()){
       requireOK(pins[idx][0]===String(idx+1) && pins[idx][1]===n,'net mismatch '+des+' pin '+(idx+1));
       (mapping[n]??=[]).push(des+'.'+(idx+1));count++;
     }
   }
 }
 requireOK(count===22 && Object.keys(mapping).length===6 && Object.keys(layout).length===10,'unexpected pin map');
 return mapping;
}
const signals=async()=>(await eda.pcb_Layer.getAllLayers()).filter(l=>l.type==='SIGNAL'&&l.layerStatus===1).map(l=>l.id);
async function tracks(){
 const result=[];
 for(const l of await eda.pcb_PrimitiveLine.getAll()) {
  if(![1,2,15,16].includes(l.getState_Layer()))continue;
  result.push([l.getState_Net(),l.getState_Layer(),l.getState_StartX(),l.getState_StartY(),l.getState_EndX(),l.getState_EndY(),l.getState_LineWidth()]);
 }
 return result.sort();
}
async function audit(){
 const layout=await snapshot(),nets=netcheck(layout),lines=await tracks();
 const pours=(await eda.pcb_PrimitivePour.getAll()).map(p=>[p.getState_Net(),p.getState_Layer(),p.getState_ComplexPolygon()]).sort();
 const vias=(await eda.pcb_PrimitiveVia.getAll()).length;
 return {layout,nets,lines,pours,vias,filled:(await eda.pcb_PrimitivePoured.getAll()).length,layers:await signals(),stack:(await eda.pcb_Layer.getStackup()).layers.filter(l=>l.kind==='copper').map(l=>l.layerId),...await boardCheck()};
}
function fail(d){
 return !d.drc||d.issues.length||d.ratlines!==0||d.stack.join()!=='1,15,16,2'||d.pours.length!==8||d.filled<8||d.vias!==0||!d.lines.length||!cfg.groups.every(g=>d.layout[g.port].fixed);
}
