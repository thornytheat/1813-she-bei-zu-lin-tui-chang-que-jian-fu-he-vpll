from datetime import datetime, timedelta, timezone
import pytest
from returnrental.missed_scan.contracts import return_ScanVersion, return_Period
from returnrental.missed_scan.service import return_build_trial, return_trial_freshness
from returnrental.profile import return_AREA_NAMES

Z = return_AREA_NAMES
PERIOD = return_Period(datetime(2025, 12, 28, tzinfo=timezone(timedelta(hours=8))))


def at(day, hour=0):
    return datetime(2025, 12, day, hour, tzinfo=timezone(timedelta(hours=8)))


def closed(reference, area, day, missing, backtest=False):
    return return_ScanVersion(reference, area, at(day), at(day, 6), missing, backtest, 1)


def live(reference, area, day):
    return return_ScanVersion(reference, area, at(day), None, None, False, 1)


def zones(trial):
    return {return_zone.area: return_zone for return_zone in trial.zones}


def entry(trial, reference):
    return next(return_item for return_item in trial.queue if return_item.reference == reference)


def test_blank_missing_accepted_and_zero_counted_apart():
    # TRAP-55
    rows = [closed('A-P1', Z[0], 2, 3), closed('A-P2', Z[0], 2, 1),
            closed('A-Z1', Z[0], 3, 0), closed('A-Z2', Z[0], 3, 0),
            closed('A-B1', Z[0], 4, None), closed('A-B2', Z[0], 4, None), closed('A-B3', Z[0], 5, None),
            closed('B-P1', Z[1], 4, 1), closed('C-P1', Z[2], 4, 2),
            live('L-A1', Z[0], 20)]
    trial = return_build_trial(rows, PERIOD, 100)
    zone = zones(trial)[Z[0]]
    assert (zone.fit_positives, zone.fit_zeros, zone.fit_blanks) == (2, 2, 3)
    assert zone.zone_rate == 0.5
    assert zone.warehouse_rate == round(4/6, 6)
    assert trial.pending == 1
    placed = entry(trial, 'L-A1')
    assert placed.state == 'scheduled' and placed.units == 12


def test_backtest_orders_never_enter_fit():
    # TRAP-56
    rows = [closed('A-P1', Z[0], 2, 2), closed('A-Z1', Z[0], 2, 0),
            closed('B-P1', Z[1], 3, 1), closed('C-P1', Z[2], 3, 1), live('L-1', Z[0], 20)]
    before = return_build_trial(rows, PERIOD, 100)
    after = return_build_trial(rows+[closed(f'A-T{i}', Z[0], 5, 3, backtest=True) for i in range(5)], PERIOD, 100)
    first, second = zones(before)[Z[0]], zones(after)[Z[0]]
    assert (first.fit_positives, first.fit_zeros) == (second.fit_positives, second.fit_zeros) == (1, 1)
    assert first.zone_rate == second.zone_rate == 0.5
    assert first.warehouse_rate == second.warehouse_rate == 0.75
    assert first.backtest_count == 0 and second.backtest_count == 5


def test_late_rescan_waits_next_period_and_frozen_samples_hold():
    # TRAP-57
    rows = [closed('A-P1', Z[0], 2, 2), closed('A-Z1', Z[0], 2, 0),
            closed('B-P1', Z[1], 3, 1), closed('C-P1', Z[2], 3, 1), live('L-1', Z[0], 20)]
    before = return_build_trial(rows, PERIOD, 100)
    rescan = return_ScanVersion('L-1', Z[0], at(29), at(29, 6), 2, False, 2)
    after = return_build_trial(rows+[rescan], PERIOD, 100)
    assert after.source_key == before.source_key
    assert after.fingerprint == before.fingerprint
    assert 'L-1' in after.carried
    assert entry(after, 'L-1').state == entry(before, 'L-1').state
    refreshed = return_build_trial(rows+[rescan], return_Period(at(30)), 100)
    assert refreshed.source_key != before.source_key
    assert zones(refreshed)[Z[0]].fit_positives == 2
    assert 'L-1' not in {return_item.reference for return_item in refreshed.queue}
    assert refreshed.pending == 0


def test_borrow_balances_missed_and_false_unbox():
    # TRAP-58
    rows = [closed(f'A-P{i}', Z[0], 2, 1) for i in range(9)]+[closed('A-Z0', Z[0], 2, 0)]
    rows += [closed(f'B-Z{i}', Z[1], 3, 0) for i in range(40)]
    rows += [closed('C-P0', Z[2], 3, 1)]
    rows += [closed(f'A-T{i}', Z[0], 4, 0, backtest=True) for i in range(4)]
    rows += [closed('C-T0', Z[2], 4, 1, backtest=True), closed('C-T1', Z[2], 4, 1, backtest=True),
             closed('C-T2', Z[2], 4, 0, backtest=True)]
    trial = return_build_trial(rows, PERIOD, 100)
    zone_a, zone_c = zones(trial)[Z[0]], zones(trial)[Z[2]]
    assert zone_a.zone_rate == 0.9
    assert zone_a.warehouse_rate == round(10/51, 6)
    assert zone_a.borrow == 0.9
    assert zone_a.estimate < 0.30
    assert zone_a.missed == 0 and zone_a.false_unbox == 0
    assert len(zone_a.grid) == 8
    assert zone_c.borrow == 0.0
    assert zone_c.missed == 0 and zone_c.false_unbox == 1
    assert zone_c.warehouse_missed == 2


def test_tie_in_backtest_prefers_less_borrowing():
    rows = [closed('A-P0', Z[0], 2, 1),
            closed('B-P0', Z[1], 2, 1), closed('B-P1', Z[1], 2, 1), closed('B-P2', Z[1], 3, 1),
            closed('B-Z0', Z[1], 3, 0), closed('B-Z1', Z[1], 3, 0),
            closed('C-P0', Z[2], 2, 1), closed('C-P1', Z[2], 3, 1), closed('C-Z0', Z[2], 3, 0),
            closed('A-T0', Z[0], 4, 1, backtest=True), closed('A-T1', Z[0], 4, 0, backtest=True)]
    zone = zones(return_build_trial(rows, PERIOD, 100))[Z[0]]
    assert zone.zone_rate == 1.0
    assert zone.warehouse_rate == round(6/9, 6)
    assert zone.borrow == 0.0
    assert zone.missed == 0 and zone.false_unbox == 1


def test_zone_worse_than_warehouse_goes_manual_without_minutes():
    # TRAP-59
    rows = [closed('A-P0', Z[0], 2, 1)]+[closed(f'A-Z{i}', Z[0], 2, 0) for i in range(9)]
    rows += [closed(f'B-P{i}', Z[1], 2, 1) for i in range(5)]+[closed(f'B-Z{i}', Z[1], 3, 0) for i in range(5)]
    rows += [closed(f'C-P{i}', Z[2], 2, 1) for i in range(4)]+[closed(f'C-Z{i}', Z[2], 3, 0) for i in range(6)]
    rows += [closed('A-T0', Z[0], 4, 2, backtest=True)]
    rows += [closed(f'A-T{i}', Z[0], 4, 0, backtest=True) for i in range(1, 6)]
    rows += [live('L-A1', Z[0], 20), live('L-B1', Z[1], 20)]
    trial = return_build_trial(rows, PERIOD, 100)
    zone = zones(trial)[Z[0]]
    assert zone.zone_rate == 0.1
    assert zone.warehouse_rate == round(10/30, 6)
    assert zone.missed == 1 and zone.warehouse_missed == 0
    assert zone.reasons == ('ZONE_BACKTEST_MISS_EXCEEDS_WAREHOUSE',)
    stuck = entry(trial, 'L-A1')
    assert stuck.state == 'manual' and stuck.units == 0
    assert stuck.resolution == ('ZONE_BACKTEST_MISS_EXCEEDS_WAREHOUSE',)
    assert trial.summary()['used'] == 12


def test_zone_without_positive_orders_goes_manual():
    rows = [closed(f'A-Z{i}', Z[0], 2, 0) for i in range(3)]
    rows += [closed('A-B0', Z[0], 3, None), closed('A-B1', Z[0], 3, None)]
    rows += [closed('B-P0', Z[1], 2, 1), closed('B-P1', Z[1], 2, 2), closed('B-Z0', Z[1], 3, 0)]
    rows += [closed('C-B0', Z[2], 2, None)]
    rows += [live('L-A1', Z[0], 20), live('L-C1', Z[2], 20)]
    trial = return_build_trial(rows, PERIOD, 100)
    zone_a, zone_c = zones(trial)[Z[0]], zones(trial)[Z[2]]
    assert zone_a.reasons == ('ZONE_LACKS_POSITIVE_ORDERS',)
    assert zone_a.zone_rate == 0.0 and zone_a.fit_blanks == 2
    assert zone_c.zone_rate is None and zone_c.fit_blanks == 1
    assert zone_c.estimate == zone_c.warehouse_rate == round(2/6, 6)
    for reference in ('L-A1', 'L-C1'):
        placed = entry(trial, reference)
        assert placed.state == 'manual' and placed.units == 0
    assert trial.summary()['used'] == 0


def test_budget_reconciles_and_manual_costs_no_minutes():
    rows = [closed(f'A-P{i}', Z[0], 2, 1) for i in range(8)]+[closed(f'A-Z{i}', Z[0], 2, 0) for i in range(2)]
    rows += [closed(f'B-P{i}', Z[1], 2, 1) for i in range(6)]+[closed(f'B-Z{i}', Z[1], 3, 0) for i in range(2)]
    rows += [closed(f'C-Z{i}', Z[2], 2, 0) for i in range(5)]
    rows += [live(f'L-A{i}', Z[0], 20) for i in range(3)]
    rows += [live(f'L-B{i}', Z[1], 20) for i in range(2)]
    rows += [live('L-C0', Z[2], 20)]
    trial = return_build_trial(rows, PERIOD, 48)
    summary = trial.summary()
    assert summary['used']+summary['remaining'] == 48
    assert summary['used'] == 48
    assert [return_item.reference for return_item in trial.queue if return_item.state == 'scheduled'] == \
           ['L-A0', 'L-A1', 'L-A2', 'L-B0']
    assert sum(return_item.state == 'waiting' for return_item in trial.queue) == 1
    assert entry(trial, 'L-C0').state == 'manual'
    assert all(return_item.units == 12 for return_item in trial.queue if return_item.state == 'scheduled')
    assert all(return_item.units == 0 for return_item in trial.queue if return_item.state != 'scheduled')
    idle = return_build_trial(rows, PERIOD, 0)
    assert idle.summary()['used'] == 0 and idle.remaining == 0
    assert 'scheduled' not in idle.summary()['states']


def test_upstream_update_invalidates_trial():
    # TRAP-60
    rows = [closed('A-P0', Z[0], 2, 1), closed('A-Z0', Z[0], 2, 0),
            closed('B-P0', Z[1], 2, 1), closed('C-P0', Z[2], 2, 1),
            live('L-1', Z[0], 20), live('L-2', Z[1], 20)]
    trial = return_build_trial(rows, PERIOD, 100)
    assert return_trial_freshness(trial, rows, PERIOD)['stale'] is False
    completed = rows+[return_ScanVersion('L-1', Z[0], at(27), at(27, 6), 2, False, 2)]
    assert return_trial_freshness(trial, completed, PERIOD)['stale'] is True
    refreshed = return_build_trial(completed, PERIOD, 100)
    assert refreshed.source_key != trial.source_key
    assert zones(refreshed)[Z[0]].fit_positives == 2
    assert refreshed.pending == 1
    late = rows+[return_ScanVersion('L-1', Z[0], at(29), at(29, 6), 2, False, 2)]
    assert return_trial_freshness(trial, late, PERIOD)['stale'] is False


def test_invalid_inputs_fail_closed():
    with pytest.raises(ValueError, match='时区'):
        return_ScanVersion('R1', Z[0], datetime(2025, 12, 2), None, None, False, 1)
    with pytest.raises(ValueError, match='时区'):
        return_Period(datetime(2025, 12, 28))
    for bad in (-1, True, 1.5, 'x'):
        with pytest.raises(ValueError, match='缺失数'):
            return_ScanVersion('R1', Z[0], at(2), None, bad, False, 1)
    with pytest.raises(ValueError, match='分区'):
        return_ScanVersion('R1', '不存在', at(2), None, None, False, 1)
    with pytest.raises(ValueError, match='回测'):
        return_ScanVersion('R1', Z[0], at(2), None, None, 'yes', 1)
    with pytest.raises(ValueError, match='修订'):
        return_ScanVersion('R1', Z[0], at(2), None, None, False, 0)
    with pytest.raises(ValueError, match='单号'):
        return_ScanVersion('坏 单', Z[0], at(2), None, None, False, 1)
    for bad in (-1, True, 5001, 3.5):
        with pytest.raises(ValueError, match='容量'):
            return_build_trial([], PERIOD, bad)
    with pytest.raises(ValueError, match='分钟'):
        return_build_trial([], PERIOD, 10, unit_minutes=0)
    with pytest.raises(ValueError, match='阈值'):
        return_build_trial([], PERIOD, 10, cutoff=1.5)
    with pytest.raises(ValueError, match='成本'):
        return_build_trial([], PERIOD, 10, miss_cost=0)
    conflict = [return_ScanVersion('R1', Z[0], at(2), None, None, False, 1),
                return_ScanVersion('R1', Z[0], at(2), at(2, 6), 1, False, 1)]
    with pytest.raises(ValueError, match='冲突'):
        return_build_trial(conflict, PERIOD, 10)


def test_trial_is_deterministic_regardless_of_delivery_order():
    rows = [closed('A-P0', Z[0], 2, 1), closed('A-Z0', Z[0], 2, 0),
            closed('B-P0', Z[1], 3, 1), closed('C-P0', Z[2], 3, 1),
            closed('A-T0', Z[0], 4, 0, backtest=True),
            live('L-1', Z[0], 20), live('L-2', Z[1], 20)]
    forward = return_build_trial(rows, PERIOD, 60)
    shuffled = return_build_trial(list(reversed(rows)), PERIOD, 60)
    assert forward.fingerprint == shuffled.fingerprint
    assert [return_item.public() for return_item in forward.queue] == \
           [return_item.public() for return_item in shuffled.queue]
    redelivered = return_build_trial(rows+[rows[0]], PERIOD, 60)
    assert redelivered.fingerprint == forward.fingerprint


def test_summary_accounts_every_live_order():
    rows = [closed('A-P0', Z[0], 2, 1), closed('A-Z0', Z[0], 2, 0),
            closed('B-P0', Z[1], 2, 1), closed('C-Z0', Z[2], 2, 0),
            live('L-1', Z[0], 20), live('L-2', Z[1], 20), live('L-3', Z[2], 20)]
    trial = return_build_trial(rows, PERIOD, 12)
    summary = trial.summary()
    assert sum(summary['states'].values()) == summary['total'] == 3
    assert summary['pending'] == 3
    assert summary['used']+summary['remaining'] == 12
    assert summary['fallback_zones'] == [Z[2]]


def test_empty_delivery_falls_back_everywhere():
    trial = return_build_trial([], PERIOD, 100)
    assert trial.summary()['total'] == 0 and trial.summary()['used'] == 0
    assert all(return_zone.reasons == ('ZONE_LACKS_POSITIVE_ORDERS',) for return_zone in trial.zones)
    assert all(return_zone.estimate is None for return_zone in trial.zones)
