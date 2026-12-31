"""Compare only corresponding pads. Refuse different netlists and unknown coordinate units."""
from math import dist, hypot, isfinite
from route_metrics import MM
from mount_review import module_frame


def signature(d):
    legacy = 'unit' not in d and all(k in d for k in ('stack', 'rules', 'outline', 'r'))
    if not legacy and d.get('unit') != 'mil':
        raise ValueError('对照快照单位不明确')
    layers = d.get('copper_layers') or [k['layerId'] for k in d['stack']['layers'] if k['kind'] == 'copper']
    entries = {}
    for ref, part in d['layout'].items():
        nets = sorted((str(p['PadNumber']), p.get('Net') or '') for p in part['pins'])
        entries[ref] = (part.get('SupplierId'), part.get('AddIntoBom'), nets)
    return layers, entries


def single_pad(d, key):
    ref, pin = key.rsplit('.', 1)
    matches = [p for p in d['layout'][ref]['pins'] if str(p['PadNumber']) == pin]
    if len(matches) != 1:
        raise ValueError('对照引脚无法唯一定位')
    return matches[0]['X'], matches[0]['Y']


def totals(d, layers):
    lengths = [hypot(x-u, y-v) for _, layer, x, y, u, v, _ in d['lines'] if layer in layers]
    if not all(isfinite(n) for n in lengths):
        raise ValueError('坐标无效')
    return dict(lines_mm=round(sum(lengths)*MM, 3), vias=len(d['vias']) + len(d.get('other_vias', [])))


def hole_change(d, other, card):
    """Compare signed edge clearances along the normal, not the screw head."""
    hole = card.get('hole')
    if not hole or not card.get('pins'):
        return
    ref = card['pins'][0].rsplit('.', 1)[0]
    original, candidate = d['layout'][ref], other['layout'][ref]
    if module_frame(original, hole) is None:
        return
    same = [p for p in other.get('pads', []) if p.get('Metallization') is False
            and all(p.get(k) == hole[k] for k in ('X', 'Y', 'Hole'))]
    if len(same) != 1:
        return
    # Legacy snapshots omit manufacturer part. The full signature already checked
    # part supplier code and every pad net. Keep the inference visible.
    assumed = 'ManufacturerId' not in candidate
    if assumed:
        candidate = dict(candidate, ManufacturerId=original['ManufacturerId'])
    result = dict(ref=ref, same_sku_assumption=assumed)
    for name, c in [('current', original), ('other', candidate)]:
        point = module_frame(c, hole)
        if not point:
            return
        x, y = point
        if not 0 <= x <= 7.62 or y < 0:
            return
        result[name] = round(y - 5.30 - hole['Hole'][1]*MM/2, 4)
    dx, dy = candidate['X']-original['X'], candidate['Y']-original['Y']
    result['dx_mm'], result['dy_mm'] = round(dx*MM, 4), round(dy*MM, 4)
    result['companions'] = []
    if (dx or dy) and original['Rotation'] == candidate['Rotation']:
        for key, part in d['layout'].items():
            v = other['layout'][key]
            if (key != ref and v['Layer'] == part['Layer'] and v['Rotation'] == part['Rotation']
                    and abs(v['X']-part['X']-dx) < .01 and abs(v['Y']-part['Y']-dy) < .01):
                result['companions'].append(key)
    return result


def compare(d, other, cards, label):
    first, second = signature(d), signature(other)
    if first != second:
        raise ValueError('对照板的叠层、位号、供应商编号、实装标志或引脚网络不同，拒绝混比')
    changes = []
    for card in cards:
        for m in card.get('measurements', []):
            a, z = m['src'], m['dst']
            def length(x):
                n = dist(single_pad(x, a), single_pad(x, z)) * MM
                if not isfinite(n):
                    raise ValueError('焊盘位置无效')
                return round(n, 5)
            changes.append(dict(src=a, dst=z, current=length(d), other=length(other)))
    holes = [h for h in (hole_change(d, other, c) for c in cards) if h]
    return dict(label=label, holes=holes, current=totals(d, first[0]), other=totals(other, first[0]),
                distances=changes, metric='pad_center_mm')
