#!/usr/bin/env python3
"""Record ONLY the newly launched CLI PTY + the matching run's PNG snapshots.

Linux: python3 -B scripts/record_live.py --out runs/test [--challenge]
Requires pycairo, PyGObject with PangoCairo, and FFmpeg with libx264.
The PTY is recorded losslessly as asciinema v2 UTF-8 output. The MP4 is
composed during execution from that PTY, the monotonic clock, and images
published by this run. No desktop/window capture or post-run reconstruction.
"""
import argparse
import codecs
from collections import deque
import errno
import fcntl
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import struct
import subprocess
import sys
import termios
import time

import cairo
import gi
gi.require_version('Pango', '1.0')
gi.require_version('PangoCairo', '1.0')
from gi.repository import Pango, PangoCairo

ROOT = Path.cwd()
WIDTH, HEIGHT, FPS = 1920, 1080, 12
BG, PANEL = '0A2B2C', '051A1D'
LIGHT, SECONDARY, FAINT, CYAN, ORANGE = 'F2F8F6', 'B6CDCA', '849E9B', '72E4C3', 'FFC37A'
CSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def color(ctx, hexcode):
    ctx.set_source_rgb(*(int(hexcode[i:i+2], 16)/255 for i in (0,2,4)))


def rect(ctx, x, y, w, h, fill):
    color(ctx, fill)
    ctx.rectangle(x, y, w, h)
    ctx.fill()


def clock(sec):
    tenths = int(sec*10)
    return f'{tenths//600:02d}:{tenths%600//10:02d}.{tenths%10}'


def layout(ctx, text, px, bold=False, mono=False):
    result = PangoCairo.create_layout(ctx)
    font = Pango.FontDescription()
    font.set_family("Noto Sans Mono CJK SC" if mono else "Noto Sans CJK SC")
    font.set_absolute_size(px*Pango.SCALE)
    if bold:
        font.set_weight(Pango.Weight.BOLD)
    result.set_font_description(font)
    if hasattr(Pango, 'attr_insert_hyphens_new'):
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_insert_hyphens_new(False))
        result.set_attributes(attrs)
    result.set_text(text, -1)
    result.set_spacing(1*Pango.SCALE)
    return result


def text(ctx, x, y, message, px, fill=LIGHT, bold=False, mono=False, right=False, limit=None):
    s = layout(ctx, message, px, bold, mono)
    w, h = s.get_pixel_size()
    if limit and w > limit:
        s.set_width(limit * Pango.SCALE)
        s.set_ellipsize(Pango.EllipsizeMode.END)
        w, h = s.get_pixel_size()
    color(ctx, fill)
    ctx.move_to(x-w if right else x, y-h/2)
    PangoCairo.show_layout(ctx,s)


class Live:
    def __init__(self, run):
        self.run = run
        self.events = run/'events.jsonl'
        self.rows = deque(maxlen=40)
        self.tail = ''
        self.offset = 0
        self.phase = '启动'
        self.shot = None
        self.shot_phase = ''
        self.shot_time = 0
        self.dirty = True
        self.surface = cairo.ImageSurface(cairo.FORMAT_RGB24, WIDTH, HEIGHT)
        self.ctx = cairo.Context(self.surface)

    def output(self, chunk):
        pieces = (self.tail + chunk).split('\n')
        self.tail = pieces[-1]
        for line in pieces[:-1]:
            self.rows.append(CSI.sub('', line.rstrip('\r').expandtabs(4)))
        self.dirty = True

    def events_now(self):
        if not self.events.is_file():
            return
        # A partially written line is retried on the next frame.
        with self.events.open('rb') as src:
            src.seek(self.offset)
            for raw in src:
                if not raw.endswith(b'\n'):
                    break
                item = json.loads(raw)
                self.phase = item.get('phase') or self.phase
                if item.get('image'):
                    p = (self.run/item['image']).resolve()
                    p.relative_to(self.run.resolve())
                    if p.suffix.lower() != '.png':
                        raise ValueError('Expected PNG capture')
                    if not p.is_file():
                        break
                    self.shot = cairo.ImageSurface.create_from_png(str(p))
                    self.shot_phase = self.phase
                    self.shot_time = float(item['t'])
                self.offset += len(raw)
                self.dirty = True

    def logs(self, x, y, w, h):
        c = self.ctx
        rect(c,x,y,w,h,PANEL)
        rows = list(self.rows) + ([self.tail] if self.tail else [])
        items = []
        room = h-42
        size = 25 if self.shot else 31
        offset = 0
        for i, row in enumerate(reversed(rows)):
            command = bool(re.search(r'^(?:[0-9.]+ +)?\$ ', row))
            label = layout(c, row, size, mono=True)
            label.set_width((w-48)*Pango.SCALE)
            label.set_wrap(Pango.WrapMode.WORD_CHAR)
            height = label.get_pixel_size()[1]
            if height+offset > room and items:
                break
            tint = (CYAN if command else LIGHT) if i < 2 else (SECONDARY if i < 6 else FAINT)
            if '中止' in row or 'Traceback' in row:
                tint = ORANGE
            items.append((height, label, tint, i==0))
            offset += height+12
        c.save()
        c.rectangle(x,y+5,w,h-10)
        c.clip()
        pos = y+16
        for height, label, tint, active in reversed(items):
            if active:
                rect(c,x,pos+5,5,max(1,height-8),CYAN)
            color(c,tint)
            c.move_to(x+23,pos)
            PangoCairo.show_layout(c,label)
            pos += height+12
        c.restore()

    def redraw(self):
        c=self.ctx
        rect(c,0,0,WIDTH,HEIGHT,BG)
        text(c,44,54,'个人风格绘制迁移skill',40,LIGHT,True)
        text(c,1876,56,'嘉立创 EDA   /   实时终端与阶段图',30,CYAN,right=True)
        rect(c,44,108,1832,2,'31534F')
        text(c,44,156,self.phase,36,LIGHT,True,limit=1360)
        text(c,44,222,'CLI 进程输出',25,CYAN,True)
        w = 1832
        if self.shot:
            iw, ih = self.shot.get_width(), self.shot.get_height()
            pane = min(1104, max(902, round(718*iw/ih)))
            w -= pane+24
            x = 1876-pane
            text(c,x,222,'原生阶段图   /   '+self.shot_phase,25,CYAN,True,limit=pane-210)
            text(c,1876,222,'T+'+clock(self.shot_time),24,SECONDARY,False,True,True)
            rect(c,x,254,pane,712,PANEL)
            s = min(pane/iw,712/ih)
            x0, y0 = round(x+(pane-iw*s)/2),round(254+(712-ih*s)/2)
            c.save()
            c.translate(x0,y0)
            c.scale(s,s)
            # Back all transparent native pixels with white, including source.png.
            rect(c,0,0,iw,ih,'FFFFFF')
            c.set_source_surface(self.shot,0,0)
            c.get_source().set_filter(cairo.FILTER_BEST)
            c.rectangle(0,0,iw,ih)
            c.fill()
            c.restore()
        self.logs(44,254,w,712)
        rect(c,44,992,1832,2,'31534F')
        text(c,44,1034,'实时采集本次命令输出，阶段图在 EDA 返回后更新。',24,SECONDARY)
        self.dirty=False

    def frame(self, elapsed, status=None):
        self.events_now()
        if self.dirty:
            self.redraw()
        c = self.ctx
        rect(c,1440,119,447,70,BG)
        text(c,1876,156,'T+'+clock(elapsed),35,INK_COLOR(status),True,True,True)
        rect(c,1180,1002,710,68,BG)
        if status is None:
            label = '正在录制    /    1×'
            c.arc(1667,1035,6+elapsed%1.0*3,0,6.284)
            color(c,CYAN)
            c.fill()
        else:
            label = f'进程已结束    /    退出码 {status}'
        text(c,1876,1034,label,24,INK_COLOR(status),True,right=True)
        self.surface.flush()
        return self.surface.get_data()


def INK_COLOR(status):
    return CYAN if status in (None,0) else ORANGE


def record(cmd, run, out, cwd=ROOT):
    if run.exists() or run.is_symlink():
        raise FileExistsError(f'Use a new run name. {run} exists')
    out.mkdir(parents=True,exist_ok=False)
    scene = Live(run)
    mp4 = out/'live.mp4'
    args = ['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-n',
            '-f','rawvideo','-pix_fmt','bgr0','-s',f'{WIDTH}x{HEIGHT}','-r',str(FPS),
            '-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-threads','4',
            '-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(mp4)]
    master, slave = pty.openpty()
    fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',35,120,0,0))
    encoder = subprocess.Popen(args,stdin=subprocess.PIPE)
    decoder=codecs.getincrementaldecoder('utf-8')('replace')
    child = None
    ended = None
    frames = 0
    output_error = None
    try:
        with (out/'terminal.cast').open('x',encoding='utf-8') as cast:
            header=dict(version=2,width=120,height=35,timestamp=int(time.time()),
                        title='嘉立创 EDA · 个人风格绘制迁移skill',command=shlex.join(cmd),
                        env={'TERM':'xterm-256color','SHELL':'/bin/bash'})
            def log(row):
                cast.write(json.dumps(row,ensure_ascii=False)+'\n')
                cast.flush()
            log(header)
            start = time.monotonic()
            child = subprocess.Popen(cmd,cwd=cwd,stdin=slave,stdout=slave,stderr=slave,
                                     start_new_session=True,env={**os.environ,'PYTHONUNBUFFERED':'1',
                                                                 'TERM':'xterm-256color'})
            os.close(slave)
            slave = None
            eof = False
            while True:
                now = time.monotonic()-start
                status = child.poll()
                if status is not None and ended is None:
                    ended = now
                if ended is not None and now >= ended+3:
                    break
                pending = not eof and bool(select.select([master],[],[],0)[0])
                if output_error is None and now >= frames/FPS and not pending:
                    try:
                        encoder.stdin.write(scene.frame(now if ended is None else ended,status))
                    except Exception as exc:
                        # Preserve the CLI run and real PTY capture even if encoding fails.
                        output_error = exc
                    frames+=1
                    continue
                delay = .04 if output_error is not None else max(0, min(.05,frames/FPS-now))
                if eof:
                    time.sleep(delay)
                    continue
                if not select.select([master],[],[],delay)[0]:
                    continue
                try:
                    data = os.read(master,65536)
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
                    data=b''
                eof = not data
                chunk = decoder.decode(data,final=eof)
                if chunk:
                    log([round(time.monotonic()-start,5),'o',chunk])
                    scene.output(chunk)
                    sys.stdout.write(chunk)
                    sys.stdout.flush()
            result=child.wait()
    finally:
        os.close(master)
        if slave is not None:
            os.close(slave)
        try:
            encoder.stdin.close()
        except BrokenPipeError:
            pass
        video_status=encoder.wait()
    if output_error:
        raise RuntimeError('Movie recording failed. Inspect the captured terminal.cast') from output_error
    if video_status:
        raise RuntimeError(f'FFmpeg exited with {video_status}')
    print(f'CLI {ended:.2f} s | video {frames/FPS:.2f} s including 3 s final hold | {out}')
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--profile',type=Path)
    parser.add_argument('--challenge', action='store_true')
    args=parser.parse_args()
    run=args.out
    command=[sys.executable, '-B',os.path.relpath(Path(__file__).resolve().with_name('run.py')),
             '--out', str(run)]
    if args.challenge:
        command.append('--challenge')
    if args.profile:
        command.extend(['--profile',str(args.profile)])
    sys.exit(record(command,run,run.with_name(run.name+'_record')))
