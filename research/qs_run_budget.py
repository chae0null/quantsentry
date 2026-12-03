"""Fixed reservations for completing a comparison, before any GPU is loaded."""
import math


def plan(items, *, total_seconds, per_model_seconds=180, setup_seconds=300, workers=1):
    if not items or type(workers) is not int or workers < 1:
        raise ValueError('Nonempty manifest and positive worker count required')
    for value in (total_seconds, per_model_seconds, setup_seconds):
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('Budgets must be finite nonnegative numbers')
    if per_model_seconds <= 0 or total_seconds <= 0:
        raise ValueError('Positive execution budgets required')
    ids = [item.get('id') for item in items]
    if any(not isinstance(value, str) or not value.strip() for value in ids) or len(set(ids)) != len(ids):
        raise ValueError('Unique nonempty model IDs required')
    loads = [0.] * workers
    assignments = []
    for index, item in enumerate(items):
        seconds = item.get('budget_seconds', per_model_seconds)
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0:
            raise ValueError('Invalid per-model reservation')
        worker = index % workers
        loads[worker] += seconds
        assignments.append(dict(id=item['id'], worker=worker, budget_seconds=seconds))
    required = setup_seconds + max(loads)
    return dict(ready=total_seconds >= required, planned=len(items), workers=workers,
                required_seconds=required, available_seconds=total_seconds,
                setup_seconds=setup_seconds, assignments=assignments,
                limitation='A reservation bound, not an accuracy or completion guarantee. Per-model timeout/error remains explicit.')
