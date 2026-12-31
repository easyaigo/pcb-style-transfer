"""Check the six-domain encoder convention, without assuming any designator numbers."""
from pin_review import card

DRIVER = ('UCC23513BDWYR', 'C2869904')
MODULE = ('B0312S-1WR3', 'C22751367')
SWITCH = ('NCE0103Y', 'C153001')
TI_GATE = 'https://www.ti.com/lit/ds/symlink/ucc23513.pdf#page=27'


def require_unique(b, refs, number, net, label, problems):
    matches = [ref for ref in refs if b.net(ref + '.' + number) == net]
    if len(matches) != 1:
        problems.append('%s 在 %s 匹配到 %d 件' % (label, net, len(matches)))
    else:
        return matches[0]


def check_pin(b, alias, expected, problems):
    actual = b.net(alias)
    if actual != expected:
        problems.append('%s 应为 %s，读到 %s' % (alias, expected, actual or '未能定位'))


def channel(b, number):
    tag = '_' + str(number)
    rail, ground, output = 'B12' + tag, 'BGND' + tag, 'GDRV' + tag
    problems, branches, bypass = [], [], []
    driver = require_unique(b, b.find(*DRIVER), '5', output, '驱动输出', problems)
    module = require_unique(b, b.find(*MODULE), '4', rail, '模块输出', problems)
    if module:
        check_pin(b, module + '.3', ground, problems)
        check_pin(b, module + '.1', 'GND', problems)
        if b.net(module + '.2') in (None, ground, rail):
            problems.append(module + ' 初级供电待核')
    if driver:
        check_pin(b, driver + '.6', rail, problems)
        check_pin(b, driver + '.4', ground, problems)
        check_pin(b, driver + '.3', 'GND', problems)
        for p in b.targets(driver + '.6', 'C'):
            ref = p.rsplit('.', 1)[0]
            other = [k for k in b.by_net.get(ground, []) if k.rsplit('.', 1)[0] == ref]
            if len(other) == 1:
                bypass.append([b.measure(driver + '.6', p), b.measure(driver + '.4', other[0])])
        if not bypass:
            problems.append(rail + ' 与 ' + ground + ' 之间未找到旁路电容')
    pours = [p['Layer'] for p in b.d['pours'] if p.get('Net') == ground]
    if not pours:
        problems.append(ground + ' 缺少同名铺铜定义')
    for gate in ['GA' + tag, 'GB' + tag]:
        q = require_unique(b, b.find(*SWITCH), '1', gate, 'MOS 栅极', problems)
        if q:
            check_pin(b, q + '.2', ground, problems)
        if not (q and driver):
            continue
        matches = [(p, z) for p in b.targets(driver + '.5', 'R')
                   for z in b.targets(q + '.1', 'R')
                   if p.rsplit('.', 1)[0] == z.rsplit('.', 1)[0]
                   and len(b.parts[p.rsplit('.', 1)[0]]['pins']) == 2]
        if len(matches) != 1:
            problems.append(output + ' 到 ' + gate + ' 的串阻无法唯一识别')
            continue
        a, z = matches[0]
        rows = [b.measure(driver + '.5', a), b.measure(z, q + '.1')]
        total = None
        if all(m['status'] == 'ok' for m in rows):
            total = round(sum(m['path_mm'] for m in rows), 5)
        branches.append(dict(gate=gate, segments=rows, total_mm=total))
    return dict(number=number, driver=driver, module=module, ground=ground, pours=pours,
                bypass=bypass, branches=branches, problems=problems)


def floating_review(b):
    # Require several independent role signatures before applying the six-channel rules.
    if not b.find(*DRIVER) or sum('GDRV_' + str(i) in b.by_net for i in range(1, 7)) < 4:
        return [], []
    channels = [channel(b, i) for i in range(1, 7)]
    cards = []
    for ch in channels:
        if ch['problems']:
            cards.append(dict(level='优先复核', title='第 %d 路浮地关系待核' % ch['number'],
                proof='。'.join(ch['problems']) + '。',
                trap='只数地网或铺铜数量，可能漏掉跨路引脚。',
                action='按该路模块 3/4 脚、驱动 4/6 脚和两只 MOS 源极重新逐点核对。缺项也可能来自替代料或命名变化。'))
    measured = [c for c in channels if len(c['branches']) == 2 and not c['problems']
                and all(k['total_mm'] is not None for k in c['branches'])]
    if measured:
        def difference(c):
            a, z = c['branches']
            return abs(a['total_mm'] - z['total_mm'])
        ch = max(measured, key=difference)
        a, z = ch['branches']
        rows = a['segments'] + z['segments']
        item = card('第 %d 路 · 两支栅极路径差最大（可测 %d 路）' % (ch['number'], len(measured)),
                    rows, '复制同一排器件后，只量串阻到 MOS 的末段或者把整条网的分支一起加总。',
                    '各串阻贴近对应栅极。把 ' + ch['driver'] + ' 的 5 脚朝向两支分叉，'
                    '4 脚经本路源极回流。旁路靠近 6、4 脚。在不增加回路面积的前提下缩短较长支路，'
                    '不要给短支路绕蛇形线。用本路源极作参考复核两支栅源波形。', TI_GATE)
        item['proof'] = ('两支显式线段分别合计 %.2f 和 %.2f mm，相差 %.2f mm。'
                         '不计电阻本体、回流和孔深。' % (a['total_mm'], z['total_mm'], difference(ch))) + item['proof']
        item['risk'] = '不对称的回路阻抗可能引起不同的过冲和振铃。仅凭毫米差无法判断开关时序或故障。'
        cards.append(item)
    return channels, cards
