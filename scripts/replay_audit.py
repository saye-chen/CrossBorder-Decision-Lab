"""Freeze a blinded prediction before importing outcomes. No L4 certification."""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from run_starter import ROOT, digest, required


def timepoint(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError('timezone required')
    return dt


def freeze(data):
    keys = 'case_id object_id source_class authorization_ref deidentification_ref input_hash evidence_cutoff metric unit horizon owner model_version parameter_version prediction baseline'.split()
    required(data,keys)
    if set(data) != set(keys):
        raise ValueError('unexpected fields before unblinding')
    if data['source_class'] not in ('authorized_historical','synthetic_fixture'):
        raise ValueError('unsupported source')
    for k in keys:
        if k in ('prediction','baseline'):
            if type(data[k]) not in (int,float) or not math.isfinite(data[k]):
                raise ValueError('finite numeric prediction and baseline required')
        elif not isinstance(data[k],str) or not data[k].strip():
            raise ValueError(k)
    if len(data['input_hash']) != 64 or set(data['input_hash']) - set('0123456789abcdef'):
        raise ValueError('input_hash')
    if timepoint(data['evidence_cutoff']) >= timepoint(data['horizon']):
        raise ValueError('invalid forecast window')
    return {'prediction':data,'freeze_hash':digest(data),'production_ready':False}


def evaluate(frozen,outcome,anchor):
    data = frozen['prediction']
    if digest(frozen) != digest(freeze(data)) or frozen['freeze_hash'] != anchor:
        raise ValueError('freeze fingerprint mismatch')
    required(outcome,'case_id object_id metric unit horizon actual evidence_ref matured_at reviewed_at reviewer review_status conflict_of_interest concurrent_changes'.split())
    if any(data[k]!=outcome[k] for k in ('case_id','object_id','metric','unit','horizon')):
        raise ValueError('outcome scope mismatch')
    if outcome.get('source_class',data['source_class']) != data['source_class']:
        raise ValueError('outcome source mismatch')
    if data['source_class'] == 'authorized_historical':
        required(outcome,['source_class','freeze_hash'])
    if outcome.get('freeze_hash',anchor) != anchor:
        raise ValueError('outcome belongs to another prediction')
    reviewer = outcome['reviewer']
    if (not isinstance(reviewer,str) or not reviewer.strip() or reviewer.strip().casefold()==data['owner'].strip().casefold()
            or outcome['review_status']!='passed' or outcome['conflict_of_interest']!='none'):
        raise ValueError('review unresolved')
    if not isinstance(outcome['concurrent_changes'],list) or not isinstance(outcome['evidence_ref'],str) or not outcome['evidence_ref'].strip():
        raise ValueError('missing evidence or concurrent change record')
    if not timepoint(data['horizon']) <= timepoint(outcome['matured_at']) <= timepoint(outcome['reviewed_at']) <= datetime.now(timezone.utc):
        raise ValueError('premature outcome or review')
    actual = outcome['actual']
    if type(actual) not in (int,float) or not math.isfinite(actual):
        raise ValueError('invalid observation')
    error = data['prediction'] - actual
    base_error = data['baseline'] - actual
    if not all(math.isfinite(x) for x in (error,base_error)):
        raise ValueError('nonfinite prediction error')
    return dict(case_id=data['case_id'],source_class=data['source_class'],metric=data['metric'],unit=data['unit'],
                freeze_hash=anchor,outcome_hash=digest(outcome),prediction_error=error,baseline_error=base_error,
                absolute_error_reduction=abs(base_error)-abs(error),concurrent_changes=outcome['concurrent_changes'],
                independent_review_verified=False,authorization_verified=False,production_ready=False,
                l4_status='not_changed',automatic_calibration=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--outcome',type=Path)
    p.add_argument('--anchor')
    a = p.parse_args()
    try:
        if ROOT in a.output.resolve().parents or bool(a.outcome)!=bool(a.anchor):
            raise ValueError('use external output; pair outcome with separately retained anchor')
        data = json.loads(a.input.read_text())
        result = evaluate(data,json.loads(a.outcome.read_text()),a.anchor) if a.outcome else freeze(data)
        text = json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)
        with a.output.open('x') as stream:
            stream.write(text+'\n')
        print(result['freeze_hash'])
    except (OSError,ValueError,TypeError,AttributeError,KeyError,OverflowError) as exc:
        p.error(str(exc))
