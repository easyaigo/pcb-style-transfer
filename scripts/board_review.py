"""Offline review of an isolated inspect_board snapshot."""
from mount_review import mounting
import oscillator_review
import decision_notes
from run import save
from review_html import render
from validation import read_json
from placement_delta import compare
from floating_review import floating_review
from pin_review import Board, pin_cards, signal_review, describe


def erc_evidence(d, issue):
    messages, names = [], []
    for p in issue.get('primitives') or []:
        if not p:
            continue
        name = str(p.get('name') or '').split('(')[0]
        pages = [page for page in d['erc'] if p.get('sheet') and page.get('uuid') == p['sheet']]
        found = [(page.get('name'), c) for page in pages for c in page.get('items', [])
                 if p.get('primitiveId') and c.get('primitiveId') == p['primitiveId']]
        c = None
        if len(found) == 1:
            page, c = found[0]
            name = c.get('Designator') or name
            messages.append('原理图「%s」页 %s，%s / %s。' %
                            (page, name, c.get('ManufacturerId') or '待核', c.get('SupplierId') or '待核'))
        if name:
            names.append(str(name))
        pcb = d['layout'].get(name)
        if pcb:
            messages.append('同位号 PCB 侧 %s / %s。' %
                            (pcb.get('ManufacturerId') or '待核', pcb.get('SupplierId') or '待核'))
            keys = ('ManufacturerId', 'SupplierId')
            if c and all(c.get(k) and pcb.get(k) for k in keys):
                messages.append('两侧型号与编号一致，仍需复核规则。' if all(c[k] == pcb[k] for k in keys)
                                else '两侧显示值不同，请先核实替代料和同步状态。')
    return names, ''.join(messages) or '请在副本中定位原始提示。'


def build_review(d, erc, grid=False):
    review = mounting(d)
    review['native'] = {'erc': erc, 'drc': d['issues'], 'ratlines': d['ratlines']}
    for issue in erc:
        names, evidence = erc_evidence(d, issue)
        review['cards'].append(dict(level='原生 ERC',
            title=' '.join([str(issue.get('rule', '未分类')), *names]),
            proof='原理图返回 %s。' % issue.get('type', '未知类型') + evidence,
            trap='把跨页重复提示算成多处故障，或者因为 PCB DRC 通过就忽略原理图。',
            action='在副本中定位该规则，核原理图器件属性、封装、采购编号与实装清单。仅凭规则代码不能断言选错料或接反。'))
    b = Board(d, grid=grid)
    review['grid_4mil'] = grid
    review['signals'] = signal_review(b)
    review['oscillator'] = oscillator_review.analyze(b)
    review['cards'].extend(oscillator_review.cards(review['oscillator']))
    review['cards'].extend(pin_cards(b))
    review['channels'], gates = floating_review(b)
    for item in gates:
        item['scope'] = 'floating'
    review['cards'].extend(gates)
    decision_notes.apply(review['cards'], decision_notes.active())
    return review


def publish_local(path, d, erc, summary, name, comparison=None, label="对照版", grid=False):
    review = build_review(d, erc, grid)
    if comparison:
        review['comparison'] = compare(d, read_json(comparison), review['cards'], label)
        print('已核对同一组位号、引脚与网络。对照两版的焊盘直距、铜线段合计和过孔数。')
    save(path / 'review.json', review)
    (path / 'review.html').write_text(render(d, review, summary, name), encoding='utf-8')
    for card in review['cards']:
        print('【%s】%s' % (card['level'], card['title']))
        print(card['proof'])
        print('AI 若只看单项　' + card['trap'])
        print('工程师下一步　' + card['action'])
    for row in review['signals']['extra_length_examples']:
        print('两端网络绕行抽查　' + describe(row))
    print('结果只用于复查。没有命中不代表无冲突，详见', path / 'review.html')
