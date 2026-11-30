#!/usr/bin/env python3
import math
from common import main,n,num
def quantile(xs,q):
    ys=sorted(xs);pos=(len(ys)-1)*q;lo=math.floor(pos);hi=math.ceil(pos)
    return ys[lo] if lo==hi else ys[lo]+(ys[hi]-ys[lo])*(pos-lo)
def croston(hist,alpha):
    nonzero=[(i,x) for i,x in enumerate(hist) if x>0]
    if not nonzero:return 0
    z=nonzero[0][1];interval=nonzero[0][0]+1;last=nonzero[0][0]
    for i,x in nonzero[1:]: z=alpha*x+(1-alpha)*z;interval=alpha*(i-last)+(1-alpha)*interval;last=i
    return z/max(interval,1e-9)
def _median(xs):
    ys=sorted(xs)
    mid=len(ys)//2
    return ys[mid] if len(ys)%2 else (ys[mid-1]+ys[mid])/2.0


def _impute_stockout_history(hist, censored, seasonality=None, sessions=None):
    """Reconstruct stockout-censored demand from non-stockout periods without mixing per-period and per-session units."""
    if not any(censored):
        return list(hist), 0
    if all(censored):
        raise ValueError("all historical periods are stockout-censored; cannot establish demand baseline")
    clean_period_levels = []
    clean_session_cvrs = []
    for idx, (val, is_out) in enumerate(zip(hist, censored)):
        if is_out:
            continue
        seas = seasonality[idx] if seasonality else 1.0
        level = val / max(seas, 0.05)
        clean_period_levels.append(level)
        if sessions is not None and sessions[idx] > 0:
            clean_session_cvrs.append(level / sessions[idx])

    nonzero_levels = [r for r in clean_period_levels if r > 0]
    ref_period_level = _median(nonzero_levels) if nonzero_levels else _median(clean_period_levels)
    max_clean_level = max(nonzero_levels) if nonzero_levels else max(clean_period_levels)
    nonzero_cvrs = [r for r in clean_session_cvrs if r > 0]
    ref_cvr = _median(nonzero_cvrs) if nonzero_cvrs else None

    reconstructed = []
    imputed_count = 0
    for idx, (val, is_out) in enumerate(zip(hist, censored)):
        if is_out:
            seas = seasonality[idx] if seasonality else 1.0
            if sessions is not None and sessions[idx] > 0 and ref_cvr is not None:
                raw_est = ref_cvr * sessions[idx] * seas
                cap_est = max(ref_period_level * 3.0, max_clean_level * 2.0) * seas
                est = min(raw_est, cap_est)
            else:
                est = ref_period_level * seas
            reconstructed.append(max(val, est))
            imputed_count += 1
        else:
            reconstructed.append(val)
    return reconstructed, imputed_count


def run(d):
    hist=[num(x,"history",0) for x in d.get("history",[])]
    if len(hist)<3: raise ValueError("history requires at least 3 observations")
    horizon=int(n(d,"horizon",1,1))
    censored=d.get("stockout_flags",[])
    if censored and len(censored)!=len(hist): raise ValueError("stockout_flags length differs from history")
    seasonality=d.get("seasonality_indices")
    if seasonality is not None:
        seasonality=[num(x,"seasonality_indices",0.05) for x in seasonality]
        if len(seasonality)!=len(hist): raise ValueError("seasonality_indices length differs from history")
    future_seasonality=d.get("future_seasonality_indices")
    if future_seasonality is not None:
        future_seasonality=[num(x,"future_seasonality_indices",0) for x in future_seasonality]
        if len(future_seasonality)!=horizon: raise ValueError("future_seasonality_indices length must equal horizon")
    sessions=d.get("traffic_sessions")
    if sessions is not None:
        sessions=[num(x,"traffic_sessions",0) for x in sessions]
        if len(sessions)!=len(hist): raise ValueError("traffic_sessions length differs from history")

    stockout_warning=bool(censored and any(censored))
    impute_enabled=bool(d.get("impute_censored",True))
    working_hist, imputed_periods = (
        _impute_stockout_history(hist, censored, seasonality, sessions)
        if (stockout_warning and impute_enabled)
        else (list(hist), 0)
    )
    deseasonalized = (
        [v / s for v, s in zip(working_hist, seasonality)]
        if seasonality is not None
        else working_hist
    )

    window=int(n(d,"window",min(4,len(deseasonalized)),1));window=min(window,len(deseasonalized))
    zero_share=sum(x==0 for x in deseasonalized)/len(deseasonalized)
    requested=d.get("method","auto")
    if requested not in ["auto","moving_average","croston"]: raise ValueError("unsupported forecast method")
    method="croston" if requested=="croston" or (requested=="auto" and zero_share>=n(d,"intermittent_zero_share",.4)) else "moving_average"
    base=croston(deseasonalized,num(d.get("croston_alpha",.2),"croston_alpha",0)) if method=="croston" else sum(deseasonalized[-window:])/window
    factor=num(d.get("causal_factor",1),"causal_factor",0)
    hangover=num(d.get("post_promo_hangover_factor",1),"post_promo_hangover_factor",0)
    point=base*factor
    errors=[]
    backtest_actuals=[]
    backtest_preds=[]
    for i in range(window,len(deseasonalized)):
        pred=croston(deseasonalized[:i],num(d.get("croston_alpha",.2),"croston_alpha",0)) if method=="croston" else sum(deseasonalized[i-window:i])/window
        seas_i=seasonality[i] if seasonality is not None else 1.0
        actual_i=deseasonalized[i]*seas_i
        pred_i=pred*seas_i
        backtest_actuals.append(actual_i)
        backtest_preds.append(pred_i)
        errors.append(deseasonalized[i]-pred)
    abs_errors=[abs(x) for x in errors] or [0]
    q=num(d.get("interval_quantile",.9),"interval_quantile",0)
    if not 0 <= q <= 1: raise ValueError("interval_quantile must be in [0, 1]")
    spread=quantile(abs_errors,q)

    forecast_series=[]
    intervals=[]
    for i in range(horizon):
        seas_mult=future_seasonality[i] if future_seasonality is not None else 1.0
        hang_mult=hangover if i==0 else 1.0
        p_i=point*seas_mult*hang_mult
        s_i=spread*seas_mult
        forecast_series.append(round(p_i,6))
        intervals.append({"period":i+1,"low":round(max(0,p_i-s_i),6),"high":round(p_i+s_i,6)})

    model_backtest_metrics=None
    if backtest_actuals:
        bt_denom=sum(backtest_actuals)
        model_backtest_metrics={
            "bias":round(sum(p-a for p,a in zip(backtest_preds,backtest_actuals))/len(backtest_actuals),6),
            "wape":round(sum(abs(p-a) for p,a in zip(backtest_preds,backtest_actuals))/bt_denom,6) if bt_denom else None,
            "samples":len(backtest_actuals),
            "evaluation_source":"walk_forward_backtest",
        }

    actual=d.get("actual");metrics=model_backtest_metrics;caller_metrics=None
    if actual:
        actuals=[num(x,"actual",0) for x in actual]
        if len(actuals)!=horizon and not d.get("forecast"):
            raise ValueError("actual length must equal horizon when evaluating model forecast")
        if len(actuals)==horizon:
            denom=sum(actuals)
            metrics={
                "bias":round(sum(f-a for f,a in zip(forecast_series,actuals))/len(actuals),6),
                "wape":round(sum(abs(f-a) for f,a in zip(forecast_series,actuals))/denom,6) if denom else None,
                "evaluation_source":"model_forecast_vs_actual",
            }
        if d.get("forecast") is not None:
            if len(actuals)!=len(d["forecast"]): raise ValueError("actual and forecast lengths differ")
            caller_forecasts=[num(x,"forecast",0) for x in d["forecast"]]
            c_denom=sum(actuals)
            caller_metrics={
                "bias":round(sum(f-a for f,a in zip(caller_forecasts,actuals))/len(actuals),6),
                "wape":round(sum(abs(f-a) for f,a in zip(caller_forecasts,actuals))/c_denom,6) if c_denom else None,
                "self_supplied_not_model_backtest":True,
            }
    quality="conditional" if stockout_warning else "usable"
    out={
        "point_forecast":round(forecast_series[0],6),
        "forecast":forecast_series,
        "lower":intervals[0]["low"],
        "upper":intervals[0]["high"],
        "intervals":intervals,
        "error_quantile":round(spread,6),
        "metrics":metrics,
        "model_backtest_metrics":model_backtest_metrics,
        "method":method+("_deseasonalized" if seasonality is not None else "")+"_with_empirical_error",
        "zero_share":round(zero_share,6),
        "stockout_censoring_warning":stockout_warning,
        "imputed_stockout_periods":imputed_periods,
        "decision_quality":quality,
    }
    if caller_metrics is not None:
        out["caller_forecast_metrics"]=caller_metrics
    if imputed_periods:
        raw_base=croston(hist,num(d.get("croston_alpha",.2),"croston_alpha",0)) if method=="croston" else sum(hist[-window:])/window
        out["unadjusted_point_forecast"]=round(raw_base*factor,6)
        out["reconstructed_history"]=[round(v,6) for v in working_hist]
    return out
if __name__=="__main__":main(run)
