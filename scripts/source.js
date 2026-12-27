const tab=await openDoc('sch');
const all=await eda.sch_PrimitiveComponent.getAll();
const issues=await eda.sch_Drc.check(true,false,true),erc=await eda.sch_Drc.check(true,false,false);
let image=null,renderError=null;
try {
 const projectId=(await eda.dmt_Project.getCurrentProjectInfo()).uuid;
 const rr=await eda.sch_Document.renderRegion({projectId,schematicName:"Schematic1",pageName:"P1",region:{minX:-15,minY:-10,maxX:1185,maxY:835},format:'png',width:1800});
 if(rr.ok)image=await b64(rr.value);else renderError=rr.error?.code;
}catch(e){renderError=String(e)}
if(!image)image=await photo(tab,'sch');
return {msg:'原理图 · 严格 ERC '+issues.length+' 项',erc,issues,renderError,image,error:!erc||issues.length?'ERC failed':null};
