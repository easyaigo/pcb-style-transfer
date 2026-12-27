const tab=await openDoc('sch');
const all=await eda.sch_PrimitiveComponent.getAll();
const issues=await eda.sch_Drc.check(true,false,true),erc=await eda.sch_Drc.check(true,false,false);
return {msg:'原理图 · '+all.length+' 个对象 · 严格 ERC '+issues.length+' 项',erc,issues,image:await photo(tab,'sch')};
