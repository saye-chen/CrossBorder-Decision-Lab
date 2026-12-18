"""Offline, single SKU/window reconciliation. Never allocate campaign spend to orders."""
import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
import ledger_evidence as ledger
from run_starter import ROOT, TASKS, digest, run, render, required, validate_scope

COMMON = 'account marketplace sku currency date'
FIELDS = {
    'orders': 'order_id quantity gross_revenue discount tax maturity',
    'settlement': 'order_id refund chargeback platform_fee service_cost payout',
    'costs': 'order_id cogs fulfillment',
    'ads': 'profile campaign attribution_window ad_spend attributed_sales',
}
MONEY = set('gross_revenue discount tax refund chargeback platform_fee service_cost payout cogs fulfillment ad_spend attributed_sales'.split())


def amount(value, signed=False):
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError('invalid amount') from exc
    if (not number.is_finite() or (not signed and number < 0)
            or abs(number) >= 10**9 or number.as_tuple().exponent < -6):
        raise ValueError('invalid sign, magnitude or precision')
    return number


def table(name, raw, meta):
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), strict=True)
    fields = (COMMON+' '+FIELDS[name]).split()
    mapping = meta.get('column_map',{}).get(name,{})
    names = [mapping.get(k,k) for k in fields]
    if set(mapping)-set(fields) or len(set(names)) != len(fields) or sorted(reader.fieldnames or []) != sorted(names):
        raise ValueError(name+' header mismatch')
    data = {}
    for index,row in enumerate(reader,2):
        if None in row or not all(v and v.strip() for v in row.values()):
            raise ValueError(f'{name}:{index} missing value')
        r = {k:row[n].strip() for k,n in zip(fields,names)}
        for k in ('account','marketplace','currency','sku'):
            if r[k] != meta[k]:
                raise ValueError(name+' mismatched '+k)
        r['date'] = date.fromisoformat(r['date']).isoformat()
        if not date.fromisoformat(meta['start']) <= date.fromisoformat(r['date']) <= date.fromisoformat(meta['end']):
            raise ValueError(name+' outside reporting window')
        for k in MONEY.intersection(r):
            r[k] = amount(r[k], k == 'payout')
        if name == 'ads':
            if any(r[k] != meta[k] for k in ('profile','attribution_window')):
                raise ValueError('profile or attribution window mismatch')
            key = r['campaign'],r['date']
        else:
            key = r['order_id']
        if key in data:
            raise ValueError(name+' duplicate key')
        if name == 'orders' and (not r['quantity'].isascii() or not r['quantity'].isdigit() or int(r['quantity']) < 1):
            raise ValueError('quantity must be a positive integer')
        data[key] = r
    if type(meta['rows'][name]) is not int or not data or len(data) != meta['rows'][name]:
        raise ValueError(name+' row count mismatch')
    return data


def reconcile(meta, raw, evidence=None):
    validate_scope(meta)
    if 'data' in meta:
        raise ValueError('unexpected embedded ledger')
    required(meta, 'account marketplace sku currency start end profile attribution_window rows controls as_of_time'.split())
    start, end = (date.fromisoformat(meta[k]) for k in ('start','end'))
    cutoff = datetime.fromisoformat(meta['as_of_time'])
    window = re.fullmatch(r'([1-9][0-9]{0,2})d',meta['attribution_window'])
    if not window or start > end or cutoff.tzinfo is None or end > cutoff.date():
        raise ValueError('invalid date range, timezone or window')
    if meta['ad_window_closed'] and cutoff.date() <= end + timedelta(days=int(window[1])):
        raise ValueError('attribution window has not closed')
    if meta['sku'] != meta['object_id']:
        raise ValueError('inconsistent scope or cutoff')
    if meta['ad_window_closed'] is not True and meta['ad_window_closed'] is not False:
        raise ValueError('unknown window maturity')
    tables = {k:table(k,v,meta) for k,v in raw.items()}
    orders, settlement, costs, ads = (tables[k] for k in FIELDS)
    if not orders.keys() == settlement.keys() == costs.keys():
        raise ValueError('unmatched order, settlement or cost')
    for key,o in orders.items():
        s = settlement[key]
        if any(t[key]['date'] != o['date'] for t in (settlement,costs)):
            raise ValueError('order cohort dates differ')
        if o['maturity'] not in ('mature','immature'):
            raise ValueError('unsupported maturity')
        net = o['gross_revenue'] - o['discount'] - o['tax']
        if net < 0:
            raise ValueError('discount and tax exceed gross')
        if net-sum(s[k] for k in ('refund','chargeback','platform_fee','service_cost')) != s['payout']:
            raise ValueError('payout does not reconcile')
    totals = {k:sum(r[k] for r in group.values()) for group in tables.values()
              for k in MONEY.intersection(next(iter(group.values())))}
    for k in ('gross_revenue','refund','payout','cogs','fulfillment','ad_spend'):
        if totals[k] != amount(meta['controls'][k], k=='payout'):
            raise ValueError('independent control mismatch: '+k)
    audit = ledger.audit(meta,tables,evidence) if evidence is not None else None
    if meta.get('require_evidence') and audit is None:
        raise ValueError('source evidence required')
    return dict(audit=audit,totals={k:str(v) for k,v in totals.items()},
                mature=(audit is None or audit['refund_mature']) and meta['ad_window_closed'] and all(r['maturity']=='mature' for r in orders.values()),
                units=sum(int(r['quantity']) for r in orders.values()))


def calculate(meta, checked):
    totals = checked['totals']
    data = {k:float(v) for k,v in totals.items() if k not in ('attributed_sales','payout')}
    data.update(order_id='SKU_WINDOW',currency=meta['currency'],
                maturity='mature' if checked['mature'] else 'immature')
    result = run('ad-profit',dict(meta,data=[data]))
    if result['status'] != 'proposed':
        raise ValueError(result['error'])
    exact = Decimal(totals['payout']) - sum(Decimal(totals[k]) for k in ('cogs','fulfillment','ad_spend'))
    if Decimal(str(result['metrics']['ad_contribution_profit'])) != exact:
        raise ValueError('independent decimal contribution mismatch')
    result['highlights'].insert(0, f"单 SKU 合计 {checked['units']} 件，广告归因销售额 {totals['attributed_sales']} 仅供核查，未叠加至订单收入。")
    result['highlights'].append('按同窗广告支出核算，未按订单分配。归因窗口与订单队列可能错位，不能据此判断广告增量。')
    result['audit'] = checked['audit']
    if not checked['audit']:
        result['evidence_level']='four_table_only'
        result['withheld'].append('未核对原始成本与退款事件，不能确认最终经营利润')
        result['highlights'].append('仅核对四表，原始退款、批次、促销及广告分配依据未验证。')
    else:
        result['evidence_level']='ledger_reconciled'
        a = checked['audit']
        result['highlights'].append(f"成本口径 {a['method']}，跨期退款 {a['late_refund_minor']/100:,.2f}，重叠认领 {a['overlapping_minor']/100:,.2f}，超原窗口触点 {a['beyond_original_window']}。")
        if not a['refund_mature']:
            result['next_action'] = '退款观察期未满，等待覆盖完整窗口后重算'
    return result


def save(path, value):
    text = value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as stream:
        temp = Path(stream.name)
        stream.write(text+'\n')
    try:
        os.link(temp,path)
    finally:
        temp.unlink()


def pipeline(folder, target, resume=False, check_only=False, evidence=None):
    if ROOT in target.resolve().parents or target.resolve()==ROOT or target.resolve()==folder.resolve() or folder.resolve() in target.resolve().parents:
        raise ValueError('use a new workspace outside the repository and input directory')
    raw = {k:(folder/(k+'.csv')).read_bytes() for k in FIELDS}
    meta = json.loads((folder/'meta.json').read_text())
    hashes = {k:hashlib.sha256(v).hexdigest() for k,v in raw.items()}
    code = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__), ROOT/'scripts/run_starter.py', ROOT/TASKS['ad-profit'][0])}
    if evidence is None and (folder/'evidence.json').exists():
        evidence = json.loads((folder/'evidence.json').read_text())
    if evidence is not None:
        hashes['evidence'] = digest(evidence)
    code['ledger_evidence.py'] = hashlib.sha256(Path(ledger.__file__).read_bytes()).hexdigest()
    checked = reconcile(meta,raw,evidence)
    stock_path = folder/'replenishment.json'
    stock = None
    if stock_path.exists():
        payload = json.loads(stock_path.read_text())
        for k in ('object_id','country','platform','currency','account','marketplace','as_of_time','source_class'):
            if payload[k] != meta[k]:
                raise ValueError('inventory scope mismatch: '+k)
        if payload.get('tenant_id') != meta.get('tenant_id'):
            raise ValueError('inventory tenant mismatch')
        if date.fromisoformat(payload['data']['order_date']) < datetime.fromisoformat(meta['as_of_time']).date():
            raise ValueError('inventory scenario predates cutoff')
        hashes['replenishment'] = digest(payload)
        calc = ROOT/TASKS['replenishment'][0]
        code[calc.name] = hashlib.sha256(calc.read_bytes()).hexdigest()
        stock = run('replenishment',payload)
        if stock['status'] != 'proposed':
            raise ValueError('inventory: '+stock['error'])
    identity = dict(meta=digest(meta),files=hashes,code=code)
    checkpoint = dict(identity=identity,checked=checked,review='pending',
                      unresolved=['allocation_basis','window_alignment','incrementality'],
                      trace=['orders_settlement_costs_checked','ads_window_checked'])
    if stock:
        checkpoint['trace'].append('LIFD_calculated')
        checkpoint['inventory'] = stock
        checkpoint['unresolved'].append('inventory_gap' if stock['signal'] in ('coverage_gap','constrained','arrival_unverified') else 'inventory_assumptions')
    state = target/'checkpoint.json'
    if resume:
        if digest(json.loads(state.read_text())) != digest(checkpoint):
            raise ValueError('changed inputs, code or review state; start a new run')
    else:
        target.mkdir(parents=True,exist_ok=False,mode=0o700)
        save(state,checkpoint)
    if check_only:
        return checkpoint
    result = calculate(meta,checked)
    result.update(checkpoint_hash=digest(checkpoint),review=checkpoint['review'],
                  unresolved=checkpoint['unresolved'],trace=checkpoint['trace']+['AAMO_calculated','PPFC_review_pending'])
    if stock:
        result['owner_review_required'] = [*result['owner_review_required'],'LIFD']
        result['highlights'].append('库存情景：'+stock['conclusion'])
        if stock['signal'] in ('coverage_gap','constrained','arrival_unverified'):
            result['next_action'] = '暂缓扩量评估。'+stock['next_action']+'。'+result['next_action']
            result['withheld'].append('库存冲突解除前的扩量建议')
            result['trace'].append('scale_review_blocked')
    pending = []
    for filename,value in [('result.json',result),('decision-card.md',render(result))]:
        path = target/filename
        if path.exists():
            old = json.loads(path.read_text()) if filename.endswith('.json') else path.read_text().rstrip()
            if digest(old) != digest(value.rstrip() if isinstance(value,str) else value):
                raise ValueError('output has changed, refusing overwrite')
        else:
            pending.append((path,value))
    for path,value in pending:
        save(path,value)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('target',type=Path)
    p.add_argument('--resume',action='store_true')
    p.add_argument('--check-only',action='store_true')
    a = p.parse_args()
    try:
        print(pipeline(a.folder,a.target,a.resume,a.check_only)['trace'])
    except (ValueError,KeyError,TypeError,OSError,csv.Error,AttributeError) as exc:
        p.error(str(exc))
