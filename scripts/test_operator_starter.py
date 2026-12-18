#!/usr/bin/env python3
import copy
import csv

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('starter',ROOT/'scripts/run_starter.py');starter=importlib.util.module_from_spec(spec);spec.loader.exec_module(starter)
spec=importlib.util.spec_from_file_location('installer',ROOT/'scripts/install_skills.py');installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)

spec=importlib.util.spec_from_file_location('pilot',ROOT/'scripts/evaluate_operator_pilot.py')
pilot=importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)

class OperatorStarter(unittest.TestCase):
    def payload(self,task,suffix=''):
        return json.loads((ROOT/f'examples/starter/{task}{suffix}.json').read_text())
    def test_three_owned_calculators_and_independent_expected_values(self):
        ad=starter.run('ad-profit',self.payload('ad-profit'))
        self.assertEqual(ad['metrics']['ad_contribution_profit'],200)
        trial=starter.run('product-test',self.payload('product-test'))
        self.assertEqual(trial['metrics']['contribution_margin_per_unit'],12.5)
        self.assertEqual(trial['metrics']['break_even_units'],24)
        inv=starter.run('replenishment',self.payload('replenishment'))
        self.assertEqual(inv['metrics']['final_order_qty'],100)
        self.assertEqual(inv['metrics']['schedule']['available_to_sell_date'],'2026-09-18')
        for r in (ad,trial,inv):
            self.assertFalse(r['external_write']);self.assertFalse(r['production_ready'])
            self.assertEqual(r['source_class'],'synthetic_fixture')
    def test_missing_invalid_and_no_fabricated_results(self):
        for task in starter.TASKS:
            for suffix in ('-missing','-invalid'):
                r=starter.run(task,self.payload(task,suffix))
                self.assertEqual(r['status'],'inconclusive',(task,r));self.assertIsNone(r['metrics'])
    def test_mixed_currency_duplicate_and_immature(self):
        p=self.payload('ad-profit');p['data'].append(copy.deepcopy(p['data'][0]))
        self.assertEqual(starter.run('ad-profit',p)['status'],'inconclusive')
        p=self.payload('ad-profit');p['data'][0]['currency']='EUR'
        self.assertEqual(starter.run('ad-profit',p)['status'],'inconclusive')
        p=self.payload('ad-profit');p['data'][0]['maturity']='immature'
        r=starter.run('ad-profit',p);self.assertEqual(r['metrics']['status'],'provisional')
    def test_continuity_and_cross_case_rejection(self):
        p=self.payload('product-test');r=starter.run('product-test',p)
        p['data']['price']=31;new=starter.run('product-test',p,r)
        self.assertEqual(new['version'],2);self.assertEqual(new['parent_hash'],starter.digest(r))
        p['case_id']='different';self.assertEqual(starter.run('product-test',p,r)['status'],'inconclusive')
    def test_cli_preserves_sources_and_never_overwrites_outputs(self):
        source=ROOT/'examples/starter/ad-profit.json';before=source.read_bytes()
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'new';cmd=[sys.executable,str(ROOT/'scripts/run_starter.py'),'ad-profit',str(source),'--output-dir',str(dest)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertTrue((dest/'outcome.json').exists())
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        self.assertEqual(before,source.read_bytes())
    def test_selected_skill_link_keeps_governance_and_conflicts_safe(self):
        name='advertising-analysis-measurement-optimization'
        with tempfile.TemporaryDirectory() as td:
            dest=Path(td)/'skills';self.assertEqual(installer.install(dest,[name]),[])
            real=(dest/name).resolve();self.assertTrue((real.parent/'governance/interaction/interaction-governance.md').is_file())
            self.assertEqual(installer.install(dest,[name],True),[])
            (dest/name).unlink();(dest/name).mkdir()
            self.assertTrue(installer.install(dest,[name]));self.assertTrue((dest/name).is_dir())
    def test_invalid_cutoff_and_nested_inputs(self):
        for task in starter.TASKS:
            for value in (123, [], 'bad', '2026-01-01'):
                r = starter.run(task, dict(self.payload(task), as_of_time=value))
                self.assertIn('as_of_time', r['error'])
            self.assertEqual(starter.run(task, dict(self.payload(task), data=[None]))['status'], 'inconclusive')

    def test_scope_and_version_identity(self):
        p = self.payload('ad-profit')
        old = starter.run('ad-profit',p)
        for key in ('object_id','platform','country','currency','source_class'):
            obj = dict(p, **{key:'user_assertion'})
            if key == 'currency':
                obj['data'] = [dict(p['data'][0],currency=obj[key])]
            self.assertIn(key,starter.run('ad-profit',obj,old)['error'])
        for bad in ({},dict(old,version=True),dict(old,context=None)):
            self.assertEqual(starter.run('ad-profit',p,bad)['status'],'inconclusive')

    def test_profit_boundary_and_provisional_precedence(self):
        p = self.payload('ad-profit')
        for spend,signal in [(200,'profit'),(400,'break_even'),(500,'loss')]:
            p['data'][0]['ad_spend'] = spend
            r = starter.run('ad-profit',p)
            self.assertEqual(r['signal'],signal)
            self.assertIn('400.0 USD',starter.render(r).split('<details>')[0])
        p['data'][0]['cogs'] = 900
        self.assertIn('单靠削减广告无法保本',starter.run('ad-profit',p)['next_action'])
        p['data'][0]['maturity'] = 'immature'
        r = starter.run('ad-profit',p)
        self.assertEqual(r['signal'],'provisional')
        self.assertIn('暂估',r['conclusion'])

    def test_funnel_and_inventory_actions(self):
        p = self.payload('product-test')
        self.assertIn('24,000',starter.render(starter.run('product-test',p)).split('<details>')[0])
        p['data']['price'] = 10
        self.assertEqual(starter.run('product-test',p)['signal'],'nonpositive_unit')
        p = self.payload('replenishment')
        p['data']['cash_capacity_units'] = 60
        self.assertEqual(starter.run('replenishment',p)['signal'],'constrained')
        p['data']['timeline'][0]['demand'] = 55
        r = starter.run('replenishment',p)
        self.assertEqual(r['signal'],'coverage_gap')
        self.assertIn('week-1',r['conclusion'])
        self.assertIn('15',r['conclusion'])

    def test_csv_mapping_controls_and_lineage(self):
        p = self.payload('ad-profit')
        row = p.pop('data')[0]
        row['花费'] = row.pop('ad_spend')
        p.update(column_map={'ad_spend':'花费'},ledger_control={'rows':1,'gross_revenue':1000,'ad_spend':200})
        with tempfile.TemporaryDirectory() as td:
            src = Path(td)/'input.csv'
            def write():
                with src.open('w',encoding='utf-8-sig',newline='') as f:
                    w = csv.DictWriter(f,fieldnames=row)
                    w.writeheader()
                    w.writerow(row)
            write()
            meta = Path(td)/'meta.json'
            meta.write_text(json.dumps(p))
            dest = Path(td)/'result'
            subprocess.run([sys.executable,str(ROOT/'scripts/run_starter.py'),'ad-profit',str(meta),
                            '--ledger-csv',str(src),'--output-dir',str(dest)],check=True,capture_output=True)
            r = json.loads((dest/'result.json').read_text())
            self.assertEqual(r['metrics']['ad_contribution_profit'],200)
            self.assertEqual(r['ledger_sha256'],starter.hashlib.sha256(src.read_bytes()).hexdigest())
            for key in p['ledger_control']:
                wrong = dict(p,ledger_control=dict(p['ledger_control'],**{key:99}))
                with self.assertRaises(ValueError): starter.import_ledger(wrong,src)
            for bad in ('','NaN','-3','1,200'):
                row['花费'] = bad
                write()
                with self.assertRaises(ValueError): starter.import_ledger(p,src)

    def test_blind_review_pairing(self):
        row = dict.fromkeys(pilot.FIELDS,0)
        row.update(case_id='t',candidate_id='A',reviewer_ref='r',evidence_ref='e',input_hash='h',
                   evidence_cutoff='d',source_class='synthetic_fixture',completed=True,understood_next_action=False)
        payload = dict(production_ready=False,expected_candidates=['A','B'],records=[row])
        with self.assertRaises(ValueError): pilot.evaluate(payload)
        payload['records'].append(dict(row,candidate_id='B'))
        self.assertTrue(pilot.evaluate(payload)['paired_panel_complete'])
        payload['records'][1]['reviewer_ref']='other'
        self.assertFalse(pilot.evaluate(payload)['paired_panel_complete'])
        payload['records'][1]['source_class']='authorized_historical'
        with self.assertRaises(ValueError): pilot.evaluate(payload)

if __name__=='__main__':unittest.main()
