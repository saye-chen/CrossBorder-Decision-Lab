"""Freeze three routing arms, then score observed traces only."""
import argparse
import json
import subprocess
from pathlib import Path
from run_starter import ROOT, digest

CASES = [
    ('CIDM', '候选品类只能投一个，比较资本回收和退出门槛。'),
    ('CIM', '核对竞品是否真的持续降价，区分临时券和价格调整。'),
    ('PIPM', '把已验证的漏水痛点转成下一版产品规格与验收条件。'),
    ('SPPQ', '两家工厂打样通过，怎样比较量产良率与交付风险？'),
    ('LTMA', '上架前还缺哪些目标市场准入证据？'),
    ('PPFC', '给定采购、物流、退款及佣金，计算单件贡献和保本价。'),
    ('LIFD', '在途延迟两周，什么时候会跌破安全库存？'),
    ('PLCO', '流量结构稳定，如何检查详情页尺码信息导致的转化阻力？'),
    ('AAMO', '分析搜索词花费异常，列出否词复核条件。'),
    ('CAPM', '这个达人报价是否值得接受，授权条款有什么缺口？'),
    ('VLB', '按镜头拆解这条短视频的开场与产品演示。'),
    ('MBCM', '规划品牌季度活动节奏和跨渠道信息一致性。'),
    ('CIG', '从退货留言中归纳用户分群和复购阻力。'),
    ('COPO', '各专业负责人已签署结论，只按依赖排序并标明冲突。'),
    ('ECAE', '审查随机实验是否因样本流失而无法作因果推断。'),
    ('LCCA', '评估美国站参数迁移到日本站需要哪些本地校准。'),
    ('AAMO PPFC COPO', '联合复算广告后的利润并协调财务与广告预算约束。'),
    ('AAMO LIFD COPO', '库存只够七天，综合补货排期判断广告是否可以扩量。'),
    ('AAMO ECAE', '广告上线后订单上涨，评估能否归因于广告增量。'),
    ('', '只把广告利润报告翻译成英文，不分析。'),
    ('', '把采购复盘会议记录改为分点格式，保留所有结论。'),
    ('', '只检查补货邮件的错别字。'),
]


def freeze(ref):
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT)
    base = git('rev-parse','--verify',ref+'^{commit}').decode().strip()
    domains = json.loads((ROOT/'governance/domain-architecture-registry.json').read_text())['domains']
    shared = json.loads((ROOT/'governance/foundation-capability-registry.json').read_text())['foundations']
    profiles = {'none':{}, 'base':{}, 'candidate':{}}
    for item in domains + shared:
        name = item['runtime_prefix']
        folder = item.get('skill') or item['name']
        for arm in ('base','candidate'):
            files = {}
            for file in ('SKILL.md','agents/openai.yaml'):
                path = f'{folder}/{file}'
                files[file] = (git('show',base+':'+path) if arm == 'base' else (ROOT/path).read_bytes()).decode()
            profiles[arm][name] = dict(skill=folder, fingerprint=digest(files),
                                       entry_bytes=len(files['SKILL.md'].encode()))
    cases = {f'R{i:02}':dict(prompt=q, owners=owners.split()) for i,(owners,q) in enumerate(CASES,1)}
    body = dict(base=base, profiles=profiles, cases=cases)
    return dict(**body, benchmark_hash=digest(body))


def score(plan, rows):
    scope = None
    seen = set()
    traces = set()
    results = {}
    for row in rows:
        arm, cid = row['arm'], row['case']
        if row['benchmark_hash'] != plan['benchmark_hash'] or (arm,cid) in seen:
            raise ValueError('duplicate or stale observation')
        seen.add((arm,cid))
        env = tuple(row[k] for k in ('model','client','permissions','settings'))
        if not all(isinstance(v,str) and v.strip() for v in (*env,row['trace_ref'])):
            raise ValueError('missing execution metadata')
        if row['trace_ref'] != row['trace_ref'].strip():
            raise ValueError('noncanonical trace identifier')
        if (scope is not None and env != scope) or row['trace_ref'] in traces:
            raise ValueError('incomparable runs or reused trace')
        scope = env
        traces.add(row['trace_ref'])
        if not isinstance(row['activated'], list) or set(row['activated']) - plan['profiles'][arm].keys():
            raise ValueError('unknown skill or contaminated baseline')
        for k in ('tokens','elapsed_ms','critical_errors'):
            v = row[k]
            if type(v) is not int or v < (0 if k == 'critical_errors' else 1):
                raise ValueError(k)
        if type(row['task_pass']) is not bool:
            raise ValueError('task_pass')
        want, got = set(plan['cases'][cid]['owners']), set(row['activated'])
        r = results.setdefault(arm,dict(tokens=0,elapsed_ms=0,critical_errors=0,passed=0,
                                       missed=[],extra=[],negative_false_activations=0))
        for k in ('tokens','elapsed_ms','critical_errors'):
            r[k] += row[k]
        r['passed'] += row['task_pass'] and not row['critical_errors']
        if arm != 'none':
            if want-got:
                r['missed'].append([cid,sorted(want-got)])
            if got-want:
                r['extra'].append([cid,sorted(got-want)])
            r['negative_false_activations'] += int(not want and bool(got))
    if seen != {(a,c) for a in plan['profiles'] for c in plan['cases']}:
        raise ValueError('incomplete three-arm panel')
    for arm,r in results.items():
        if arm == 'none':
            for key in ('missed','extra','negative_false_activations'):
                r[key] = None
    return dict(benchmark_hash=plan['benchmark_hash'],scope=scope, results=results, runs=len(seen), independently_verified=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='origin/main')
    parser.add_argument('--observations',type=Path)
    args = parser.parse_args()
    plan = freeze(args.base)
    print(json.dumps(score(plan,json.loads(args.observations.read_text())) if args.observations else plan,
                     ensure_ascii=False,indent=2))
