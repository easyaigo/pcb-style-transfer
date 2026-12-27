const tab=await openDoc('pcb');
requireOK((await comps()).length===0,'board must be empty');
const imported=await eda.pcb_Document.importChanges(undefined,true);await pause(650);
const layout=await snapshot(),count=Object.keys(layout).length,ratlines=await rats(),nets=netcheck(layout);
const stackup=await eda.pcb_Layer.getStackup(),layers=await signals();
return {msg:count+' 个元件 · 22 焊盘 · 6 网 · '+ratlines+' 条飞线',layout,count,ratlines,nets,imported,layers,stackup,image:await photo(tab,'all'),error:!imported||count!==10||ratlines!==16?'unexpected import':null};
