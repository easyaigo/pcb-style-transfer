const tab=await openDoc('pcb');
requireOK(!(await comps()).length && !(await tracks()).length &&
          !(await eda.pcb_PrimitivePour.getAll()).length,'board must be empty');
const imported=await eda.pcb_Document.importChanges(undefined,true);
await pause(650);
const layout=await snapshot(),count=Object.keys(layout).length,ratlines=await rats();
// Only this template has the following pin pitches. Fail if the match is ambiguous.
function identify(names,pitch) {
 const refs=Object.entries(layout).filter(([ref,c])=>{
  const p=c.pins;
  if (p.length!==names.length || !p.every((v,i)=>v[1]===names[i])) return false;
  return p.slice(1).every((v,i)=>Math.abs(Math.hypot(v[2]-p[i][2],v[3]-p[i][3])-pitch)<.01);
 }).map(([ref])=>ref);
 requireOK(refs.length===1,'role match failed '+names.join('/')+' '+pitch+' mil');
 return refs[0];
}
for(const g of cfg.groups){
 const i='IN_'+g.domain,o='OUT_'+g.domain,r='GND_'+g.domain;
 const roles={port:identify([i,r,o],100),crystal:identify([i,o],192),
              bias:identify([i,o],300),caps:[identify([i,r],100),identify([o,r],100)]};
 for (const key of Object.keys(roles)) {
  if(g[key]!==undefined)requireOK(JSON.stringify(roles[key])===JSON.stringify(g[key]),'role conflict '+key);
  g[key]=roles[key];
 }
}
const nets=netcheck(layout);
const stackup=await eda.pcb_Layer.getStackup(),layers=await signals();
const stack=stackup.layers.filter(l=>l.kind==='copper').map(l=>l.layerId);
requireOK(stack.join()==='1,15,16,2' && layers.length===4 && stack.every(i=>layers.includes(i)),'stack mismatch');
return {msg:count+' 个元件 · 22 焊盘 · 6 网 · '+ratlines+' 条飞线',layout,count,ratlines,nets,imported,
        groups:cfg.groups,layers,stackup,image:await photo(tab,'all'),
        error:!imported||count!==10||ratlines!==16?'unexpected import':null};
