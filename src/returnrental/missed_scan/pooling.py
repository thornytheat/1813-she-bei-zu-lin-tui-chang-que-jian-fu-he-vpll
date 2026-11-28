return_BORROW_GRID = (0., .15, .3, .45, .6, .75, .9, 1.)


def return_visible_versions(versions, close):
    return_active = {}
    for return_version in versions:
        if return_version.received > close:
            continue
        return_current = return_active.get(return_version.reference)
        if return_current is None or (return_version.revision, return_version.received) > \
                (return_current.revision, return_current.received):
            return_active[return_version.reference] = return_version
    return tuple(return_active[key] for key in sorted(return_active))


def return_tally(entries):
    return_positives = sum(1 for return_item in entries if return_item.missing is not None and return_item.missing > 0)
    return_zeros = sum(1 for return_item in entries if return_item.missing == 0)
    return_blanks = sum(1 for return_item in entries if return_item.missing is None)
    return_rate = return_positives/(return_positives+return_zeros) if return_positives+return_zeros else None
    return return_positives, return_zeros, return_blanks, return_rate


def return_blend(zone_rate, warehouse_rate, borrow):
    return (1.-borrow)*zone_rate+borrow*warehouse_rate


def return_choose_borrow(zone_rate, warehouse_rate, labels, cutoff, miss_cost, false_cost):
    return_cases = []
    for return_borrow in return_BORROW_GRID:
        return_estimate = return_blend(zone_rate, warehouse_rate, return_borrow)
        return_missed = sum(1 for return_actual in labels if return_actual == 1 and return_estimate < cutoff)
        return_false_unbox = sum(1 for return_actual in labels if return_actual == 0 and return_estimate >= cutoff)
        return_cases.append({'borrow': return_borrow, 'estimate': return_estimate, 'missed': return_missed,
                             'false_unbox': return_false_unbox,
                             'loss': miss_cost*return_missed+false_cost*return_false_unbox})
    # 同损同漏时取借用更少者,保留分区差异
    return_best = min(return_cases, key=lambda return_case: (return_case['loss'], return_case['missed'], return_case['borrow']))
    return return_best, tuple(return_cases), return_cases[-1]['missed']
