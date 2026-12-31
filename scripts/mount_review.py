"""Screen circular non-plated holes. Never equate CAD boxes with physical packages."""
from math import hypot

MM = 0.0254
YLP = 'https://www.ylptec.com/data/upload/image/20261104/1793796163513825.pdf#page=4'


def module_frame(c, h):
    # YLPTEC B0312S-1WR3, A2.1 p4. Only the strip *between* the end pins.
    # The longitudinal offset of pin 1 is not dimensioned. No symmetry assumption.
    if (c.get('SupplierId') != 'C22751367' or c.get('ManufacturerId') != 'B0312S-1WR3'
            or c.get('Layer') != 1 or c.get('AddIntoBom') is not True):
        return
    pins = {str(p['PadNumber']): p for p in c['pins']}
    if set(pins) != set('1234') or len(c['pins']) != 4:
        return
    a, b = pins['1'], pins['4']
    dx, dy = b['X'] - a['X'], b['Y'] - a['Y']
    length = hypot(dx, dy)
    if abs(length * MM - 7.62) > 0.02:
        return
    def project(p):
        x, y = p['X'] - a['X'], p['Y'] - a['Y']
        return (x*dx+y*dy)*MM/length, (y*dx-x*dy)*MM/length
    for i, p in pins.items():
        x, y = project(p)
        if abs(y) > 0.02 or abs(x - (int(i)-1)*2.54) > 0.02 or p['Layer'] != 12:
            return
    return project(h)


def module_projection(c, h):
    coord = module_frame(c, h)
    if coord is None:
        return
    x, y = coord
    if 0 <= x <= 7.62 and -.7 <= y <= 5.3:
        return x, y


def box_hit(box, h):
    if not box or not all(k in box for k in ('minX', 'maxX', 'minY', 'maxY')):
        return False
    x, y = h['X'], h['Y']
    dx = max(box['minX']-x, 0, x-box['maxX'])
    dy = max(box['minY']-y, 0, y-box['maxY'])
    return hypot(dx, dy) <= h['Hole'][1]/2


def mounting(d):
    holes = [p for p in d['pads'] if p.get('Metallization') is False and p.get('Hole')]
    rounds = [p for p in holes if p['Hole'][0] == 'ROUND' and len(p['Hole']) >= 2
              and isinstance(p['Hole'][1], (float, int)) and p['Hole'][1] > 0]
    cards = []
    for h in rounds:
        for ref, c in d['layout'].items():
            projected = module_projection(c, h)
            if not projected and not box_hit(c.get('bbox'), h):
                continue
            pos = '圆孔 Ø%.3f mm，孔心 (%g, %g) mil。' % (h['Hole'][1]*MM, h['X'], h['Y'])
            pins = [ref + '.' + str(p['PadNumber']) for p in c['pins'][:6]]
            if projected:
                x, y = projected
                proof = (pos + '以 %s 的 1 脚为原点，向 4 脚量 %.2f mm，再向针排左法线量 %.2f mm。'
                         '孔心落在易川 C22751367 标称壳体投影内。四针跨度 7.62 mm，'
                         '针排两侧壳体分别伸出 0.70 和 5.30 mm。' % (ref, x, y))
                cards.append(dict(level='优先复核', title=ref + ' 可能挡住穿板安装孔',
                    proof=proof, pins=pins, hole=h, reference=YLP,
                    risk='若此处要穿板紧固，可能无法装入螺钉，或在拧紧时挤压模块。',
                    trap='只查铜到孔的间距，漏掉模块本体和从上方落下的螺钉、工具。',
                    action='先核实孔用途。若要穿螺钉，先锁孔与垫圈、工具禁布区，再把模块向远离孔的一侧挪，连同旁路和相邻器件一起复排。核对实装方向、公差、离板高度和装配顺序后再试装。'))
            else:
                cards.append(dict(level='待核尺寸', title=ref + ' 的图元范围与非金属化孔相交',
                    proof=pos + '仅图元包围框相交，可能包含丝印或器件自身定位孔，不能判定实物干涉。',
                    pins=pins, hole=h, trap='把二维包围框直接当外壳，可能误报。',
                    action='先区分定位孔和固定孔，再核外形图、实际安装面、螺钉与工具行程。'))
    return dict(round_holes=len(rounds), other_holes=len(holes)-len(rounds),
                missing_boxes=sum(not c.get('bbox') for c in d['layout'].values()), cards=cards)
