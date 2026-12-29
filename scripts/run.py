#!/usr/bin/env python3
"""Build a new TwinQuartz coupon in a fresh workspace. No pre-existing editor is targeted."""
import argparse,os,subprocess as sp,sys,base64,tempfile,time,re,json,shutil,hashlib
from pathlib import Path
from validation import validate_profile,check_output,load_profile
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(path):return {str(f.relative_to(path)):sha(f) for f in sorted(path.rglob('*')) if f.is_file() and not any(x.startswith('.') for x in f.relative_to(path).parts)}
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
class Run:
 def __init__(self,args):
    self.args=args; self.start=time.monotonic();self.sid=None
    self.cfg=load_profile(args.profile)
    self.ex=shutil.which(args.cli)
    if not self.ex:raise ValueError('Specify lceda-pro via --cli')
    if not args.until:
        import cairo, numpy, cv2  # fail before opening the editor if the copper checker is unavailable
    self.path=Path(args.out).resolve()
    if HERE.parent/'assets' in self.path.parents or Path(args.out).is_symlink():
        raise ValueError('请使用模板目录外的新目录')
    self.path.mkdir(parents=True,exist_ok=False)
    self.logs=self.path/'data';self.logs.mkdir()
    self.design=self.path/'TwinQuartz';self.project=self.design/'TwinQuartz.eprj3'
 def event(self,txt,phase=None,image=None):
    row={'t':round(time.monotonic()-self.start,3),'text':txt}
    if phase:row['phase']=phase
    if image:row['image']=image
    with (self.path/'events.jsonl').open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    print("%.2f"%row['t'],txt,flush=True)
 def cli(self,*args):
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        pr=sp.run([self.ex,*args],stdout=out,stderr=err,timeout=170)
        out.seek(0);err.seek(0);raw=out.read()
        if not raw:raise RuntimeError(err.read().decode(errors='replace')[-500:])
        d=json.loads(raw)
        if not d.get('ok') or pr.returncode:raise RuntimeError(str(d.get('error','CLI failed'))[:440])
        return d['value']
 def open(self):
    self.event('$ lceda-pro open --headless --path TwinQuartz/TwinQuartz.eprj3')
    d=self.cli('open','--headless','--path',str(self.project))
    self.sid=d['sessionId']
    if not re.fullmatch('[a-fA-F0-9-]+',self.sid):raise RuntimeError('bad session')
    self.guard();time.sleep(2.5)
 def guard(self):
    matches=[x for x in self.cli('session','list') if x.get('sessionId')==self.sid and x.get('status')=='alive' and x.get('origin')=='cli' and x.get('headless') and Path(x.get('path','')).resolve() in (self.project,self.design)]
    if len(matches)!=1:raise RuntimeError('Cannot verify new headless workspace. Stop.')
 def close(self):
    if self.sid:
        self.guard()
        self.cli('session','close','--session',self.sid,'--destroy')
        for _ in range(6):
            if not any(x['sessionId']==self.sid and x.get('status')=='alive' for x in self.cli('session','list')):break
            time.sleep(.5)
        else:raise RuntimeError('Session still active')
        self.sid=None;self.event('本次无界面会话已关闭。')
 def step(self,name,title):
    self.guard()
    self.event('$ lceda-pro invoke --session $SID --code-file '+name+'.js',title)
    js=(HERE/'common.js').read_text()+'\n'+(HERE/(name+'.js')).read_text()
    target=self.logs/(name+'.js');target.write_text(js)
    d=self.cli('invoke','--session',self.sid,'--code-file',str(target),'--args',json.dumps(self.cfg),'--timeout','140000')
    pic=d.pop('image',None)
    if pic:
        raw=base64.b64decode(pic)
        ext='.png' if raw.startswith(b'\x89PNG') else '.jpg' if raw.startswith(b'\xff\xd8') else '.webp'
        pic=name+ext;(self.path/pic).write_bytes(raw)
    if d.get('gerber'):
        (self.path/'Gerber.zip').write_bytes(base64.b64decode(d.pop('gerber')))
    if name == 'prepare':
        self.cfg['groups']=d['groups']
        validate_profile(self.cfg)
        save(self.logs/'profile.json', self.cfg)
    save(self.logs/(name+'.json'),d)
    self.event(d['msg'],image=pic)
    if name=='prepare':
        self.event('引脚网名与间距匹配 · '+' / '.join(g['port']+' → '+g['crystal'] for g in self.cfg['groups']))
    if name=='route':
        self.event('4 条信号网总长 %.2f mm'%d['lengthMM'])
    if name=='challenge':
        self.event('图为故障现场 · 已复核撤回后的坐标、走线与铜区' if not d['error'] else '故障核对失败')
    return d
 def run(self):
    self.event('$ lceda-pro doctor','开始  /  独立工程')
    d=self.cli('doctor')
    if not d.get('connected') or not d.get('versionMatch'): raise RuntimeError('Bridge not ready')
    self.event('嘉立创专业版 '+d['bridgeVersion']+' · 连接正常')
    shutil.copytree(HERE.parent/'assets',self.design)
    save(self.logs/'request.json',self.cfg);save(self.logs/'input.json',tree(self.design))
    save(self.logs/'client.json',{'version':d['bridgeVersion'],'connected':d['connected'],'versionMatch':d['versionMatch']})
    self.event('新建双路无源晶体负载板 · 40.64 × 25.40 mm')
    self.event('已启用个人布局偏好 · 信号脚对齐' if self.cfg['style'] else '对照组 · 宽松布局')
    if self.cfg.get('loadYMil'):
        self.event('负载电容 Y 坐标 '+str(self.cfg['loadYMil'])+' mil · 晶体和接口不动')
    try:
        self.open()
        for name,title in [('source','01  原理图检查'),('prepare','02  导入网络'),('place','03  布局'),('route','04  局部布线'),('pour','05  分区铺铜'),('verify','06  保存检查')]:
            d=self.step(name,title)
            if d.get('error'):raise RuntimeError(d['error'])
            if self.args.until==name:return
            if name=='pour' and self.args.challenge:
                c=self.step('challenge','05b  故障与恢复')
                if c.get('error'):raise RuntimeError(c['error'])
        self.close();time.sleep(1.5)
        self.event('重新打开同一工程，独立读取保存结果。','07  重新打开')
        self.open()
        v=self.step('recheck','08  复查与导出')
        if v.get('error'):raise RuntimeError(v['error'])
    finally:self.close()
    self.event('核对重开几何、飞针、钻孔和四层 Gerber','09  制造文件复查')
    result,copper=check_output(self.path, self.args.challenge)
    save(self.logs/'copper.json',copper)
    save(self.logs/'output.json',tree(self.design))
    save(self.path/'summary.json',result)
    self.event('22 个通孔 · 6 网各自连通 · 双地未混接')
    self.event('复查通过 · %.2f mm 信号线 · 0 过孔 · 0 飞线'%result['signal_mm'])
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('--cli',default=os.environ.get('LCEDA_CLI','lceda-pro'))
 p.add_argument('--out')
 p.add_argument('--check-profile',action='store_true',help='离线核对参数，不启动 EDA 或创建目录')
 p.add_argument('--until',choices=['source','prepare','place','route','pour','verify'])
 p.add_argument('--challenge',action='store_true')
 p.add_argument('--profile',default=str(HERE.parent/'references/style.json'))
 args=p.parse_args()
 if args.check_profile:
    if args.until or args.challenge or args.out:p.error('配置预检不能与写板选项并用')
    try:cfg=load_profile(args.profile)
    except (ValueError,OSError) as e:p.error(str(e))
    print('预检通过 · 线宽 {trackMil} mil · 退边 {edgeMil} mil · 分区 {splitGapMil} mil'.format(**cfg))
    print('接口中心 / mil',' '.join(g['domain']+'='+str(g['center']) for g in cfg['groups']))
    sys.exit(0)
 if not args.out:p.error('写板需要 --out')
 try:r=Run(args)
 except (OSError,ValueError,ImportError) as e:p.error(str(e))
 try:r.run()
 except Exception as e:
    r.event('中止 · '+str(e)[:150]);raise
