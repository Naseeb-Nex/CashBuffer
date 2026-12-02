import importlib.util
from datetime import date
from pathlib import Path

spec = importlib.util.spec_from_file_location("seed", Path(__file__).resolve().parent.parent / "scripts" / "seed_demo_transactions.py")
seed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(seed)


def test_refuses_non_scratch_names():
    assert not seed.is_scratch("cashbuffer") and not seed.is_scratch("tududi") and not seed.is_scratch("postgres")
    assert seed.is_scratch("cb_demo") and seed.is_scratch("my_scratch_db") and seed.is_scratch("test_x")


def test_build_is_deterministic_and_realistic():
    a = seed.build(date(2026, 12, 2), 6)
    assert a == seed.build(date(2026, 12, 2), 6)
    assert min(r[0] for r in a) == date(2026, 7, 1) and max(r[0] for r in a) <= date(2026, 12, 2)
    assert any(r[2] for r in a) and any(not r[2] for r in a) and any(r[4] is None for r in a)
    assert sum(1 for r in a if r[3] == "NETFLIX.COM MUMBAI") == 5  # Jul..Nov; Dec 5 is after end
