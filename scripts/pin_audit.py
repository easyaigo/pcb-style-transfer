"""Independent pin/layout check for the two ordered TwinQuartz roles."""
import argparse
import json
from pathlib import Path


def audit_pins(profile, layout, nets, placed=True):
    mapping = {}
    refs = set()
    for g in profile['groups']:
        x = g['center']
        ip, ground, op = [role+'_'+g['domain'] for role in ('IN','GND','OUT')]
        dx, y = (150,profile.get("loadYMil",340)) if profile['style'] else (240,300)
        rows = [(g['port'], x,160,0, [ip,ground,op], [-100,0,100]),
                (g['crystal'],x,535,0,[ip,op],[-96,96]),
                (g['bias'],x,760,0,[ip,op],[-150,150]),
                (g['caps'][0],x-dx,y,180,[ip,ground],[50,-50]),
                (g['caps'][1],x+dx,y,0,[op,ground],[-50,50])]
        for ref,cx,cy,rotation,expected,offsets in rows:
            refs.add(ref)
            part=layout[ref]
            if placed and (part['fixed'] is not (ref==g['port']) or
                           (part['x'],part['y'],part['angle']%360)!=(cx,cy,rotation)):
                raise ValueError(ref+' 锁位、坐标或方向不符')
            if len(part['pins'])!=len(expected):
                raise ValueError(ref+' 焊盘数量不符')
            for index,(pin,net,offset) in enumerate(zip(part['pins'],expected,offsets),1):
                key=ref+'.'+str(index)
                if pin[:2]!=[str(index),net]:
                    raise ValueError(f'{key} 应接 {net}，读到 {pin[1]}')
                if placed and pin[2:]!=[cx+offset,cy]:
                    raise ValueError(key+' 焊盘坐标与封装方向不符')
                mapping.setdefault(net,[]).append(key)
    if (set(layout)!=refs or len(refs)!=10 or len(mapping)!=6
            or sorted_pairs(mapping)!=sorted_pairs(nets)):
        raise ValueError('引脚与网表清单不一致')
    return mapping


def sorted_pairs(nets):
    return sorted((n,sorted(p)) for n,p in nets.items())


def main():
    from validation import norm,validate_profile
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('data',type=Path)
    cli.add_argument('--demo-swap',action='store_true',help='在内存中改接一个电容地脚')
    args=cli.parse_args()
    try:
        profile=json.loads((args.data/'profile.json').read_text(encoding='utf-8'))
        validate_profile(profile)
        snapshot=norm(json.loads((args.data/'recheck.json').read_text(encoding='utf-8')))
        if args.demo_swap:
            ref=profile['groups'][0]['caps'][0]
            snapshot['layout'][ref]['pins'][1][1]='GND_B'
        nets=audit_pins(profile,snapshot['layout'],snapshot['nets'])
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError) as exc:
        cli.exit(1,'拦截 · '+str(exc)+'\n')
    for n,pins in sorted(nets.items()):
        print(n,' '.join(pins))
    print('核对通过 · 10 个元件，22 个焊盘，6 个网')


if __name__=='__main__':
    main()
