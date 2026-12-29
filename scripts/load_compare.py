"""Compare the TwinQuartz load placement without conflating branch and net length."""
import argparse,json,math
from pathlib import Path
from validation import validate_board,require

ROOT=Path(__file__).resolve().parents[1]/'examples/captured'

def measure(folder):
    def read(name):return json.loads((folder/(name+'.json')).read_text(encoding='utf-8'))
    p=read('profile')
    require(p['style'] is True,'需要个人布局')
    y=p.pop('loadYMil',340)
    result=validate_board(folder,(folder/'challenge.json').exists())
    routes=read('recheck')['lines']
    # The template routes in increasing y. Count all explicit segments between
    # each load and the corresponding crystal pin, only if they form one chain.
    branches={}
    for net in result['each_net_mm']:
        edges=[r[2:6] for r in routes if r[0]==net and y<=min(r[3],r[5]) and max(r[3],r[5])<=535]
        require(sum(abs(y1-y2) for x1,y1,x2,y2 in edges)==535-y and
                result['traces'][net]['branches']==0,'需逐端布线，存在分叉、跨段或绕行')
        branches[net]=round(.0254*sum(math.hypot(x1-x2,y1-y2) for x1,y1,x2,y2 in edges),5)
    return p,dict(y_mil=y,signal_mm=result['signal_mm'],branches_mm=branches,
                  direct_mm=result['cap_to_crystal_pad_straight_mm'],vias=result['vias'])

def compare(a,b):
    p,left=measure(a)
    q,right=measure(b)
    require(p==q,'除电容高度外的布局或布线参数不同')
    return dict(before=left,after=right)

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('old',type=Path,nargs='?',default=ROOT/'compact')
    cli.add_argument('new',type=Path,nargs='?',default=ROOT/'near')
    cli.add_argument('--json',action='store_true')
    args=cli.parse_args()
    try:r=compare(args.old,args.new)
    except (ValueError,KeyError,OSError,TypeError,IndexError) as e:cli.exit(1,'无法对照 · '+str(e)+'\n')
    if args.json:
        print(json.dumps(r,ensure_ascii=False,indent=2))
        return
    a,b=r['before'],r['after']
    print(f"电容 Y  {a['y_mil']} → {b['y_mil']} mil   四网共 {a['signal_mm']} → {b['signal_mm']} mm")
    for n,v in a['branches_mm'].items():
        print(f"{n:5s}  电容至晶体走线 {v:.5f} → {b['branches_mm'][n]:.5f} mm")
    print('比较重开快照的显式走线。起振与负载匹配仍需实测。')
if __name__=='__main__':main()
