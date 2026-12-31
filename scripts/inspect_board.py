#!/usr/bin/env python3
"""Read a local JLCEDA Pro board through an isolated copy. Python 3.8+."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

from board_review import publish_local
from run import HERE, Run, save, sha


def fingerprint(source):
    for ext in ('-wal', '-shm', '-journal'):
        if Path(str(source) + ext).exists():
            raise ValueError('工程有数据库旁文件，请使用已保存并关闭的独立 .eprj2 导出件')
    stat = source.stat()
    result = dict(sha256=sha(source), size=stat.st_size, mtime_ns=stat.st_mtime_ns)
    if source.stat().st_mtime_ns != stat.st_mtime_ns:
        raise RuntimeError('读取期间源文件有变化，停止复查')
    return result


def erc_findings(d):
    """Project-wide issues can be returned on each page. Keep their native identities."""
    seen = {}
    for n, page in enumerate(d['erc']):
        for issue in page['issues']:
            key = json.dumps(issue, sort_keys=True, ensure_ascii=False)
            parts = issue.get('primitives', [])
            if not parts or not all(p and p.get('sheet') and p.get('primitiveId') for p in parts):
                key = (n, key)
            seen[key] = issue
    return list(seen.values())


def counts(d):
    if not d['layout'] or not d['copper_layers'] or d['unit'] != 'mil':
        raise ValueError('无有效器件、叠层或坐标单位')
    return dict(pcb=d['pcb'], components=len(d['layout']),
                pins=sum(len(c['pins']) for c in d['layout'].values()),
                segments=len(d['lines']), vias=len(d['vias']) + len(d['other_vias']),
                pours=len(d['pours']), ratlines=d['ratlines'],
                drc=len(d['issues']), drc_ok=d['passed'] and not d['issues'],
                pages=len(d['erc']), erc=len(erc_findings(d)) if d['erc'] else None,
                erc_ok=all(p['ok'] and not p['issues'] for p in d['erc']) if d['erc'] else None,
                warnings=d['warnings'])


class Inspection(Run):
    def __init__(self, args):
        self.start, self.sid = time.monotonic(), None
        self.ex = shutil.which(args.cli)
        if not self.ex:
            raise ValueError('请用 --cli 指定嘉立创专业版可执行文件或设置 LCEDA_CLI')
        self.source = Path(args.source).expanduser().resolve(strict=True)
        if self.source.suffix.lower() != '.eprj2' or not self.source.is_file():
            raise ValueError('仅接受本机单文件 .eprj2，不读取在线工程或拆分文件夹')
        self.key = args.pcb
        self.grid = getattr(args, 'grid_4mil', False)
        self.comparison = getattr(args, 'compare', None)
        self.label = getattr(args, 'label', '对照版')
        self.path = Path(args.out).expanduser().resolve()
        if HERE.parent in self.path.parents or Path(args.out).expanduser().is_symlink():
            raise ValueError('请在 Skill 和代码仓库外新建私有输出目录')
        self.design = self.project = self.path / 'review.eprj2'

    def capture(self):
        occupied = {s['sessionId'] for s in self.cli('session', 'list')}
        response = self.cli('open', '--headless', '--path', str(self.project))
        sid = response.get('sessionId')
        if not isinstance(sid, str) or not re.fullmatch('[a-fA-F0-9-]+', sid) or sid in occupied:
            raise RuntimeError('无法确认是新会话，未调用或关闭该会话')
        self.sid = sid
        self.guard()
        time.sleep(2)
        self.guard()
        return self.cli('invoke', '--session', sid, '--timeout', '150000',
                        '--code-file', str(HERE / 'read_pcb.js'),
                        '--args', json.dumps({'pcb': self.key}, ensure_ascii=False))

    def audit(self):
        before = fingerprint(self.source)
        self.path.mkdir(mode=0o700, parents=True, exist_ok=False)
        record = {'before': before, 'unchanged': False, 'complete': False}
        try:
            shutil.copyfile(self.source, self.project)
            if sha(self.project) != before['sha256'] or fingerprint(self.source) != before:
                raise RuntimeError('副本校验失败')
            self.event('副本校验完成。仅向新建无界面会话发送查询。')
            try:
                d = self.capture()
            finally:
                self.close()
            summary = counts(d)
            save(self.path / 'board.json', d)
            save(self.path / 'summary.json', summary)
            publish_local(self.path, d, erc_findings(d), summary, self.source.stem,
                          self.comparison, self.label, self.grid)
            record['evidence'] = {name: sha(self.path / name)
                                  for name in ('board.json', 'review.json')}
            record['complete'] = True
        finally:
            try:
                record['after'] = fingerprint(self.source)
                record['unchanged'] = record['after'] == before
                if not record['unchanged']:
                    raise RuntimeError('原件指纹变化，本次结果无效')
            finally:
                record['complete'] &= record['unchanged']
                save(self.path / 'integrity.json', record)
        print(json.dumps(summary, ensure_ascii=False))
        self.event('原件 SHA-256、大小、修改时间均未变化。')
        return d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, help='已保存的本机 .eprj2')
    parser.add_argument('--out', required=True, help='尚不存在的私有结果目录')
    parser.add_argument('--pcb', help='多 PCB 时指定唯一板名或 UUID')
    parser.add_argument('--grid-4mil', action='store_true', help='仅对确认使用 4 mil 网格的板补偿真实焊盘内的端点偏差')
    parser.add_argument('--compare', help='可选，同一引脚网络的另一版 board.json')
    parser.add_argument('--label', default='对照版', help='对照快照的来源名称')
    parser.add_argument('--cli', default=os.getenv('LCEDA_CLI', 'lceda-pro'))
    try:
        Inspection(parser.parse_args()).audit()
    except Exception as exc:
        print('读取失败，不能据此判定通过。', exc, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
