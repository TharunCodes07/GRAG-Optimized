import pytest

from scripts.report_capsule_generation_ablation import latency_summary


def test_combined_latency_percentiles_use_paired_query_sums():
    # Anticorrelated components: adding their p95 values would nearly double
    # the true combined latency, despite every query taking exactly 101 ms.
    records = [dict(query_ms=1., fixed_planner_ms=100.),
               dict(query_ms=100., fixed_planner_ms=1.)]
    result = latency_summary(records)
    assert result['n_observations'] == 2
    assert result['planning_plus_retrieval'] == dict(mean_ms=101., p50_ms=101., p95_ms=101.)
    assert result['retrieval']['p95_ms'] + result['planning']['p95_ms'] > 190.
    assert records[0]['query_ms'] == 1.


def test_latency_report_rejects_missing_or_invalid_measurements():
    with pytest.raises(ValueError):
        latency_summary([])
    for value in (-1., float('nan'), float('inf')):
        with pytest.raises(ValueError):
            latency_summary([dict(query_ms=value, fixed_planner_ms=1.)])
