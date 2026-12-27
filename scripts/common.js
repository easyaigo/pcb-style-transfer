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
 if(mode==='sch')await editor.zoomToAllPrimitives(tab);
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
