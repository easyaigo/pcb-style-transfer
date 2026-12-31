"""Resolve roles by manufacturer part and present pin nets, never by a saved board's designators."""
from collections import defaultdict
import re

from route_metrics import Routes

ST = 'https://www.st.com/resource/en/datasheet/stm32f407zg.pdf'
TI = 'https://www.ti.com/lit/ds/symlink/tps54160.pdf#page=43'
ESD = 'https://www.st.com/resource/en/datasheet/usblc6-2.pdf'


class Board:
    def __init__(self, snapshot, grid=False):
        self.grid = grid
        if grid:
            lines = snapshot['lines']
            if not lines or any(abs((line[i]-lines[0][i % 2 + 2])/4 -
                                    round((line[i]-lines[0][i % 2 + 2])/4)) > 1e-6
                                for line in lines for i in range(2, 6)):
                raise ValueError('非空线段的端点未对齐同一 4 mil 网格，不能进行网格补偿')
        self.d = snapshot
        self.parts = snapshot['layout']
        self.routes = Routes(snapshot)
        self.by_net = defaultdict(list)
        self.pad = {}
        self.ambiguous = set()
        for ref, c in self.parts.items():
            for p in c['pins']:
                alias = ref + '.' + str(p['PadNumber'])
                if len(self.routes.pins[alias]) != 1:
                    self.ambiguous.add(p.get('Net'))
                    continue
                self.pad[alias] = p
                if p.get('Net'):
                    self.by_net[p['Net']].append(alias)

    def net(self, alias):
        return self.pad.get(alias, {}).get('Net') or None

    def find(self, part, code):
        return sorted(ref for ref, c in self.parts.items()
                      if c.get('ManufacturerId') == part and c.get('SupplierId') == code
                      and c.get('AddIntoBom') is True)

    def targets(self, alias, family):
        if self.net(alias) in self.ambiguous:
            return []
        return sorted(k for k in self.by_net.get(self.net(alias), [])
                      if re.fullmatch(family + r'[0-9]+', k.rsplit('.', 1)[0], re.I)
                      and k.rsplit('.', 1)[0] != alias.rsplit('.', 1)[0]
                      and self.parts[k.rsplit('.', 1)[0]].get('AddIntoBom') is True)

    def measure(self, a, b):
        return dict(src=a, dst=b, **self.routes.path(a, b, grid=self.grid))

    def only(self, alias, family):
        hits = self.targets(alias, family)
        return self.measure(alias, hits[0]) if len(hits) == 1 else None


def describe(row):
    ends = row['src'] + ' → ' + row['dst']
    if row.get('mode') == 'grid_terminal':
        ends += '（含端点补偿 %.3f mm）' % row['added_mm']
    if row['path_mm'] is not None:
        return '%s 直距 %.2f，走线 %.2f mm，%d 孔' % (
            ends, row['direct_mm'], row['path_mm'], row['vias'])
    if row['direct_mm'] is not None:
        return '%s 直距 %.2f mm，显式路径待核' % (ends, row['direct_mm'])
    return ends + ' 引脚或网络待核'


def card(title, rows, trap, action, reference, level='布局复核'):
    return dict(level=level, title=title, measurements=rows,
                proof='。'.join(describe(m) for m in rows) + '。',
                pins=list(dict.fromkeys(x for m in rows for x in (m['src'], m['dst']))),
                trap=trap, action=action, reference=reference)


def lead_side(b, ref, key):
    """Closest side of the pad array, in the board view with +Y upwards."""
    pads = b.parts[ref]['pins']
    x, y = b.pad[key]['X'], b.pad[key]['Y']
    edges = [(abs(x-min(p['X'] for p in pads)), '左'),
             (abs(x-max(p['X'] for p in pads)), '右'),
             (abs(y-min(p['Y'] for p in pads)), '下'),
             (abs(y-max(p['Y'] for p in pads)), '上')]
    best, second = sorted(edges)[:2]
    if second[0] - best[0] < 1:
        return '该脚所在边'
    return ref + ' 的' + best[1] + '边（板图 Y 轴向上）'


def pin_cards(b):
    cards = []
    for u in b.find('STM32F407ZGT6TR', 'C1340481'):
        for pin in ('106', '71'):
            a = u + '.' + pin
            cap = b.only(a, 'C')
            if not cap or len(b.by_net[b.net(a)]) != 2:
                continue
            ref = cap['dst'].rsplit('.', 1)[0]
            cards.append(card(ref + ' 与 ' + a + ' 的 VCAP 通路', [cap],
                '按电容排得整齐或离芯片中心近来打分，看不见真正的供电引脚。',
                '先试把 ' + ref + ' 放到 ' + lead_side(b, u, a) + '的管脚外侧，电容端朝向 ' + a + '。'
                '连同接地端一起缩短，检查附近走线和焊接间距，实测上电与负载变化时的电压。',
                ST))
            cards[-1]['scope'] = 'vcap'
            cards[-1]['risk'] = '供电支路与返回路径过长可能增加寄生电感，增加瞬态压降。没有实测数据，不能认定已经复位。'
        for name, pair in [('高速晶体', ('23', '24')), ('低速晶体', ('8', '9'))]:
            ends = [u + '.' + i for i in pair]
            crystals = [b.only(a, '(?:X|Y)') for a in ends]
            if not all(crystals) or len({m['dst'].rsplit('.', 1)[0] for m in crystals}) != 1:
                continue
            if len({b.net(a) for a in ends}) != 2:
                continue
            loads = [b.only(a, 'C') for a in ends]
            cards.append(card(u + ' · ' + name + '与负载支路',
                crystals + [m for m in loads if m],
                '晶体中心贴着 MCU 就判优，漏掉负载电容支路绕行和换层。',
                '以两只振荡脚为起点，先排晶体，再让对应负载电容的信号焊盘朝向各自晶体脚。'
                '优先同层短接并检查回流，改后复算寄生电容并验证起振。', ST + '#page=103'))
            cards[-1]['risk'] = '绕行和换层可能改变寄生参数，减少起振裕量。线长不能直接换算成起振成败。'
    for u in b.find('TPS54160DGQR', 'C13530'):
        ph = u + '.10'
        diode, coil, boot = b.only(ph, 'D'), b.only(ph, 'L'), b.only(u + '.1', 'C')
        if diode and coil:
            cards.append(card(u + ' · 开关节点和自举回路',
                [diode, coil] + ([boot] if boot else []),
                '只要电感离芯片近就接受，忽略 PH 铜区、续流二极管和自举电容绕线。',
                '把电感的 PH 端朝向 ' + ph + '，保留二极管的短回路，优先让自举电容跨在 1、10 脚一侧。'
                '同时核对 VIN 输入旁路和 GND 回流，测开关尖峰。', TI))
            cards[-1]['scope'] = 'switch'
            cards[-1]['risk'] = '开关节点面积过大或回路电感偏高时，可能增加辐射和振铃。'
        fb = u + '.7'
        resistors = [b.measure(fb, p) for p in b.targets(fb, 'R')]
        if len(resistors) == 2:
            cards.append(card(u + ' · 反馈分压中点', resistors,
                '只量电阻到芯片的直线距离，看不出反馈支路绕行。',
                '让两只分压电阻的中点焊盘相向，靠近 ' + fb + ' 汇合。避开 PH 与电感，再测纹波和负载阶跃。', TI))
            cards[-1]['scope'] = 'feedback'
            cards[-1]['risk'] = '如果反馈支路与开关节点长距离并行，耦合噪声可能扰动稳压。需另查相邻铜和实测纹波。'
    for u in b.find('USBLC6-2SC6', 'C7519'):
        for i, j in [('1', '6'), ('3', '4')]:
            a, z = u + '.' + i, u + '.' + j
            entry = b.targets(a, '(?:J|P|CN)')
            if not b.net(a) or b.net(a) != b.net(z) or len(entry) != 1:
                continue
            rows = [b.measure(entry[0], k) for k in (a, z)]
            cards.append(card(entry[0] + ' 到 ' + u + ' · ' + b.net(a), rows,
                '保护器件已在同一网络，就以为外来脉冲一定先经过保护。',
                '把 ' + u + ' 优先放在连接器出线处，入口先到保护焊盘，再去主控。'
                '检查地脚就近泄放和实际铜箔分叉，短路径本身不能证明防护有效。', ESD))
            cards[-1]['scope'] = 'esd'
            cards[-1]['risk'] = '入口到保护点之间的线段仍可能向邻线耦合瞬态干扰。'
    return cards


def signal_review(b):
    # Measure every unambiguous two-terminal net, including unrecognised devices.
    pairs = []
    for net in sorted(b.by_net):
        ends = sorted(b.by_net[net])
        if net not in b.ambiguous and len(ends) == 2 and ends[0].rsplit('.', 1)[0] != ends[1].rsplit('.', 1)[0]:
            pairs.append(b.measure(*ends))
    known = [r for r in pairs if r['status'] == 'ok']
    ranked = sorted(known, key=lambda r: r['path_mm'] - r['direct_mm'], reverse=True)
    return dict(pairs=pairs, measured=len(known), extra_length_examples=ranked[:3])
