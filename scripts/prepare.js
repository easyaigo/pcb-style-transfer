const tab=await openDoc('pcb');
requireOK((await comps()).length===0,'board must be empty');
const stack=await eda.pcb_Layer.setTheNumberOfCopperLayers(4);
const imported=await eda.pcb_Document.importChanges(undefined,true);await pause(650);
const layout=await snapshot(),count=Object.keys(layout).length,ratlines=await rats();
return {msg:'已从原理图导入 '+count+' 个元件 · '+ratlines+' 条飞线',layout,count,ratlines,imported,stack,stackup:await eda.pcb_Layer.getStackup(),image:await photo(tab,'all'),error:count!==10?'unexpected component count':null};
