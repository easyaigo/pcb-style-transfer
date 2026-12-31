"""只读 USB-C 两个触点的网络声明和直连电阻。输入为 kicad_layout.load 的结果。

只记录同一封装的地脚和两个触点，不沿控制器、开关或其他串联器件继续推断。
two_branches 仅描述两个网各有一颗到本地地网的电阻。未核验实装、铜线、
阻值选型、端口角色、协议或功能。空列表表示未识别到候选封装。
"""
from collections import Counter, defaultdict
import re


_TYPE_C = re.compile(r'(?:USB|TYPE)[ _-]*C(?![A-Z])', re.I)
_RESISTOR = re.compile(r'(?:^|:)(?:RESISTOR|R)(?:[_ .:-]|[0-9]|$)', re.I)
_GROUND = {'A1', 'A12', 'B1', 'B12', 'A1B12', 'B12A1', 'B1A12', 'A12B1'}
_GROUND_NAME = re.compile(r'(?:^|[/_. -])(?:[DAP]?GND[ADP]?|VSS|0V)\d*(?:$|[/_. -])', re.I)
_VALUE = re.compile(r'(?:[0-9]+(?:\.[0-9]+)?\s*[RKM]?|[0-9]+[RKM][0-9]+)\s*(?:Ω|ohms?)?', re.I)
_CHANNELS = (('A5', 'CC1'), ('B5', 'CC2'))


def _number(pad):
    return re.sub(r'[ /_-]', '', pad['no'].upper())


def _known(pad):
    net = pad['net']
    return (bool(net and net.strip()) and not net.casefold().startswith('unconnected-')
            and pad.get('type') != 'np_thru_hole' and pad.get('layer', '*.Cu').endswith('.Cu'))


def _contacts(part):
    """A5/B5 也可能是 BGA 球位。封装或数值无型号提示时，要求两路 CC 命名佐证。"""
    ground, contacts = [], [[], []]
    for pad in part['pads']:
        number = _number(pad)
        if number in _GROUND or re.fullmatch('GND[0-9]*', number):
            ground.append(pad)
        for i, (no, alias) in enumerate(_CHANNELS):
            if number in (no, alias, no + alias, alias + no, 'A5B5', 'B5A5', 'CC1CC2', 'CC2CC1'):
                contacts[i].append(pad)
    if _TYPE_C.search(part['footprint']) or _TYPE_C.search(part['value']):
        return ground, contacts
    if ground and all(any(alias in _number(p) or alias in (p['net'] or '').upper()
                          for p in group) for (_, alias), group in zip(_CHANNELS, contacts)):
        return ground, contacts
    return None


def _resistors(parts):
    """按两端的原始网名索引两焊盘电阻，保留数值原文，包括 5k1 之类的写法。"""
    index = defaultdict(list)
    for part in parts:
        pads = part['pads']
        if len(pads) != 2 or not all(_known(p) for p in pads):
            continue
        if not (_RESISTOR.search(part['footprint']) or
                (not part['footprint'] and re.fullmatch(r'R[0-9]+', part['ref'], re.I))):
            continue
        a, b = pads
        if not a['no'] or not b['no'] or a['no'] == b['no'] or a['net'] == b['net']:
            continue
        for cc, gnd in ((a, b), (b, a)):
            index[cc['net']].append(
                dict(ref=part['ref'], value=part['value'], net=cc['net'], ground=gnd['net']))
    return index


def _channel(pads, no, ground_nets, index):
    nets = sorted({p['net'] for p in pads if _known(p)})
    local = set(ground_nets)
    matches = [r.copy() for n in nets for r in index.get(n, ()) if r['ground'] in local]
    actual = sorted({p['no'] for p in pads})
    return dict(pin=actual[0] if len(actual) == 1 else no, nets=nets,
                resistors=sorted(matches, key=lambda r: r['ref']))


def observe(board):
    """逐个插座记录证据。保留共网、缺证及歧义，不给出端口模式或验收结论。"""
    parts = [p for p in board['parts'] if not p.get('dnp')]
    counts = Counter(p['ref'].casefold() for p in parts)
    index = _resistors(parts)
    results = []
    for part in parts:
        found = _contacts(part)
        if found is None:
            continue
        ground, contacts = found
        grounds = sorted({p['net'] for p in ground if _known(p)})
        first, second = [_channel(pads, no, grounds, index)
                         for pads, (no, _) in zip(contacts, _CHANNELS)]
        missing, ambiguous = [], []
        if not part['ref'].strip() or counts[part['ref'].casefold()] != 1:
            ambiguous.append('接口位号缺失或重复')
        if not grounds or not all(_known(p) for p in ground):
            missing.append('接口地脚网络证据不全')
        if len(grounds) > 1:
            ambiguous.append('接口地脚分属多个网')
        if any(not _GROUND_NAME.search(net) for net in grounds):
            ambiguous.append('接口地脚的网名未能佐证接地用途')
        for lane, pads in zip((first, second), contacts):
            pin = lane['pin']
            if not lane['nets'] or not all(_known(p) for p in pads):
                missing.append(pin + ' 触点或网络证据不全')
            if len(lane['nets']) > 1:
                ambiguous.append(pin + ' 对应多个网')
            if set(grounds).intersection(lane['nets']):
                ambiguous.append(pin + ' 与接口地脚同网')
            if not lane['resistors']:
                missing.append(pin + ' 未观察到直连本地地网的电阻')
            if len(lane['resistors']) > 1:
                ambiguous.append(pin + ' 存在多条电阻支路')
            for resistor in lane['resistors']:
                ref, value = resistor['ref'], resistor['value'].strip()
                if not ref.strip() or counts[ref.casefold()] != 1:
                    ambiguous.append(pin + ' 电阻位号缺失或重复')
                if len(value) > 80 or not _VALUE.fullmatch(value) or not re.search('[1-9]', value):
                    missing.append(pin + ' 未确认非零标称阻值')
        shared = set(first['nets']).intersection(second['nets'])
        if shared:
            status = 'shared_net'
            ambiguous.insert(0, 'A5 与 B5 存在同名网络')
        elif ambiguous:
            status = 'ambiguous'
        elif missing:
            status = 'incomplete'
        else:
            status = 'two_branches'
        results.append(dict(ref=part['ref'], ground_nets=grounds, status=status,
                            cc1=first, cc2=second, notes=ambiguous + missing))
    return results
