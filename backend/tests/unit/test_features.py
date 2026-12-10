"""Unit-тесты расчёта признаков — основа бизнес-логики прогноза."""
import pytest

from app.ml.features import FEATURE_NAMES, WeeklyRecord, compute_features, to_vector


def w(week, **kw):
    return WeeklyRecord(week=week, **kw)


def test_no_data_returns_none():
    assert compute_features([]) is None


def test_basic_aggregates():
    f = compute_features([w(1, clicks=10, active_days=2, forum_clicks=4), w(2, clicks=30, active_days=4, quiz_clicks=6)])
    assert f["avg_clicks"] == 20
    assert f["active_days_ratio"] == pytest.approx(6 / 14)
    assert f["forum_per_week"] == 2 and f["quiz_per_week"] == 3
    assert f["weeks_observed"] == 2


def test_scores_and_assignments():
    f = compute_features([w(1, submitted=1, late=1, score=60), w(2, submitted=1, score=80), w(3, missed=1)])
    assert f["avg_score"] == 70 and f["n_scored"] == 2
    assert f["late_ratio"] == 0.5
    assert f["missed_count"] == 1


def test_no_scores_gives_zero_not_none():
    f = compute_features([w(1, clicks=5)])
    assert f["avg_score"] == 0 and f["n_scored"] == 0


def test_trend_negative_when_activity_drops():
    recs = [w(i, clicks=c) for i, c in enumerate([80, 80, 80, 10, 5, 0], start=1)]
    assert compute_features(recs)["activity_trend"] < -0.8


def test_trend_zero_for_short_history():
    assert compute_features([w(1, clicks=80), w(2, clicks=0)])["activity_trend"] == 0


def test_days_since_last_counts_idle_weeks():
    recs = [w(1, clicks=50, active_days=4), w(2, clicks=1), w(3, clicks=0)]
    assert compute_features(recs)["days_since_last"] == 14


def test_upto_week_ignores_future():
    recs = [w(1, clicks=10), w(2, clicks=20), w(3, clicks=900)]
    assert compute_features(recs, upto_week=2)["avg_clicks"] == 15


def test_unsorted_input_and_dicts():
    recs = [{"week": 2, "clicks": 20}, {"week": 1, "clicks": 10}]
    assert compute_features(recs)["avg_clicks"] == 15


def test_vector_order_matches_contract():
    f = compute_features([w(1, clicks=10)])
    v = to_vector(f)
    assert len(v) == len(FEATURE_NAMES)
    assert v[FEATURE_NAMES.index("avg_clicks")] == 10
