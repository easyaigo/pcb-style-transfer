"""Check the exact intended TwinQuartz fault, not just the presence of DRC errors."""
import argparse,json
from pathlib import Path
from validation import norm,require,check_counts

def verify_fault(test,before,port):
    check_counts(before)
    check_counts(test['restored'])
    require(test['expectedPair']==['IN_A','GND_A'],'wrong fault pair')
    seen=test['observed']
    require(seen['drc'] is False and seen['issues'] and test['removed'] is True
            and test['stable'] is True,'negative test inconclusive')
    count=0
    for group in seen['issues']:
        require(group['name']=='Clearance Error' and group.get('list'),'expected clearance issue not found')
        for kind in group['list']:
            require(bool(kind['list']),'empty DRC issue')
            for item in kind['list']:
                raw=item['explanation']['errData']
                require(type(raw['minDistance']) in (float,int) and raw['minDistance']==0
                        and all(type(v) is int for v in raw['layerIds']) and 1 in raw['layerIds'],
                        '原始间距或层号异常')
                objects={item[k]['typeName']:item[k]['suffix'] for k in ('obj1','obj2')}
                pad=objects.get('TH Pad',objects.get('Hole'))
                require(item['errorType']=='Clearance Error' and item['layer']=='Top Layer'
                        and objects.get('Track','').startswith('(IN_A): ')
                        and pad=='(GND_A): '+port+'_2'
                        and item['explanation']['param']['minDistance']=='0mil'
                        and all(raw[o+'Suffix']==item[o]['suffix'] for o in ('obj1','obj2')),
                        '目标不符 · 需要 IN_A 到 GND_A 的 '+port+'.2 顶层零间距错误')
                count+=int('TH Pad' in objects)
    require(count>0,'missing target pad')
    for key in ('layout','nets','lines','pours','vias','ratlines','drc','issues','stack','layers','filled'):
        require(test['restored'][key]==before[key],'recovery mismatch '+key)
    require(before['drc'] is True and before['issues']==[] and before['ratlines']==0
            and before['filled']==8 and before['saved'] is True,'恢复后仍有异常')

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('data',type=Path)
    cli.add_argument('--demo-wrong-net',action='store_true')
    args=cli.parse_args()
    try:
        def read(k):
            return norm(json.loads((args.data/(k+'.json')).read_text(encoding='utf-8')))
        test,before=read('challenge'),read('verify')
        port=read('profile')['groups'][0]['port']
        if args.demo_wrong_net:
            test['observed']['issues'][0]['list'][0]['list'][0]['obj2']['suffix']='(GND_B): J6_2'
        verify_fault(test,before,port)
        print('命中 · IN_A 到 GND_A 的 '+port+'.2 焊盘，顶层间距 0 mil')
        print('撤回并复核 · 11 项一致，DRC 0，飞线 0')
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError) as e:
        cli.exit(1,'拦截 · '+str(e)+'\n')
if __name__=='__main__':main()
