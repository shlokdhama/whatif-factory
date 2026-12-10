import pytest

from pipeline import api_fallback
from pipeline.core import load_config


class Ctx:
    def __init__(self, tmp_path, budget=1.0):
        self.cfg = load_config()
        self.cfg["paths"] = {**self.cfg["paths"], "runs": str(tmp_path)}
        self.cfg["api_fallback"] = {**self.cfg["api_fallback"], "budget_usd": budget}
        self.date = "2026-12-10"


def test_ledger_and_budget_refusal(tmp_path, monkeypatch):
    ctx = Ctx(tmp_path, budget=1.0)
    monkeypatch.setattr(api_fallback, "ROOT", tmp_path.parent)
    monkeypatch.setattr(api_fallback, "ledger_path", lambda c: tmp_path / "api_spend.json")
    assert api_fallback.total_spend(ctx) == 0
    api_fallback.record_spend(ctx, {"cost_usd": 0.6})
    api_fallback.record_spend(ctx, {"cost_usd": 0.5})
    assert api_fallback.total_spend(ctx) == pytest.approx(1.1)
    with pytest.raises(api_fallback.BudgetExceeded):
        api_fallback.call(ctx, "script", "opus", "sys", "prompt", {"type": "object"})
