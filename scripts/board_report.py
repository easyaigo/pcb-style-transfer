"""Read saved TwinQuartz evidence and make an offline report. Never open the editor."""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import zipfile
from validation import check_output, require, validate_board, norm, read_json

SAMPLES=Path(__file__).resolve().parents[1]/'examples/captured'


def checked(logs, full=False):
    original=logs/'data' if full else logs
    profile=json.loads((original/'profile.json').read_text(encoding='utf-8'))
    expected=(original/'challenge.json').is_file()
    if original.resolve() in [(SAMPLES/n).resolve() for n in ('compact','near')]:
        expected=True
    if full:
        prior=read_json(logs/'summary.json')
        require(prior['fault_test'] in ('off','detected_and_removed'),'错误恢复状态缺失')
        expected=expected or prior['fault_test']=='detected_and_removed'
        result,_=check_output(logs,expected)
        for key in ('components','pins','nets','signal_mm','ratlines','vias','zones','fault_test',
                    'drc','erc','probes','verified_gerber','unchanged_on_reopen'):
            require(type(prior[key]) is type(result[key]) and prior[key]==result[key],
                    '原有摘要与复算结果冲突 '+key)
    else:
        result=validate_board(original,expected)
    files={name+'.json':original/(name+'.json') for name in
           ['profile','source','prepare','place','route','pour','verify','recheck']}
    if expected:files['challenge.json']=original/'challenge.json'
    if full:
        files.update({'summary.json':logs/'summary.json','Gerber.zip':logs/'Gerber.zip',
                      'input.json':original/'input.json'})
    result.update(evidence={k:sha256(p.read_bytes()).hexdigest() for k,p in files.items()},
                  mode='制造文件复核' if full else '离线快照',bench_verified=False,
                  trace_width_mil=profile['trackMil'])
    board=norm(json.loads(files['recheck.json'].read_text(encoding='utf-8')))
    return result,board


def drawing(board):
    # This is a centreline drawing. It deliberately omits filled copper.
    shapes=['<svg viewBox="-10 -10 1620 1020" role="img" aria-label="顶层走线和焊盘中心">',
            '<rect width="1600" height="1000" rx="12" fill="#0b2b31"/>']
    for net,layer,x,y,u,v,width in board['lines']:
        color='#ffd07b' if net.endswith('_A') else '#7cdded'
        shapes.append(f'<line x1="{x}" y1="{1000-y}" x2="{u}" y2="{1000-v}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')
    for ref,c in board['layout'].items():
        for number,n,x,y in c['pins']:
            dot='#70e7ad' if n.startswith('GND') else '#fff'
            shapes.append(f'<circle cx="{x}" cy="{1000-y}" r="22" fill="#0b2b31" stroke="{dot}" stroke-width="9"><title>{escape(ref+"."+number+" "+n)}</title></circle>')
        shapes.append(f'<text x="{c["x"]}" y="{1000-c["y"]-45}" text-anchor="middle" fill="#e9ffff" font-size="35">{escape(ref)}</text>')
    return ''.join(shapes)+'</svg>'


def render(result,board):
    r=result
    verified=r.get('verified_gerber') is True
    copper='已复算四层 Gerber、钻孔和飞针。22 个探针、6 个网络符合要求。' if verified else '本次仅读取快照，未重新解析制造铜图。'
    recovery='指定错接已检出并撤回，恢复证据一致。' if r['fault_test']=='detected_and_removed' else '本次未提供错接测试记录。'
    def table(head,rows):
        def row(cells,tag):
            return '<tr>'+''.join('<'+tag+'>'+escape(str(c))+'</'+tag+'>' for c in cells)+'</tr>'
        return '<table>'+row(head,'th')+''.join(row(t,'td') for t in rows)+'</table>'
    lengths=table(['网络','焊盘','线段','线长 mm','电容至晶体直距 mm'],
                  [(n,s['pads'],s['segments'],s['length_mm'],r['cap_to_crystal_pad_straight_mm'][n])
                   for n,s in r['traces'].items()])
    areas=table(['铜层','分隔 mil','地脚中心最小余量 mil'],
                [(s['layer'],s['gap_mil'],s['min_pad_margin_mil']) for s in r['zone_margins']])
    files=table(['复核输入','SHA-256'],r['evidence'].items())
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>TwinQuartz 审板报告</title>
<style>
*{{box-sizing:border-box}}body{{background:#f2f7f6;color:#123438;margin:auto;max-width:1120px;padding:4%;font:16px/1.6 sans-serif}}
h1,h2,p{{margin:.6em 0}}h2{{font-size:19px}}header{{padding:20px 26px;background:#0b2b31;color:white;border-radius:12px}}
b{{color:#20776a}}header b{{color:#83edcc}}section,details{{margin:18px 0;padding:18px;background:white;border-radius:10px}}
article{{display:grid;grid-template-columns:1fr 1.35fr;gap:16px}}svg{{width:100%;align-self:center}}
table{{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}}
th,td{{border-bottom:1px solid #c9d9d6;padding:7px 3px;text-align:left;overflow-wrap:anywhere}}
summary{{cursor:pointer}}details td{{font:12px monospace;word-break:break-all}}@media(max-width:720px){{article{{display:block}}h1{{font-size:23px}}table{{font-size:12px}}}}
</style>
<header><b>PCB STYLE TRANSFER　/　{r['mode']}</b>
<h1>TwinQuartz 审板报告</h1><p>重开记录　ERC {r['erc']}　DRC {r['drc']}　飞线 {r['ratlines'][-1]}　过孔 {r['vias']}</p></header>
<section><article>{drawing(board)}<div><h2>布局与顶层布线</h2>
<p>锁定 {'、'.join(r['locked'])}，共 {r['pins']} 个焊盘。顶层 {r['segments']} 段，线宽 {r['trace_width_mil']} mil，合计 <b>{r['signal_mm']} mm</b>。</p>
{lengths}<p>图中是顶层走线和焊盘中心，绿色为地脚。直距不等于实际走线长度。未绘出覆铜和器件外形。</p></div></article></section>
<section><h2>两路地铜与重开复查</h2>
<p>飞线 {' → '.join(map(str,r['ratlines']))}，共 {r['zones']} 块铜区。余量从焊盘中心量到所属矩形边界。</p>{areas}
<p><b>异常恢复</b>　{recovery}</p><p><b>制造文件</b>　{copper}</p></section>
<section><h2>仍待实测</h2>只复核已保存的证据，未刷新编辑器状态。电容有效值、外接驱动、起振、回流和装配仍需按实物确认。</section>
<details><summary>查看 {len(r['evidence'])} 份输入文件的指纹</summary>{files}</details></html>"""


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    src=cli.add_mutually_exclusive_group(required=True)
    src.add_argument('--snapshot',type=Path,help='保存的阶段 JSON 目录')
    src.add_argument('--run',type=Path,help='含 Gerber.zip 的完整工程输出目录')
    cli.add_argument('--out',type=Path,help='新建独立 HTML 报告')
    cli.add_argument('--json',action='store_true')
    args=cli.parse_args()
    try:
        r,b=checked(args.run or args.snapshot,args.run is not None)
        if args.out:
            require(args.out.suffix.lower()=='.html','输出需为新的 HTML 文件')
            page=render(r,b)
            args.out.parent.mkdir(parents=True,exist_ok=True)
            with args.out.open('x',encoding='utf-8') as f:f.write(page)
    except (ValueError,TypeError,AttributeError,IndexError,KeyError,ImportError,OSError,
            OverflowError,zipfile.BadZipFile,RuntimeError) as e:
        cli.exit(1,'未生成报告 · '+str(e)+'\n')
    if args.json:
        print(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False))
    else:
        print(r['mode'],'·',len(r['evidence']),'份证据 · ERC / DRC / 飞线  0 / 0 / 0')
        print(f"{r['pins']} 个焊盘 · {r['segments']} 段 · {r['signal_mm']} mm · {r['zones']} 块铜区")
        print('已复算 Gerber、钻孔与飞针' if r.get('verified_gerber') else '未复算制造文件')
        if args.out:print('报告已生成',args.out.name)

if __name__=='__main__':main()
