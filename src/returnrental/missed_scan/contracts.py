from dataclasses import dataclass
from datetime import datetime, timezone
from ..profile import return_AREA_NAMES


def return_aware(value, label):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError(f'{label}须带时区')
    return value.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class return_ScanVersion:
    reference: str
    area: str
    received: datetime
    resolved: datetime | None
    missing: int | None
    backtest: bool
    revision: int

    def __post_init__(self):
        if not isinstance(self.reference, str) or not 1 <= len(self.reference) <= 48 or not all(
                c.isascii() and (c.isalnum() or c in '_-') for c in self.reference):
            raise ValueError('单号格式错误')
        if self.area not in return_AREA_NAMES:
            raise ValueError('分区不存在')
        object.__setattr__(self, 'received', return_aware(self.received, '入账时点'))
        if self.resolved is not None:
            object.__setattr__(self, 'resolved', return_aware(self.resolved, '结案时点'))
        if isinstance(self.missing, bool) or not (self.missing is None or isinstance(self.missing, int)) \
                or (isinstance(self.missing, int) and self.missing < 0):
            raise ValueError('缺失数须留空或为零及以上的整数')
        if not isinstance(self.backtest, bool):
            raise ValueError('回测标记须为布尔值')
        if isinstance(self.revision, bool) or not isinstance(self.revision, int) or not 1 <= self.revision <= 9999:
            raise ValueError('修订号须为 1 至 9999 的整数')

    def identity(self):
        return self.reference, self.revision

    def payload(self):
        return (self.reference, self.area, self.received, self.resolved,
                self.missing, self.backtest, self.revision)

    def public(self):
        return {'reference': self.reference, 'area': self.area, 'received': self.received.isoformat(),
                'resolved': self.resolved.isoformat() if self.resolved else None,
                'missing': self.missing, 'backtest': self.backtest, 'revision': self.revision}


@dataclass(frozen=True, slots=True)
class return_Period:
    close: datetime

    def __post_init__(self):
        object.__setattr__(self, 'close', return_aware(self.close, '期次截止'))


@dataclass(frozen=True, slots=True)
class return_ZoneEvidence:
    area: str
    fit_positives: int
    fit_zeros: int
    fit_blanks: int
    backtest_count: int
    borrow: float
    zone_rate: float | None
    warehouse_rate: float | None
    estimate: float | None
    missed: int
    false_unbox: int
    warehouse_missed: int
    reasons: tuple[str, ...]
    grid: tuple[dict, ...] = ()

    def public(self):
        return {'area': self.area, 'fit_positives': self.fit_positives, 'fit_zeros': self.fit_zeros,
                'fit_blanks': self.fit_blanks, 'backtest': self.backtest_count, 'borrow': self.borrow,
                'zone_rate': self.zone_rate, 'warehouse_rate': self.warehouse_rate, 'estimate': self.estimate,
                'missed': self.missed, 'false_unbox': self.false_unbox,
                'warehouse_missed': self.warehouse_missed, 'fallback': bool(self.reasons),
                'reasons': list(self.reasons), 'grid': [dict(return_case) for return_case in self.grid]}


@dataclass(frozen=True, slots=True)
class return_TrialEntry:
    reference: str
    area: str
    estimate: float | None
    state: str
    units: int
    resolution: tuple[str, ...]

    def public(self):
        return {'reference': self.reference, 'area': self.area, 'estimate': self.estimate,
                'state': self.state, 'units': self.units, 'resolution': list(self.resolution)}


@dataclass(frozen=True, slots=True)
class return_Trial:
    close: datetime
    fingerprint: str
    source_key: str
    budget: int
    remaining: int
    zones: tuple[return_ZoneEvidence, ...]
    queue: tuple[return_TrialEntry, ...]
    carried: tuple[str, ...]
    pending: int

    def summary(self):
        return_states = {}
        for return_item in self.queue:
            return_states[return_item.state] = return_states.get(return_item.state, 0) + 1
        return {'capacity': self.budget, 'used': self.budget-self.remaining, 'remaining': self.remaining,
                'states': return_states, 'total': len(self.queue), 'pending': self.pending,
                'carried': len(self.carried),
                'fallback_zones': [return_zone.area for return_zone in self.zones if return_zone.reasons]}

    def public(self):
        return {'close': self.close.isoformat(), 'fingerprint': self.fingerprint, 'source_key': self.source_key,
                'summary': self.summary(), 'zones': [return_zone.public() for return_zone in self.zones],
                'queue': [return_item.public() for return_item in self.queue], 'carried': list(self.carried)}
