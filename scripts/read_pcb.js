// 只在本次任务的副本会话中打开文档和查询。没有保存、重铺或改图操作。
const editor = eda.dmt_EditorControl, pc = eda.pcb_PrimitiveComponent;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
async function activate(obj) {
  const tab = (await editor.openDocument(obj.uuid)) || obj.uuid;
  await editor.activateDocument(tab);
  if (!await editor.waitForDocumentReady(tab, 45000)) throw Error('文档未就绪');
  await pause(450);
}
function fields(obj, keys) {
  return Object.fromEntries(keys.split(' ').map(k => [k, obj['getState_' + k]()]));
}
function pad(p) {
  return fields(p, 'PadNumber Net X Y Rotation Layer Pad Hole Metallization');
}
async function checks(api) {
  const issues = await api.check(true, false, true);
  const ok = await api.check(true, false, false);
  if (!Array.isArray(issues) || typeof ok !== 'boolean') throw Error('检查未返回可核验的结果');
  return {issues, ok};
}
if (!await eda.dmt_Project.waitForReady(undefined, 42000)) throw Error('工程未就绪');
const boards = await eda.dmt_Pcb.getAllPcbsInfo(), key = __CLI__.args.pcb;
const choices = boards.filter(b => !key || [b.name, b.title, b.uuid].includes(key));
if (choices.length !== 1) {
  throw Error('请用 --pcb 指定唯一板名或 UUID。候选 ' +
    boards.map(b => (b.name || b.title) + ' ' + b.uuid).join(', '));
}
const erc = [];
for (const page of await eda.dmt_Schematic.getAllSchematicPagesInfo()) {
  await activate(page);
  const response = await checks(eda.sch_Drc);
  const ids = new Set(response.issues.flatMap(m => (m.primitives || []).map(o => o.primitiveId)));
  const items = [];
  if (ids.size) {
    for (const c of await eda.sch_PrimitiveComponent.getAll()) {
      const primitiveId = c.getState_PrimitiveId();
      if (!ids.has(primitiveId)) continue;
      const item = {primitiveId};
      for (const k of ['Designator', 'ManufacturerId', 'SupplierId']) {
        if (typeof c['getState_' + k] === 'function') item[k] = c['getState_' + k]();
      }
      items.push(item);
    }
  }
  erc.push({name: page.name || page.title, uuid: page.uuid, items, ...response});
}
await activate(choices[0]);
const layout = Object.create(null), warnings = new Set();
for (const c of await pc.getAll()) {
  const ref = c.getState_Designator(), id = c.getState_PrimitiveId();
  if (!ref || layout[ref]) throw Error('位号为空或重复，无法唯一定位 ' + ref);
  const item = fields(c, 'X Y Layer Rotation PrimitiveLock AddIntoBom SupplierId');
  for (const k of ['ManufacturerId', 'Name']) {
    if (typeof c['getState_' + k] === 'function') item[k] = c['getState_' + k]();
  }
  item.pins = (await pc.getAllPinsByPrimitiveId(id)).map(pad);
  try {
    item.bbox = await eda.pcb_Primitive.getPrimitivesBBox([id]);
  } catch (e) { warnings.add('当前版本未提供图元包围框'); }
  layout[ref] = item;
}
const pads = (await eda.pcb_PrimitivePad.getAll()).map(pad);
// A component pin object can report a nominal drill. Use the matching PCB pad for drills.
for (const c of Object.values(layout)) {
  for (const p of c.pins.filter(p => p.Layer === 12)) {
    const actual = pads.filter(a => a.X === p.X && a.Y === p.Y && a.Layer === p.Layer && a.Net === p.Net);
    if (actual.length === 1) {
      p.Hole = actual[0].Hole;
      p.Metallization = actual[0].Metallization;
    } else {
      p.Hole = null;
      p.Metallization = false;
      warnings.add('部分通孔焊盘无法唯一匹配，未推断跨层连接');
    }
  }
}
const stack = await eda.pcb_Layer.getStackup();
const copper_layers = stack.layers.filter(l => l.kind === 'copper').map(l => l.layerId);
if (!copper_layers.length) throw Error('无法识别叠层');
const lines = (await eda.pcb_PrimitiveLine.getAll()).filter(l => copper_layers.includes(l.getState_Layer()))
  .map(l => [l.getState_Net(), l.getState_Layer(), l.getState_StartX(), l.getState_StartY(),
    l.getState_EndX(), l.getState_EndY(), l.getState_LineWidth()]);
const vias = [], other_vias = [];
for (const v of await eda.pcb_PrimitiveVia.getAll()) {
  const row = [v.getState_Net(), v.getState_X(), v.getState_Y(), v.getState_HoleDiameter(), v.getState_Diameter()];
  const type = v.getState_ViaType?.();
  if (type === 0) vias.push(row);
  else other_vias.push([...row, type]);
}
if (other_vias.length) warnings.add('存在未纳入路径计算的非普通或未知类型过孔');
const pours = (await eda.pcb_PrimitivePour.getAll()).map(p => fields(p, 'Layer Net PourName'));
const drc = await checks(eda.pcb_Drc);
await pause(700);
const r = await eda.pcb_Document.getRatlines({limit: 1000});
if (!Number.isInteger(r.total) || r.total < 0) throw Error('飞线计数不可用');
return {schema: 1, unit: 'mil', pcb: choices[0].name || choices[0].title || choices[0].uuid,
  layout, pads, lines, vias, other_vias, pours, copper_layers, erc, issues: drc.issues,
  passed: drc.ok, ratlines: r.total, warnings: [...warnings]};
