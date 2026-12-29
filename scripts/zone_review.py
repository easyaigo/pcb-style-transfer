"""Measure the nominal TwinQuartz copper split on each layer before Gerber verification."""
from pathlib import Path
import argparse,json,math
from validation import STACK,copper_shapes,validate_profile,norm,require

def review_zones(p, board):
    validate_profile(p)
    shapes=board['pours']
    require(len(shapes)==8, 'zone contour 数量应为 8')
    rectangles={}
    for net,layer,definition in shapes:
        key=(net,layer)
        require(type(layer) is int and layer in STACK and net in ('GND_A','GND_B')
                and key not in rectangles,'zone contour 网名、层或重复区域异常')
        kind,x,top,w,h,r,angle=definition['polygon']
        require(kind=='R' and r==angle==0 and all(type(a) in (int,float) and
                math.isfinite(a) for a in (x,top,w,h)) and w>0 and h>0,'zone contour 需轴对齐矩形')
        rectangles[key]=(x,top-h,x+w,top)
    metrics=[]
    for layer in STACK:
        left,right=[rectangles['GND_'+n,layer] for n in 'AB']
        gap=right[0]-left[2]
        require(gap==p['splitGapMil'],f'zone contour 层 {layer} 间隔 {gap:g} mil，预期 {p["splitGapMil"]} mil')
        margin=[]
        for net in ('GND_A','GND_B'):
            x0,y0,x1,y1=rectangles[net,layer]
            pads=[(x,y) for c in board['layout'].values() for _,name,x,y in c['pins'] if name==net]
            require(len(pads)==3,f'{net} 地脚数异常')
            for x,y in pads:
                m=min(x-x0,x1-x,y-y0,y1-y)
                require(m>0,f'层 {layer} {net} 地脚中心落在轮廓外或边界')
                margin.append(m)
        metrics.append(dict(layer=layer,gap_mil=gap,min_pad_margin_mil=min(margin)))
    require(sorted(shapes)==copper_shapes(p),'zone contour 退边或范围变化')
    return metrics

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('data',type=Path)
    cli.add_argument('--demo-touch',action='store_true')
    args=cli.parse_args()
    try:
        def read(name):
            return norm(json.loads((args.data/(name+'.json')).read_text(encoding='utf-8')))
        p,board=read('profile'),read('recheck')
        if args.demo_touch:
            for net,layer,shape in board['pours']:
                if (net,layer)==('GND_A',15):
                    shape['polygon'][3]+=p['splitGapMil']
        for m in review_zones(p,board):
            print('层 {layer:2}  两区间隔 {gap_mil:g} mil  地脚中心最小余量 {min_pad_margin_mil:g} mil'.format(**m))
        print('轮廓通过 · 实际铜图与钻孔另查')
    except (OSError,TypeError,ValueError,KeyError,IndexError,AttributeError) as e:
        cli.exit(1,'拦截 · '+str(e)+'\n')

if __name__=='__main__':main()
