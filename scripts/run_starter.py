#!/usr/bin/env python3
"""Strict, local, read-only calculation preparation for three operator tasks.

This adapter runs owned calculators, never approves business decisions. Source
files are immutable; each run creates a new output directory outside the repo.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime
from decimal import Decimal, InvalidOperation
import io

ROOT = Path(__file__).resolve().parents[1]
TASKS = {
    'ad-profit': ('advertising-analysis-measurement-optimization/scripts/mature_profit.py', ['AAMO', 'PPFC']),
    'product-test': ('category-investment-decision/scripts/reverse_funnel.py', ['CIDM', 'PPFC']),
    'replenishment': ('logistics-inventory-fulfillment-decision/scripts/replenishment.py', ['LIFD', 'PPFC']),
}
AMOUNTS = ['gross_revenue','discount','refund','chargeback','tax','cogs','fulfillment','platform_fee','service_cost','ad_spend']
STAGES = ['supplier_confirmation_days','production_days','quality_release_days','origin_handling_days','main_haul_days','customs_days','inbound_days','receiving_putaway_days']
INVENTORY = ['expected_protection_demand','target_demand_quantile','target_inventory_position','current_inventory_position','opening_available','case_pack','moq','supplier_capacity','cash_capacity_units','warehouse_capacity_units','lifecycle_cap','shelf_life_cap']


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def required(obj, fields, prefix=''):
    if not isinstance(obj, dict): raise ValueError('字段组必须是对象：' + ', '.join(fields))
    missing = [prefix + k for k in fields if k not in obj or obj[k] is None or obj[k] == '']
    if missing:
        raise ValueError('必须补充字段：' + ', '.join(missing))


def numbers(obj, fields):
    required(obj, fields)
    for field in fields:
        value = obj[field]
        if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value) or value < 0:
            raise ValueError(f'{field} 必须是有限非负数字；未知不可填 0')


SCOPE_KEYS = ('account', 'marketplace', 'profile', 'tenant_id')


def validate_scope(payload):
    if not isinstance(payload, dict): raise ValueError('输入必须是对象')
    required(payload, ['case_id','object_id','country','platform','currency','as_of_time','source_class','source_ref'])
    for field in ['case_id','object_id','country','platform','currency','source_ref',*(key for key in SCOPE_KEYS if key in payload)]:
        if not isinstance(payload[field], str) or not payload[field].strip(): raise ValueError(f'{field} 必须是非空文本')
    if payload['source_class'] not in {'synthetic_fixture','authorized_first_party','user_assertion'}:
        raise ValueError('source_class 未支持；先核实输入使用范围')
    if payload.get('external_write', False) is not False or payload.get('production_ready', False) is not False:
        raise ValueError('此入口只作受控测算，不执行外部动作或批准生产使用')
    if not isinstance(payload['as_of_time'], str):
        raise ValueError('as_of_time 必须是带时区的时间文本')
    try:
        cutoff = datetime.fromisoformat(payload['as_of_time'].replace('Z','+00:00'))
    except ValueError as exc:
        raise ValueError('as_of_time 格式错误，例如 2026-09-07T00:00:00+08:00') from exc
    if cutoff.tzinfo is None:
        raise ValueError('as_of_time 必须包含时区')

def prepare(task, payload):
    validate_scope(payload)
    required(payload, ['data'])
    data = payload['data']
    if task == 'ad-profit':
        if not isinstance(data, list) or not data: raise ValueError('data 必须有至少一行订单或不重叠核算记录')
        for row in data:
            required(row, ['order_id','currency','maturity',*AMOUNTS]); numbers(row, AMOUNTS)
            if not isinstance(row['order_id'], str) or not row['order_id'].strip():
                raise ValueError('order_id 必须是非空文本')
            if row['order_id'] != row['order_id'].strip():
                raise ValueError('order_id 首尾含空白，请核实重复记录')
            if any(Decimal(str(row[k])).as_tuple().exponent < -6 for k in AMOUNTS):
                raise ValueError('金额超过计算器六位小数精度')
            if row['currency'] != payload['currency']: raise ValueError('币种不一致，先完成授权汇率转换')
            if row['maturity'] not in {'mature','immature','excluded'}: raise ValueError('订单成熟状态未识别')
        if all(row['maturity']=='excluded' for row in data): raise ValueError('没有可核算记录')
    elif task == 'product-test':
        required(data,['price','fixed_costs','variable_costs','rates','funnel'])
        numbers(data,['price'])
        if data['price'] <= 0: raise ValueError('price 必须大于 0')
        numbers(data['fixed_costs'],['samples','creative','test_ads'])
        numbers(data['variable_costs'],['product','logistics','packaging','other'])
        numbers(data['rates'],['platform_commission','creator_commission','payment','return_loss'])
        numbers(data['funnel'],['ctr','cvr'])
        for values in (data['fixed_costs'], data['variable_costs']): numbers(values, list(values))
    else:
        numbers(data,INVENTORY + STAGES)
        if data['case_pack'] <= 0: raise ValueError('case_pack 必须大于 0')
        for field in STAGES:
            if data[field] != int(data[field]): raise ValueError(f'{field} 必须是整数天')
        required(data,['order_date','timeline'])
        if not isinstance(data['order_date'], str): raise ValueError('order_date 必须是日期文本')
        if not isinstance(data['timeline'],list) or not data['timeline']: raise ValueError('补货必须提供连续库存时间线')
        periods = set()
        for row in data['timeline']:
            required(row,['period']); numbers(row,['eligible_arrival','demand','reservation','expected_loss','protection_floor'])
            if type(row['period']) not in (str,int):
                raise ValueError('period 必须是字符串或整数')
            period = str(row['period']).strip()
            if not period or period in periods:
                raise ValueError('period 不能为空或重复')
            periods.add(period)
        data=dict(data, validate_calendar=True, unit_mode='pieces')
    return data


def calculate(task, data):
    script=ROOT/TASKS[task][0]
    with tempfile.TemporaryDirectory(prefix='cbdl-starter-') as td:
        inp, out = Path(td)/'input.json', Path(td)/'output.json'
        inp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False))
        if task=='ad-profit':
            inp=Path(td)/'orders.csv'
            with inp.open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['order_id','currency','maturity',*AMOUNTS],extrasaction='ignore');writer.writeheader();writer.writerows(data)
            args=['--input',str(inp),'--output',str(out)]
        elif task=='product-test': args=['standard',str(inp)]
        else: args=['--input',str(inp),'--output',str(out)]
        env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
        result=subprocess.run([sys.executable,str(script),*args],capture_output=True,text=True,env=env,timeout=60)
        if result.returncode: raise ValueError('计算器拒绝输入：'+(result.stderr or (out.read_text() if out.exists() else result.stdout)).strip())
        value=json.loads(out.read_text() if out.exists() else result.stdout)
    return value, hashlib.sha256(script.read_bytes()).hexdigest()


def describe(result, data):
    """Interpret owned outputs without granting approval or inferring causality."""
    m = result['metrics']
    currency = result['context']['currency']
    if result['task'] == 'ad-profit':
        pre, post = m['pre_ad_contribution_profit'], m['ad_contribution_profit']
        provisional = m['status'] == 'provisional'
        state = 'loss' if post < 0 else 'profit' if post > 0 else 'break_even'
        result['signal'] = 'provisional' if provisional else state
        label = {'loss':'亏损', 'profit':'盈利', 'break_even':'保本'}[state]
        amount = f'{abs(post):,.6f}'.rstrip('0').rstrip('.')
        result['conclusion'] = ('未成熟订单暂估 · ' if provisional else '') + f'广告后贡献{label} {amount} {currency}'
        details = [
            f"净收入 {m['mature_net_revenue']:,}，广告前贡献 {pre:,}，广告支出 {m['ad_spend']:,}（{currency}）",
            f"未成熟记录 {m['maturity_counts'].get('immature', 0)} 条，排除 {m['maturity_counts'].get('excluded', 0)} 条",
        ]
        if m['mature_net_revenue'] > 0:
            details.append(f"广告后贡献率 {m['ad_contribution_margin_rate']:.2%}")
        if pre < 0:
            details.append(f'即使广告支出归零，仍有 {abs(pre):,} {currency} 的贡献缺口。')
            action = '先核对净收入、退款、采购及履约成本，单靠削减广告无法保本'
        else:
            details.append(f'收入与其他成本固定时，静态保本广告费为 {pre:,} {currency}。实际调费会改变销量，不能据此推断增量收益。')
            action = {
                'loss':'先复核广告分摊与退款，再定位亏损商品和活动，核实前暂缓扩量',
                'profit':'核对重复归因、库存和现金约束，再用增量实验判断扩量空间',
                'break_even':'当前没有贡献安全余量，先对退款和点击成本做压力测试',
            }[state]
        if provisional:
            action = '等待归因和退款窗口成熟，复核分摊后重算，暂不判断放量或停投'
            result['withheld'].append('未成熟订单下的确定性放量或停投结论')
    elif result['task'] == 'product-test':
        unit = m['contribution_margin_per_unit']
        details = [f"单位贡献 {unit:,} {currency}，固定成本 {m['fixed_costs']:,} {currency}（含测试广告）"]
        if unit <= 0:
            result['signal'] = 'nonpositive_unit'
            result['conclusion'] = '单位贡献不为正，增加销量不能改善贡献'
            action = '先调整售价或变动成本，重算单位贡献后再审议测试'
        else:
            result['signal'] = 'scenario_only'
            result['conclusion'] = f"按当前假设需售出 {m['break_even_units']:,} 件保本"
            details.append(f"按 CTR {m['ctr']:.2%}、CVR {m['cvr']:.2%} 和每单一件测算，至少需要 {m['minimum_clicks']:,} 次点击、{m['minimum_impressions']:,} 次曝光。")
            action = '核验流量能否在测试预算内获得，再由品类和财务负责人确认损失上限'
        result['withheld'].append('竞争、准入、供应或资本门未完成前的 Go/No-Go')
    else:
        qty, raw, gap = m['final_order_qty'], m['raw_order_qty'], m['first_break']
        details = [f"目标缺口 {raw:,} 件，约束后 {qty:,} 件，安全库存 {m['safety_stock']:,} 件",
                   f"按输入排期预计 {m['schedule']['available_to_sell_date']} 可售，须另核实各期可信到货。"]
        caps = dict(zip(INVENTORY[-5:], ('供应','现金','仓容','生命周期','保质期')))
        limit = min(data[k] for k in caps)
        details.append(f"最低数量上限 {limit:,} 件（{'、'.join(v for k,v in caps.items() if data[k] == limit)}），箱规 {data['case_pack']} 件，起订量 {data['moq']} 件。")
        schedule = m['schedule']
        if schedule.get('unconfirmed_periods'):
            details.append('未核实的到货期：' + '、'.join(schedule['unconfirmed_periods']))
        if schedule.get('conservative_break'):
            details.append('排除未核实到货后，首次低于保护线：' + schedule['conservative_break'])
        if gap:
            result['signal'] = 'coverage_gap'
            result['conclusion'] = f"{gap['period']} 首次低于保护线 {abs(gap['gap']):,} 件，暂缓确认方案"
            action = '核实到货资格与提前调拨方案，消除保护线缺口后重算'
        elif qty >= raw and schedule.get('conservative_break'):
            result['signal'] = 'arrival_unverified'
            result['conclusion'] = '到货尚未核实，保守情景在 '+schedule['conservative_break']+' 跌破保护线'
            action = '逐批核实可售日、数量和单据，暂缓扩量评估'
        elif qty < raw:
            result['signal'] = 'constrained'
            result['conclusion'] = f'约束后仍差 {round(raw-qty,6):,} 件才达到库存目标'
            action = '核对箱规、现金、仓容及供应上限，评估分批到货'
        else:
            result['signal'] = 'scenario_only'
            result['conclusion'] = f'情景补货量 {qty:,} 件，输入时间线内未跌破保护线'
            action = '计划负责人核实需求分位和到货资格，财务确认现金上限，采购确认排期'
        result['withheld'].append('未经分布验证的缺货概率、未经批准的采购承诺')
    result.update(highlights=details, next_action=action)


def run(task, payload, previous=None):
    result={'task':task,'status':'inconclusive','external_write':False,'production_ready':False,'owner_review_required':TASKS[task][1],
            'case_id':payload.get('case_id') if isinstance(payload,dict) else None,'version':1,
            'source_class':payload.get('source_class') if isinstance(payload,dict) else None,
            'allowed_use':'calculation_and_review_only','withheld':['业务审批','真实收益或因果结论'],
            'metrics':None,'next_action':'补齐缺失资料后重新测算','stop':'关键口径、币种或对象无法对齐时停止相关计算'}
    try:
        data=prepare(task,payload)
        if previous is not None:
            required(previous, ['case_id','task','context','version','source_class'])
            if type(previous['version']) is not int or previous['version'] < 1:
                raise ValueError('上一版本号必须是正整数')
            fields = ('object_id','country','platform','currency')
            required(previous['context'], fields)
            changed = [k for k in fields if previous['context'][k] != payload[k]]
            changed.extend(k for k in SCOPE_KEYS if previous['context'].get(k) != payload.get(k))
            if previous['source_class'] != payload['source_class']:
                changed.append('source_class')
            if changed:
                raise ValueError('版本范围变化，请另建案例：' + ', '.join(changed))
            if previous.get('case_id') != payload['case_id'] or previous.get('task') != task: raise ValueError('上一版本必须属于同一案例与任务')
            required(previous,['metrics','calculation_hash','input_hash','model_hash'])
            if (previous.get('status') != 'proposed' or previous.get('external_write') is not False
                    or previous.get('production_ready') is not False
                    or digest(previous['metrics']) != previous['calculation_hash']):
                raise ValueError('上一版本状态或计算指纹不一致')
            result.update(version=previous['version']+1,parent_hash=digest(previous))
        metrics,code_hash=calculate(task,data)
        result.update(status='proposed',metrics=metrics,input_hash=digest(payload),model=TASKS[task][0],model_hash=code_hash,
                      calculation_hash=digest(metrics),context={k:payload[k] for k in ('object_id','country','platform','currency','as_of_time','source_ref',*SCOPE_KEYS) if k in payload})
        describe(result, data)
        result['success']='输入可对账，相关负责人确认，并在成熟观察窗回填实际执行与结果'
    except (ValueError,TypeError,KeyError,OverflowError,subprocess.TimeoutExpired) as exc:
        result.update(status='inconclusive',metrics=None)
        result['conclusion']='资料不足或口径冲突，暂不下经营结论';result['error']=str(exc)
    return result


def render(result):
    lines=['# 经营测算卡','',f"案例：{result['case_id']} · 版本：{result['version']}", '',
           f"**{result['conclusion']}**",'',f"状态：{'待确认建议' if result['status']=='proposed' else '资料不足，暂不下结论'}",'',
           f"下一步：{result['next_action']}",'',f"停止条件：{result['stop']}",'',
           f"复核责任：{'、'.join(result['owner_review_required'])}",'',
           '用途：受控测算与人工复核；不是已批准行动。合成样例不代表真实经营证据。','',
           '暂不支持的结论：'+'；'.join(result['withheld'])]
    if result.get('highlights'):
        ctx = result['context']
        lines[6:6] = [f"{ctx['object_id']} · {ctx['country']} · {ctx['platform']} · 截至 {ctx['as_of_time']} · {result['source_class']}", '',
                      *['- ' + item for item in result['highlights']], '', '复核通过条件：' + result['success'], '']
    if result.get('error'): lines += ['', '补数或修正：'+result['error']]
    if result.get('metrics') is not None: lines += ['','<details><summary>展开计算与证据</summary>','','```json',json.dumps(result,ensure_ascii=False,indent=2),'```','','</details>']
    return '\n'.join(lines)+'\n'


def import_ledger(payload, path):
    """Load one reconciled object/window. Never infer spend allocation."""
    if not isinstance(payload,dict): raise ValueError('需要 JSON 对象')
    required(payload, ['ledger_control'])
    if 'data' in payload:
        raise ValueError('CSV 与内嵌 data 不可同时使用')
    control = payload['ledger_control']
    required(control, ['rows', 'gross_revenue', 'ad_spend'])
    if type(control['rows']) is not int or control['rows'] <= 0:
        raise ValueError('rows 必须为正整数')
    numbers(control, ['gross_revenue','ad_spend'])
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')), strict=True)
    fields = ['order_id','currency','maturity',*AMOUNTS]
    mapping = payload.get('column_map', {})
    if not isinstance(mapping, dict) or set(mapping) - set(fields):
        raise ValueError('column_map 只能映射标准字段')
    names = [mapping.get(k,k) for k in fields]
    if not all(isinstance(n,str) and n.strip() for n in names) or len(set(names)) != len(fields):
        raise ValueError('表头映射必须一一对应')
    if sorted(reader.fieldnames or []) != sorted(names):
        raise ValueError('表头不匹配，需且仅需：' + ', '.join(names))
    rows = []
    totals = dict.fromkeys(('gross_revenue','ad_spend'), Decimal(0))
    for record in reader:
        if None in record or None in record.values():
            raise ValueError(f'第 {reader.line_num} 行列数不符')
        row = {k:record[n].strip() for k,n in zip(fields,names)}
        for key in AMOUNTS:
            try:
                value = Decimal(row[key])
            except InvalidOperation as exc:
                raise ValueError(f'第 {reader.line_num} 行 {key} 金额缺失或非法') from exc
            if not value.is_finite() or value < 0 or not math.isfinite(float(value)) or Decimal(str(float(value))) != value:
                raise ValueError(f'第 {reader.line_num} 行 {key} 不是可精确转换的非负金额')
            if key in totals:
                totals[key] += value
            row[key] = float(value)
        rows.append(row)
    if len(rows) != control['rows']:
        raise ValueError('CSV 行数与控制数不符')
    for k,v in totals.items():
        if Decimal(str(control[k])) != v:
            raise ValueError(f'{k} 与控制总额不符')
    return dict(payload, data=rows, ledger_sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task',choices=TASKS);parser.add_argument('input',type=Path);parser.add_argument('--output-dir',required=True,type=Path);parser.add_argument('--previous',type=Path)
    parser.add_argument('--ledger-csv',type=Path,help='已对账的广告明细，仅限 ad-profit')
    args=parser.parse_args();target=args.output_dir.resolve()
    if target==ROOT or ROOT in target.parents: parser.error('输出目录必须在项目仓库外')
    if target.exists(): parser.error('输出目录已存在；请指定新版本目录，源文件不会覆盖')
    try:
        payload=json.loads(args.input.read_text());previous=json.loads(args.previous.read_text()) if args.previous else None
        if args.previous and not isinstance(previous,dict):
            raise ValueError('上一版本必须是结果对象')
        if args.ledger_csv:
            if args.task != 'ad-profit':
                parser.error('--ledger-csv 仅限 ad-profit')
            payload = import_ledger(payload, args.ledger_csv)
        result=run(args.task,payload,previous)
        if args.ledger_csv:
            result['ledger_sha256'] = payload['ledger_sha256']
            result['ledger_control'] = payload['ledger_control']
    except (OSError,ValueError,csv.Error) as exc: parser.error(str(exc))
    target.mkdir(parents=True,exist_ok=False)
    (target/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    (target/'decision-card.md').write_text(render(result))
    feedback={'case_id':result['case_id'],'decision_version':result['version'],'decision_hash':digest(result),'executed':None,'actual_action':None,'observation_window':None,'observed_results':None,'concurrent_changes':[],'reviewer':None,'reviewed_at':None,'result_class':'not_observed','production_ready':False}
    (target/'outcome.json').write_text(json.dumps(feedback,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'output_dir':str(target)},ensure_ascii=False))
    return 0 if result['status']=='proposed' else 2

if __name__=='__main__': raise SystemExit(main())
