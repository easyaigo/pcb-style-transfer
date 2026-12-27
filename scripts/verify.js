const tab=await openDoc('pcb');
const d=await audit();
requireOK(!fail(d),"pre-save validation failed");
const saved=await eda.pcb_Document.save();await pause(600);
return {...d,saved,msg:'保存检查 · DRC '+d.issues.length+' 项 · 飞线 '+d.ratlines,image:await photo(tab),error:!saved||fail(d)?'pre-save validation incomplete':null};
