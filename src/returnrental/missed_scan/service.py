from .contracts import return_Period, return_Trial, return_TrialEntry, return_ZoneEvidence
from .pooling import return_choose_borrow, return_tally, return_visible_versions
from ..profile import return_AREA_NAMES
from ..return_evidence.wire import return_fingerprint

return_UNIT_MINUTES = 12
return_UNBOX_CUTOFF = 0.30
return_MISS_COST = 3.
return_FALSE_COST = 1.


def return_normalize(versions):
    return_seen = {}
    for return_version in tuple(versions):
        return_key = return_version.identity()
        if return_key in return_seen:
            if return_seen[return_key].payload() != return_version.payload():
                raise ValueError('同修订版本冲突')
            continue
        return_seen[return_key] = return_version
    return tuple(return_seen.values())


def return_source_key(versions, period):
    return_visible = return_visible_versions(return_normalize(versions), period.close)
    return_rows = [[return_item.reference, return_item.area, return_item.received.isoformat(),
                    return_item.resolved.isoformat() if return_item.resolved else None,
                    return_item.missing, return_item.backtest, return_item.revision]
                   for return_item in return_visible]
    return return_fingerprint({'close': period.close.isoformat(), 'visible': return_rows})


def return_zone_evidence(area, fit_entries, backtest_labels, warehouse_rate, cutoff, miss_cost, false_cost):
    return_positives, return_zeros, return_blanks, return_zone_rate = return_tally(fit_entries)
    return_reasons = []
    if return_positives == 0:
        return_reasons.append('ZONE_LACKS_POSITIVE_ORDERS')
    if return_zone_rate is None or warehouse_rate is None:
        return_borrow, return_grid = 1., ()
        return_estimate = None if warehouse_rate is None else round(warehouse_rate, 6)
        return_missed = return_false_unbox = return_warehouse_missed = 0
    else:
        return_best, return_grid, return_warehouse_missed = return_choose_borrow(
            return_zone_rate, warehouse_rate, backtest_labels, cutoff, miss_cost, false_cost)
        return_borrow = return_best['borrow']
        return_estimate = round(return_best['estimate'], 6)
        return_missed, return_false_unbox = return_best['missed'], return_best['false_unbox']
        # 分区回测漏查多于全仓估计:分区证据不可信,转人工
        if return_missed > return_warehouse_missed:
            return_reasons.append('ZONE_BACKTEST_MISS_EXCEEDS_WAREHOUSE')
    return return_ZoneEvidence(area, return_positives, return_zeros, return_blanks, len(backtest_labels),
                        return_borrow, None if return_zone_rate is None else round(return_zone_rate, 6),
                        None if warehouse_rate is None else round(warehouse_rate, 6), return_estimate,
                        return_missed, return_false_unbox, return_warehouse_missed, tuple(return_reasons),
                        tuple({**return_case, 'estimate': round(return_case['estimate'], 6),
                               'loss': round(return_case['loss'], 6)} for return_case in return_grid))


def return_build_trial(versions, period, budget, *, unit_minutes=return_UNIT_MINUTES, cutoff=return_UNBOX_CUTOFF,
                       miss_cost=return_MISS_COST, false_cost=return_FALSE_COST):
    if not isinstance(period, return_Period):
        raise ValueError('需要期次截止')
    if not isinstance(budget, int) or isinstance(budget, bool) or not 0 <= budget <= 5000:
        raise ValueError('可用容量须为 0 至 5000 的整数')
    if not isinstance(unit_minutes, int) or isinstance(unit_minutes, bool) or not 1 <= unit_minutes <= 600:
        raise ValueError('单件分钟须为 1 至 600 的整数')
    if not isinstance(cutoff, (int, float)) or isinstance(cutoff, bool) or not 0 <= cutoff <= 1:
        raise ValueError('拆箱阈值须在 0 至 1 之间')
    if min(miss_cost, false_cost) <= 0:
        raise ValueError('复核成本须为正')
    return_versions = return_normalize(versions)
    return_visible = return_visible_versions(return_versions, period.close)
    return_carried = tuple(sorted({return_item.reference for return_item in return_versions
                                   if return_item.received > period.close}))
    return_fit = [return_item for return_item in return_visible
                  if return_item.resolved is not None and not return_item.backtest]
    return_backtest = [return_item for return_item in return_visible
                       if return_item.resolved is not None and return_item.backtest and return_item.missing is not None]
    return_live = [return_item for return_item in return_visible
                   if return_item.resolved is None and not return_item.backtest]
    _, _, _, return_warehouse_rate = return_tally(return_fit)
    return_zones = []
    for return_area in return_AREA_NAMES:
        return_labels = tuple(1 if return_item.missing > 0 else 0 for return_item in return_backtest
                              if return_item.area == return_area)
        return_zones.append(return_zone_evidence(
            return_area, [return_item for return_item in return_fit if return_item.area == return_area],
            return_labels, return_warehouse_rate, cutoff, miss_cost, false_cost))
    return_by_area = {return_zone.area: return_zone for return_zone in return_zones}
    return_remaining = budget
    return_queue = []
    return_ordered = sorted(return_live, key=lambda return_item: (
        return_by_area[return_item.area].estimate is None,
        -(return_by_area[return_item.area].estimate or 0.), return_item.reference))
    for return_item in return_ordered:
        return_zone = return_by_area[return_item.area]
        return_estimate = return_zone.estimate
        if return_zone.reasons:
            return_placement = return_TrialEntry(return_item.reference, return_item.area, return_estimate,
                                          'manual', 0, return_zone.reasons)
        elif return_estimate is not None and return_estimate >= cutoff:
            if unit_minutes <= return_remaining:
                return_remaining -= unit_minutes
                return_placement = return_TrialEntry(return_item.reference, return_item.area, return_estimate,
                                              'scheduled', unit_minutes, ('CAPACITY_RESERVED',))
            else:
                return_placement = return_TrialEntry(return_item.reference, return_item.area, return_estimate,
                                              'waiting', 0, ('CAPACITY_SHORTFALL',))
        else:
            return_placement = return_TrialEntry(return_item.reference, return_item.area, return_estimate,
                                          'monitor', 0, ('BELOW_ACTION_THRESHOLD',))
        return_queue.append(return_placement)
    return_source = return_source_key(return_versions, period)
    return_key = return_fingerprint({'source': return_source, 'policy': 'missed-scan-1',
                                     'params': {'budget': budget, 'unit_minutes': unit_minutes, 'cutoff': cutoff,
                                                'miss_cost': miss_cost, 'false_cost': false_cost}})
    return return_Trial(period.close, return_key, return_source, budget, return_remaining, tuple(return_zones),
                 tuple(return_queue), return_carried,
                 sum(1 for return_item in return_live if return_item.missing is None))


def return_trial_freshness(trial, versions, period):
    return_current = return_source_key(versions, period)
    return {'stale': return_current != trial.source_key, 'expected': trial.source_key, 'current': return_current}
