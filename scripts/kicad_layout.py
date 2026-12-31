"""只读 KiCad 5–10 PCB 的布局与显式直线段。标准库，绝对坐标单位为 mm。

load(path) 不加载库、模型、嵌入文件或工程配置。保留文件坐标系（向下为 +Y）。
板上 segment 和 via 仅计直接子项，holes 仅含可确认尺寸和层跨度的通孔。
mask_graphics 仅计板级 gr_* 中明确要求实心填充的阻焊图形，未合并重叠区域。
不根据线宽、铜区、引脚间距或平面相交推断实际导通。网络未知时留空并警告。
"""
from collections import Counter
import math
from pathlib import Path
import re
import stat


MAX_BYTES = 48 * 1024 * 1024
MAX_DEPTH = 96
MAX_TOKENS = 6_000_000
MAX_FIELD = 1_048_576
MAX_FORM = 250_000
MAX_OBJECTS = 300_000
_KEEP = {'version', 'net', 'module', 'footprint', 'segment', 'via'}
_OPEN, _CLOSE = object(), object()
_WORD = re.compile(r'\s+|;[^\r\n]*|[()"]|[^()\s"]+')
_SPECIAL = re.compile(r'["\\]')
_NUM = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?')
_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', '"': '"', '\\': '\\'}


class _Quoted(str):
    """A quoted numeric net name is not an ordinal."""


def _lex(text):
    pos = count = 0
    while pos < len(text):
        match = _WORD.match(text, pos)
        value = match.group()
        pos = match.end()
        if value[0].isspace() or value.startswith(';'):
            continue
        count += 1
        if count > MAX_TOKENS:
            raise ValueError('S 表达式项数超限')
        if value == '"':
            begin, parts = pos, []
            while True:
                end = _SPECIAL.search(text, pos)
                if end is None:
                    raise ValueError('字符串未闭合')
                if end.start()-begin > MAX_FIELD:
                    raise ValueError('字段过长')
                parts.append(text[pos:end.start()])
                pos = end.end()
                if end.group() == '"':
                    break
                if pos >= len(text):
                    raise ValueError('字符串转义未结束')
                ch = text[pos]
                parts.append(_ESCAPES.get(ch, '\\' + ch))
                pos += 1
            yield _Quoted(''.join(parts))
        elif value == '(':
            yield _OPEN
        elif value == ')':
            yield _CLOSE
        elif len(value) > MAX_FIELD:
            raise ValueError('字段过长')
        else:
            yield value


def _forms(text):
    """Read one top-level form at a time. Skip large zones without building their trees."""
    tokens = _lex(text)
    if next(tokens, None) is not _OPEN or next(tokens, None) != 'kicad_pcb':
        raise ValueError('需要 kicad_pcb 根节点')
    for token in tokens:
        if token is _CLOSE:
            if next(tokens, None) is not None:
                raise ValueError('根节点之后还有内容')
            return
        if token is not _OPEN:
            raise ValueError('板级字段应为列表')
        name = next(tokens, None)
        if not isinstance(name, str):
            raise ValueError('板级字段缺少名称')
        keep = name in _KEEP or name.startswith('gr_')
        depth, count, stack = 2, 0, [[name]]
        for value in tokens:
            count += 1
            if keep and count > MAX_FORM:
                raise ValueError('单个封装或图元过大')
            if value is _OPEN:
                depth += 1
                if depth > MAX_DEPTH:
                    raise ValueError('S 表达式过深')
                if keep:
                    child = []
                    stack[-1].append(child)
                    stack.append(child)
            elif value is _CLOSE:
                depth -= 1
                if depth == 1:
                    if keep:
                        yield stack[0]
                    break
                if keep:
                    stack.pop()
            elif keep:
                stack[-1].append(value)
        else:
            raise ValueError('板级字段未闭合')
    raise ValueError('根节点未闭合')


def _children(row, key):
    return (x for x in row if isinstance(x, list) and x and x[0] == key)


def _field(row, key):
    return next(_children(row, key), [])


def _atom(row, i, default=None):
    if i < len(row) and isinstance(row[i], str):
        return row[i]
    if default is not None:
        return default
    raise ValueError('缺少必要的标量字段')


def _number(row, i):
    token = _atom(row, i)
    if len(token) > 40 or not _NUM.fullmatch(token):
        raise ValueError('无效数值')
    n = float(token)
    if not math.isfinite(n) or abs(n) > 1e7:
        raise ValueError('坐标或尺寸越界')
    return n


def _xy(row):
    return _number(row, 1), _number(row, 2)


def _net(row):
    entry = _field(row, 'net')
    if not entry:
        return None, ''
    token = _atom(entry, 1)
    if len(token) > 4096:
        raise ValueError('网络字段过长')
    if isinstance(token, _Quoted) or not token.isdecimal():
        return None, str(token)
    return token, str(_atom(entry, 2)) if len(entry) > 2 else None


def _metadata(row, key):
    for field in ('property', 'fp_text'):
        for item in _children(row, field):
            if _atom(item, 1, '').casefold() == key:
                return str(_atom(item, 2))
    return ''


def _pad_layer(row):
    copper = [str(c) for c in _field(row, 'layers')[1:]
              if isinstance(c, str) and c.endswith('.Cu')]
    if '*.Cu' in copper:
        return '*.Cu'
    if len(copper) == 1:
        return copper[0]
    return ''


def _part(row, warn):
    layer = _atom(_field(row, 'layer'), 1)
    if layer not in ('F.Cu', 'B.Cu'):
        raise ValueError('封装缺少可辨认的顶层或底层标记')
    at = _field(row, 'at')
    x, y = _xy(at)
    angle = _number(at, 3) if len(at) > 3 and at[3] != 'locked' else 0.0
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    ref = _metadata(row, 'reference')
    if not ref:
        warn('存在空位号，保留该封装但不要据此定位')
    out = dict(ref=ref, value=_metadata(row, 'value'), footprint=str(_atom(row, 1)),
               side=layer[0], x=x, y=y, angle=angle, pads=[],
               dnp='dnp' in _field(row, 'attr') or _atom(_field(row, 'dnp'), 1, '') == 'yes')
    for pad in _children(row, 'pad'):
        dx, dy = _xy(_field(pad, 'at'))
        # KiCad's Y axis points down. Back-side local offsets are already flipped.
        # The optional angle in pad.at only orients the pad around its own centre.
        px = round(x + dx*cos + dy*sin, 6)
        py = round(y - dx*sin + dy*cos, 6)
        copper = _pad_layer(pad)
        size = _field(pad, 'size')
        dims = list(_xy(size)) if size else []
        if dims and min(dims) <= 0:
            raise ValueError('焊盘尺寸须大于零')
        if not dims:
            warn('存在缺少尺寸的焊盘')
        if not copper:
            warn('存在无铜层或无法确认唯一铜层的焊盘')
        out['pads'].append(dict(no=str(_atom(pad, 1)), net=_net(pad), x=px, y=py,
                                type=str(_atom(pad, 2)), shape=str(_atom(pad, 3)),
                                layer=copper, size=dims))
    return out


def _via(row):
    layers = _field(row, 'layers')[1:]
    if (layers not in (['F.Cu', 'B.Cu'], ['B.Cu', 'F.Cu']) or
            any(_atom(_field(row, key), 1, 'through') != 'through'
                for key in ('type', 'via_type')) or
            any(isinstance(v, str) and v not in ('locked', 'through') for v in row[1:])):
        return None
    drill, size = _field(row, 'drill'), _field(row, 'size')
    if not drill or not size:
        return None
    inner, outer = _number(drill, 1), _number(size, 1)
    if not 0 < inner < outer:
        return None
    return [_net(row), *_xy(_field(row, 'at')), inner, outer]


def load(path):
    """读取一个普通 UTF-8 文件。version 为原始格式日期整数，非软件主版本号。"""
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
        raise ValueError('需要大小在上限以内的普通板文件')
    with path.open('rb') as handle:
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or b'\0' in raw:
        raise ValueError('超出文件大小限制或包含 NUL')
    text = raw.decode('utf-8-sig')
    del raw
    warnings, nets, refs = {}, {'0': ''}, Counter()
    out = dict(parts=[], version=None, segments=0, vias=0, tracks=[], holes=[], warnings=[],
               mask_graphics={'F.Mask': 0, 'B.Mask': 0})

    def warn(msg):
        if len(warnings) < 128:
            warnings[msg] = None
        else:
            warnings['其余警告已省略'] = None

    objects = 0
    for row in _forms(text):
        key = row[0]
        objects += 1
        if key == 'version':
            value = _atom(row, 1)
            if not value.isdecimal() or len(value) > 10 or out['version'] is not None:
                raise ValueError('格式版本缺失、无效或重复')
            out['version'] = int(value)
        elif key == 'net':
            code = _atom(row, 1)
            if len(row) >= 3 and code.isdecimal():
                name = str(_atom(row, 2))
                if code in nets and nets[code] != name:
                    warn('同一网络编号对应多个名字，相关网络留空')
                    name = None
                nets[code] = name
        elif key in ('module', 'footprint'):
            part = _part(row, warn)
            refs[part['ref'].casefold()] += 1
            if part['ref'] and refs[part['ref'].casefold()] == 2:
                warn('重复位号 ' + part['ref'][:80] + '，已保留全部实例')
            out['parts'].append(part)
            objects += len(part['pads'])
        elif key == 'segment':
            width = _number(_field(row, 'width'), 1)
            if width <= 0:
                raise ValueError('走线宽度须大于零')
            out['tracks'].append([_net(row), str(_atom(_field(row, 'layer'), 1)),
                                  *_xy(_field(row, 'start')), *_xy(_field(row, 'end')), width])
            out['segments'] += 1
        elif key == 'via':
            out['vias'] += 1
            via = _via(row)
            if via:
                out['holes'].append(via)
        elif key.startswith('gr_'):
            layer = _atom(_field(row, 'layer'), 1, '')
            fill = _field(row, 'fill')
            mode = _atom(fill, 1, '') or _atom(_field(fill, 'type'), 1, '')
            if layer in out['mask_graphics'] and mode in ('solid', 'yes'):
                out['mask_graphics'][layer] += 1
        if objects > MAX_OBJECTS:
            raise ValueError('板级对象数量超限')

    def resolve(spec):
        code, name = spec
        if code is None:
            return name
        if code not in nets and name is not None:
            return name
        mapped = nets.get(code)
        if mapped is None or (name is not None and name != mapped):
            warn('网络编号未声明或与名称冲突，相关网络留空')
            return ''
        return mapped

    if out['version'] is None:
        warn('板文件未提供格式版本')
    for part in out['parts']:
        for pad in part['pads']:
            pad['net'] = resolve(pad['net'])
    for key in ('tracks', 'holes'):
        for obj in out[key]:
            obj[0] = resolve(obj[0])
    skipped = out['vias'] - len(out['holes'])
    if skipped:
        warn('未纳入贯通孔明细的过孔共 %d 个，层跨度或孔径不符合条件' % skipped)
    out['warnings'] = list(warnings)
    return out
