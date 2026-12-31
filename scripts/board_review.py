"""Offline review of an isolated inspect_board snapshot."""
from mount_review import mounting
from run import save
from review_html import render
from validation import read_json
from placement_delta import compare
from floating_review import floating_review
from pin_review import Board, pin_cards, signal_review, describe


def build_review(d, erc):
    review = mounting(d)
    review['native'] = {'erc': erc, 'drc': d['issues'], 'ratlines': d['ratlines']}
    for issue in erc:
        names = [p.get('name', '').split('(')[0] for p in issue.get('primitives', [])]
        matched = [(n, d['layout'][n]) for n in names if n in d['layout']]
        parts = '，'.join('%s %s %s' % (n, c.get('ManufacturerId', ''), c.get('SupplierId', ''))
                          for n, c in matched)
        review['cards'].append(dict(level='原生 ERC',
            title=' '.join([str(issue.get('rule', '未分类')), *names]),
            proof='原理图返回 %s。' % issue.get('type', '未知类型') +
                  ('按位号查到 PCB 侧 ' + parts + '。' if parts else '器件需在原理图中定位。'),
            trap='把跨页重复提示算成多处故障，或者因为 PCB DRC 通过就忽略原理图。',
            action='在副本中定位该规则，核原理图器件属性、封装、采购编号与实装清单。仅凭规则代码不能断言选错料或接反。'))
    b = Board(d)
    review['signals'] = signal_review(b)
    review['cards'].extend(pin_cards(b))
    review['channels'], gates = floating_review(b)
    review['cards'].extend(gates)
    return review


def publish_local(path, d, erc, summary, name, comparison=None, label="对照版"):
    review = build_review(d, erc)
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
