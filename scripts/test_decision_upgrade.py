import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import reconcile_reports as reports
import replay_audit as replay
import route_benchmark as routes
from run_starter import ROOT, run
import evaluate_operator_pilot as pilot

EXAMPLE = ROOT/'examples/reconciliation'


class Reports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name)/'src'
        self.dest = Path(tmp.name)/'dest'
        shutil.copytree(EXAMPLE,self.src)
        self.meta = json.loads((self.src/'meta.json').read_text())
        self.raw = {k:(self.src/(k+'.csv')).read_bytes() for k in reports.FIELDS}

    def test_duplicate_order_and_period(self):
        ad = json.loads((ROOT/'examples/starter/ad-profit.json').read_text())
        row = ad['data'][0]
        ad['data'].append(dict(row,order_id=' '+row['order_id']))
        self.assertEqual(run('ad-profit',ad)['status'],'inconclusive')
        stock = json.loads((ROOT/'examples/starter/replenishment.json').read_text())
        timeline = stock['data']['timeline']
        timeline[1]['period'] = timeline[0]['period']
        self.assertEqual(run('replenishment',stock)['status'],'inconclusive')

    def test_version_scope_and_mutation(self):
        ad = json.loads((ROOT/'examples/starter/ad-profit.json').read_text())
        ad.update(account='shop-one')
        previous = run('ad-profit',ad)
        self.assertIn('account',run('ad-profit',dict(ad,account='shop-two'),previous)['error'])
        previous['metrics']['ad_spend'] = 1
        self.assertEqual(run('ad-profit',ad,previous)['status'],'inconclusive')

    def test_equivalent_campaign_date_is_duplicate(self):
        self.raw['ads'] = self.raw['ads'].replace(b'2026-09-02',b'20260901')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            reports.reconcile(self.meta,self.raw)

    def test_no_partial_restore_on_changed_report(self):
        reports.pipeline(self.src,self.dest,check_only=True)
        (self.dest/'decision-card.md').write_text('changed')
        with self.assertRaises(ValueError):
            reports.pipeline(self.src,self.dest,resume=True)
        self.assertFalse((self.dest/'result.json').exists())

    def test_invalid_metadata_before_checkpoint(self):
        for change in (dict(external_write=True),dict(source_class='unknown'),dict(data=[])):
            with self.assertRaises(ValueError):
                reports.reconcile(dict(self.meta,**change),self.raw)

    def test_resume(self):
        checkpoint = reports.pipeline(self.src,self.dest,check_only=True)
        self.assertFalse((self.dest/'result.json').exists())
        r = reports.pipeline(self.src,self.dest,resume=True)
        self.assertEqual(r['metrics']['ad_contribution_profit'],170)
        self.assertEqual(r['metrics']['mature_net_revenue'],870)
        self.assertEqual(r['unresolved'],checkpoint['unresolved'])
        self.assertEqual(r,reports.pipeline(self.src,self.dest,resume=True))
        self.assertEqual(r['review'],'pending')
        with (self.src/'ads.csv').open('a') as f:
            f.write('\n')
        with self.assertRaisesRegex(ValueError,'changed inputs'):
            reports.pipeline(self.src,self.dest,resume=True)

    def test_inventory_blocks_profitable_expansion(self):
        payload = json.loads((ROOT/'examples/starter/replenishment.json').read_text())
        for key in ('account','marketplace','as_of_time'):
            payload[key] = self.meta[key]
        payload['data'].update(order_date='2026-10-21')
        payload['data']['timeline'][0]['demand'] = 55
        path = self.src/'replenishment.json'
        path.write_text(json.dumps(payload))
        result = reports.pipeline(self.src,self.dest)
        self.assertEqual(result['signal'],'profit')
        self.assertIn('scale_review_blocked',result['trace'])
        self.assertIn('暂缓扩量',result['next_action'])
        path.write_text(json.dumps(dict(payload,account='other')))
        with self.assertRaisesRegex(ValueError,'inventory scope'):
            reports.pipeline(self.src,self.dest,resume=True)

    def test_changed_review(self):
        c = reports.pipeline(self.src,self.dest,check_only=True)
        (self.dest/'checkpoint.json').write_text(json.dumps(dict(c,review='approved')))
        with self.assertRaises(ValueError):
            reports.pipeline(self.src,self.dest,resume=True)

    def test_bad_tables(self):
        for key,old,new in [('orders',b',B,',b',A,'),('settlement',b',100,',b',99,'),
                            ('ads',b'14d',b'7d'),('costs',b',B,',b',C,'),
                            ('ads',b'USD',b'EUR'),('costs',b'200,60',b'200,'),
                            ('orders',b'2026-09-01',b'2026-08-31'),('ads',b'P1',b'P2')]:
            with self.subTest(key=key,old=old),self.assertRaises(ValueError):
                reports.reconcile(self.meta,{**self.raw,key:self.raw[key].replace(old,new)})

    def test_window_and_controls(self):
        self.meta.update(as_of_time='2026-09-10T00:00:00Z')
        with self.assertRaises(ValueError):
            reports.reconcile(self.meta,self.raw)
        self.meta.update(ad_window_closed=False)
        checked = reports.reconcile(self.meta,self.raw)
        self.assertEqual(reports.calculate(self.meta,checked)['signal'],'provisional')
        self.meta['controls']['ad_spend'] = 201
        with self.assertRaises(ValueError):
            reports.reconcile(self.meta,self.raw)


class Routing(unittest.TestCase):
    def setUp(self):
        profiles = {'none':{},'base':{'PPFC':{}},'candidate':{'PPFC':{}}}
        self.plan = dict(benchmark_hash='fixture',profiles=profiles,cases={'q':{'owners':['PPFC']}})
        self.rows = [dict(benchmark_hash='fixture',arm=k,case='q',model='stub',client='test',
                      permissions='read',settings='fixed',trace_ref=k,tokens=10,elapsed_ms=100,
                      critical_errors=0,task_pass=True,activated=list(v)) for k,v in profiles.items()]

    def test_coverage(self):
        self.assertEqual(len(set(' '.join(k for k,_ in routes.CASES).split())),16)
        self.rows[2].update(activated=[],critical_errors=1)
        result = routes.score(self.plan,self.rows)['results']['candidate']
        self.assertEqual(result['passed'],0)
        self.assertEqual(result['missed'],[['q',['PPFC']]])

    def test_blind_review_evidence_and_counts(self):
        row = dict.fromkeys(pilot.FIELDS,0)
        row.update(case_id='t',candidate_id='A',reviewer_ref='r',evidence_ref='e',input_hash='h',
                   evidence_cutoff='d',source_class='synthetic_fixture',completed=True,understood_next_action=False)
        for change in (dict(evidence_ref=' '),dict(fact_errors=0.5),dict(candidate_id='A ')):
            with self.assertRaises(ValueError):
                pilot.evaluate(dict(production_ready=False,records=[dict(row,**change)]))

    def test_comparability(self):
        for change in (dict(model='other'),dict(trace_ref='base'),dict(trace_ref='base '),dict(benchmark_hash='old'),
                       dict(tokens=0),dict(activated=['PPFC'])):
            with self.assertRaises(ValueError):
                routes.score(self.plan,[dict(self.rows[0],**change),*self.rows[1:]])
        with self.assertRaises(ValueError):
            routes.score(self.plan,self.rows[:-1])


class Replay(unittest.TestCase):
    def setUp(self):
        self.p = dict(case_id='demo',object_id='SKU',source_class='synthetic_fixture',
                      authorization_ref='fixture',deidentification_ref='fixture',input_hash='a'*64,
                      evidence_cutoff='2024-01-01T00:00:00Z',metric='contribution',unit='USD',
                      horizon='2024-02-01T00:00:00Z',owner='author',model_version='v1',
                      parameter_version='p1',prediction=180,baseline=220)
        self.o = dict(case_id='demo',object_id='SKU',metric='contribution',unit='USD',
                      horizon=self.p['horizon'],actual=170,evidence_ref='fixture',concurrent_changes=[],
                      matured_at='2024-03-01T00:00:00Z',reviewed_at='2024-03-02T00:00:00Z',
                      reviewer='reviewer',review_status='passed',conflict_of_interest='none')
        self.f = replay.freeze(self.p)

    def test_error(self):
        r = replay.evaluate(self.f,self.o,self.f['freeze_hash'])
        self.assertEqual(r['prediction_error'],10)
        self.assertEqual(r['absolute_error_reduction'],40)
        self.assertFalse(r['independent_review_verified'])
        self.assertFalse(r['production_ready'])

    def test_historical_observation_binding(self):
        frozen = replay.freeze(dict(self.p,source_class='authorized_historical'))
        anchor = frozen['freeze_hash']
        for mismatch in ({},dict(source_class='synthetic_fixture',freeze_hash=anchor),
                         dict(source_class='authorized_historical',freeze_hash='other')):
            with self.assertRaises(ValueError):
                replay.evaluate(frozen,dict(self.o,**mismatch),anchor)

    def test_unblind_limits(self):
        with self.assertRaises(ValueError):
            replay.freeze(dict(self.p,actual=170))
        with self.assertRaises(ValueError):
            replay.evaluate(self.f,self.o,'changed')
        for change in (dict(unit='EUR'),dict(reviewer='Author'),dict(actual=True),
                       dict(matured_at=self.p['evidence_cutoff']),dict(review_status='pending')):
            with self.assertRaises(ValueError):
                replay.evaluate(self.f,dict(self.o,**change),self.f['freeze_hash'])


if __name__=='__main__':
    unittest.main()
