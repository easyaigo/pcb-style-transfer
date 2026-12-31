"""Self-contained local evidence report. Board strings are always plain text."""
from html import escape
import json
from board_view import diagram
from mount_review import module_projection


CSS = """
*{box-sizing:border-box}
html{scroll-padding-top:16px}
body{margin:0;background:#edf2f3;color:#193246;font:16px/1.68 'Noto Sans CJK SC','Microsoft YaHei',sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1180px;margin:auto;padding:24px}
header,section,article{border:1px solid #dce5e7;background:#fff;border-radius:18px;margin:0 0 20px;padding:28px}
header{background:#0e3042;color:white;padding:32px;border:0}
header p{color:#c9e5e9} header a{color:#abeade}
h1,h2,h3,p{margin:0 0 12px}h1{font-size:clamp(24px,4vw,38px)}h2{font-size:23px;line-height:1.38}
small,.muted,footer{color:#526a77;font-size:14px}
a{color:#006e68;text-underline-offset:4px}
nav{display:flex;flex-wrap:wrap;gap:6px 21px}
.kicker{letter-spacing:.12em;font-size:13px;color:#96e3d1;font-weight:bold}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:20px 0}
.stat{padding:13px 16px;border-radius:10px;background:#1e4354;color:#cce3e9}
.stat strong{color:#fff;display:block;font-size:24px}
.stat.attention strong{color:#ffd59e}
.case{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.4fr);gap:28px;align-items:center}
.tag{display:inline-block;font-weight:700;font-size:13px;color:#067266;background:#e4f4ef;padding:3px 10px;border-radius:7px;margin-bottom:12px}
.hot{background:#fff0dd;color:#994017}
.hint{border-left:3px solid #d08a56;padding-left:14px;margin:16px 0}
.hint.good{border-color:#139788}
.hint b{display:block;font-size:14px;color:#805126}.good b{color:#007168}
.scroll{overflow:auto}
table{border-collapse:collapse;width:100%;text-align:left;font-size:15px}
td,th{padding:10px 14px;white-space:nowrap;border-bottom:1px solid #e4ebee}
th{color:#385263;background:#eff5f6}
tr:last-child td{border-bottom:0}
details{padding:14px 0 0}summary{cursor:pointer;color:#006e68;font-weight:600;margin-bottom:12px}
article:target,section:target{border-color:#31988f}
p,pre,h1,h2{overflow-wrap:anywhere}pre{white-space:pre-wrap}
.alert{color:#994017} .grid{display:grid;grid-template-columns:1fr 1fr;gap:4px 22px}
.links a{display:block;padding:5px 0}
footer{padding:0 4px 28px}
@media(max-width:840px){main{padding:12px}.case,.grid{display:block}.stats{grid-template-columns:1fr 1fr}
header,section,article{padding:18px}h2{font-size:20px}.drawing{margin:14px auto 0}.drawing>svg{width:100%}}
@media print{body{background:#fff;font-size:12px}main{padding:0}.case{display:block}.drawing{max-width:500px;margin:auto}
article,section{break-inside:avoid}nav,.links{display:none}.drawing>svg{min-width:0}.stat strong,.stat,header,header p,.kicker{color:#193246}table{font-size:11px}td,th{padding:4px}}
"""


def e(value):
    return escape(str(value))


def table(head, rows):
    cells = ''.join('<th>' + e(h) + '</th>' for h in head)
    body = ''.join('<tr>' + ''.join('<td>' + e(x) + '</td>' for x in row) + '</tr>' for row in rows)
    return '<div class="scroll"><table><thead><tr>' + cells + '</tr></thead><tbody>' + body + '</tbody></table></div>'


def distance(n):
    return '待核' if n is None else '%.2f' % n


def comparison(c):
    a, z = c['current'], c['other']
    h = ['整板指标', '本次原板', c['label'], '变化']
    result = table(h, [('显式铜线段合计 / mm', distance(a['lines_mm']), distance(z['lines_mm']),
                        '%+.2f' % (z['lines_mm']-a['lines_mm'])),
                       ('过孔 / 个', a['vias'], z['vias'], '%+d' % (z['vias']-a['vias']))])
    for h in c.get('holes', []):
        result += '<h3>' + e(h['ref']) + ' · 同一非金属化圆孔</h3>'
        result += table(['针排法向 / mm', '本次原板', c['label']],
                        [('壳体标称远边到裸孔近边', distance(h['current']), distance(h['other']))])
        result += ('<p>负值为投影重叠，正值为该方向的裸孔间隙。对照版模块位移 X %+.2f、Y %+.2f mm。' %
                   (h['dx_mm'], h['dy_mm']))
        if h['companions']:
            result += '同位移且朝向未变的器件有 ' + e('、'.join(h['companions'])) + '。'
        if h['same_sku_assumption']:
            result += '旧快照缺厂商型号，按相同采购编号、针排和装配面假设同一外壳。'
        result += '尚未计入螺帽、垫圈、装配公差或工具空间。</p>'
    rows = sorted(c['distances'], key=lambda m: m['other']-m['current'])
    if rows:
        choices = [rows[0], rows[-1]] if len(rows) > 1 else rows
        result += '<h3>局部变化 · 两焊盘中心直距</h3>'
        def data(m):
            return (m['src']+' → '+m['dst'], distance(m['current']), distance(m['other']),
                    '%+.2f' % (m['other']-m['current']))
        h[0] = '直距 / mm'
        result += table(h, map(data, choices))
        result += '<details><summary>展开全部 %d 对焊盘</summary>' % len(rows)
        result += table(h, map(data, rows)) + '</details>'
    return ('<section id="compare"><h2>原板与' + e(c['label']) + '</h2>'
            '<p>位号、实装标志、供应商编号、叠层和引脚网络一致。变化量按对照版减去原板计算。</p>' +
            result + '<p class="muted">直距只表示摆放关系。局部走线、过孔与回流要另查。整板合计没有计入铜皮、圆弧与孔深。</p></section>')


def finding(d, item, index):
    tag = 'tag hot' if item['level'] in ('优先复核', '原生 ERC') else 'tag'
    pic = ''
    if item.get('pins'):
        h, keys = item.get('hole'), item['pins']
        strip, note = None, ''
        if h:
            part = d['layout'][keys[0].rsplit('.', 1)[0]]
            if module_projection(part, h):
                coords = {str(p['PadNumber']): (p['X'], p['Y']) for p in part['pins']}
                strip = coords['1'], coords['4']
                note = '<p class="muted">浅橙色只画出 1 至 4 脚之间的标称壳体范围。黄色圆为钻孔。虚线框不是外壳尺寸。</p>'
        try:
            pic = '<div class="scroll drawing">' + diagram(d, keys, h, strip) + note + '</div>'
        except ValueError:
            pic = '<p>局部图引脚、形状或坐标不明确，请在副本定位。</p>'
    risk = '<p><strong>可能后果　</strong>' + e(item['risk']) + '</p>' if item.get('risk') else ''
    ref = item.get('reference', '')
    link = ('<a href="' + e(ref) + '" rel="noreferrer">查阅原厂资料 ↗</a>'
            if ref.startswith('https://') else '')
    attrs = ' class="case"' if pic else ''
    return (f'<article id="c{index}"{attrs}><div><span class="{tag}">{index:02d}　' +
            e(item['level']) + '</span><h2>' + e(item['title']) + '</h2><p>' + e(item['proof']) +
            '</p><div class="hint"><b>AI 只优化一个指标时</b>' + e(item['trap']) +
            '</div><div class="hint good"><b>工程师会怎样改、怎样验证</b>' + e(item['action']) +
            '</div>' + risk + link + '</div>' + pic + '</article>')


def domains(rows):
    data = []
    for row in rows:
        def branch(gate):
            for b in row['branches']:
                if b['gate'].startswith(gate):
                    a, z = b['segments']
                    return a['dst'].rsplit('.', 1)[0] + ' → ' + z['dst'] + '　' + distance(b['total_mm'])
            return '待核'
        data.append([row['number'], (row['module'] or '?')+' / '+(row['driver'] or '?'),
                     row['ground'], len(row['pours']), branch('GA'), branch('GB'),
                     '待核' if row['problems'] else '符合所查关系'])
    return ('<section id="domains"><h2>逐路核对浮地与栅极</h2>'
            '<p>每支只加驱动到串阻、串阻到栅极两段。单独统计该路同名铺铜定义。</p>' +
            table(['路', '模块 / 驱动', '浮地', '铜区', 'A 支 / mm', 'B 支 / mm', '引脚与命名'], data) +
            '<p class="muted">未覆盖物理隔离、铜皮合并、实际回流和波形。待核可能是拓扑变化，也可能是显式线段不足。</p></section>')


def render(d, r, stats, name):
    def status(ok, n):
        if ok is None:
            return '未检查'
        return '通过' if ok else (str(n) + ' 项' if n else '未通过')
    figures = [('器件 / 引脚', '%d / %d' % (stats['components'], stats['pins']), False),
               ('原理图 ERC', status(stats['erc_ok'], stats['erc']), not stats['erc_ok']),
               ('原生 PCB DRC', status(stats['drc_ok'], stats['drc']), not stats['drc_ok']),
               ('剩余飞线', stats['ratlines'], stats['ratlines'] != 0)]
    heading = e(name) + ' · ' + e(d['pcb'])
    out = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>复查 · ' + heading + '</title><style>' + CSS + '</style><main>',
           '<header><p class="kicker">EASYAI　 /　 PCB REVIEW　　 本机私有报告</p><h1>' + heading + '</h1>',
           '<p>嘉立创专业版 · %d 页原理图 · %d 个铜层 · %d 段线 · %d 个过孔 · %d 个铺铜定义</p>' %
           (stats['pages'], len(d['copper_layers']), stats['segments'], stats['vias'], stats['pours']),
           '<div class="stats">']
    for label, value, caution in figures:
        out.append('<div class="stat' + (' attention' if caution else '') + '">' +
                   label + '<strong>' + e(value) + '</strong></div>')
    out.append('</div><nav><a href="#index">复查清单</a>')
    if r.get('comparison'):
        out.append('<a href="#compare">两版对照</a>')
    if r['channels']:
        out.append('<a href="#domains">浮地逐路看</a>')
    out.append('<a href="#paths">全部两端网络</a></nav></header>')
    cards = r['cards']
    out.append('<section id="index" class="links"><h2>复查清单</h2>')
    if d['issues'] or d['ratlines'] or not d['passed']:
        out.append('<p class="alert">先处理 PCB 原生检查与飞线，再判断布局取舍。</p><pre>' +
                   e(json.dumps(d['issues'], ensure_ascii=False, indent=2)) + '</pre>')
    if r.get('grid_4mil'):
        out.append('<p>4 mil 网格模式。仅在常规路径缺失时补偿被测两端，限真实焊盘内的唯一最近点，每端最多 3 mil。支路合计包含补偿。逐端偏差见 review.json。</p>')
    for warning in d['warnings']:
        out.append('<p class="alert">' + e(warning) + '</p>')
    out.append('<p>优先核实装配和原生提示。布局建议用于安排下一步检查。图和测量值来自板上数据。AI 栏描述只追求一个指标时可能发生的误判。</p><div class="grid">')
    for i, item in enumerate(cards, 1):
        out.append(f'<a href="#c{i}">{i:02d}　' + e(item['title']) + '</a>')
    out.append('</div><p class="muted">查到 %d 个非金属化圆孔，另有 %d 个异形或未知孔、%d 个器件缺包围框。未命中不代表无风险。</p></section>' %
               (r['round_holes'], r['other_holes'], r['missing_boxes']))
    if r.get('comparison'):
        out.append(comparison(r['comparison']))
    for i, item in enumerate(cards, 1):
        out.append(finding(d, item, i))
    if r['channels']:
        out.append(domains(r['channels']))
    signals = r['signals']
    rows = sorted(signals['pairs'], key=lambda m: (m['path_mm'] is None,
                  m['direct_mm']-m['path_mm'] if m['path_mm'] is not None else 0))
    out.append('<section id="paths"><h2>两端网络 · %d / %d 对量到显式路径</h2>' %
               (signals['measured'], len(rows)))
    out.append('<p>按走线长于直距的差额排序。空值表示证据不足，不能推断断路。</p>')
    out.append(table(['网络', '焊盘', '直距 / mm', '走线 / mm', '换层过孔', '网格补偿 / mm'],
                     [(m['net'], m['src']+' → '+m['dst'], distance(m['direct_mm']),
                       distance(m['path_mm']), '待核' if m['vias'] is None else m['vias'],
                       '%.3f' % m['added_mm'] if m.get('mode') == 'grid_terminal' else '—') for m in rows]))
    out.append('</section><footer>只读复查 · 运行状态及原件指纹以同目录 integrity.json 为准。'
               '显式路径按同网铜层直线中心线计算。图中高亮包含同网分支。未计入铺铜、孔深、弧线和线宽搭接。'
               '现场装配、信号完整性和量产验收需另行验证。</footer></main></html>')
    return ''.join(out)
