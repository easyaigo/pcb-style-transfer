await openDoc('sch');
const ercErrors=await eda.sch_Drc.check(true,false,true),erc=await eda.sch_Drc.check(true,false,false);
const tab=await openDoc('pcb');
const d=await audit();
const error=!erc||ercErrors.length||fail(d);
const gerber=error?null:await b64(await eda.pcb_ManufactureData.getGerberFile('TwinQuartz',false,'mm'));
return {...d,erc,ercErrors,gerber,msg:'重开 · ERC '+ercErrors.length+' 项 · DRC '+d.issues.length+' 项 · 飞线 '+d.ratlines,image:await photo(tab),error:error?'reopened board failed checks':null};
