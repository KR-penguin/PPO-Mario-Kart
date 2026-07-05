# tests/test_training_config.py
"""Phase 8-H: N_ENVS 자동 산정 검증.

학습 자체는 무거워서 (1M timestep) 단위 테스트 X — 산정 함수만 격리 검증.
"""
import os
import importlib
import pytest


@pytest.fixture
def clean_env(monkeypatch):
    """RACING_N_ENVS 환경변수 제거."""
    monkeypatch.delenv("RACING_N_ENVS", raising=False)
    yield


def _reload_training():
    """training 모듈 재로드 — N_ENVS 가 import 시점에 계산되므로."""
    import config.training as t
    importlib.reload(t)
    return t


def test_n_envs_within_bounds(clean_env, monkeypatch):
    """기본 산정: 4 <= N_ENVS <= 16."""
    t = _reload_training()
    assert 4 <= t.N_ENVS <= 16


def test_n_envs_override_via_env_var(monkeypatch):
    monkeypatch.setenv("RACING_N_ENVS", "8")
    t = _reload_training()
    assert t.N_ENVS == 8


def test_n_envs_override_clamped(monkeypatch):
    """64 이상은 클램프, 1 이상 보장."""
    monkeypatch.setenv("RACING_N_ENVS", "9999")
    t = _reload_training()
    assert t.N_ENVS == 64

    monkeypatch.setenv("RACING_N_ENVS", "0")
    t = _reload_training()
    assert t.N_ENVS == 1


def test_n_envs_override_invalid_falls_back(monkeypatch):
    """파싱 실패 시 자동 산정."""
    monkeypatch.setenv("RACING_N_ENVS", "abc")
    t = _reload_training()
    assert 4 <= t.N_ENVS <= 16


def test_auto_n_envs_function_scales_with_cpu(monkeypatch, clean_env):
    """cpu_count 가 작으면 4 하한, 크면 16 상한."""
    monkeypatch.setattr(os, "cpu_count", lambda: 2)
    t = _reload_training()
    assert t._auto_n_envs() == 4   # 2//2=1 → max(4, 1)=4

    monkeypatch.setattr(os, "cpu_count", lambda: 32)
    assert t._auto_n_envs() == 16   # 32//2=16 → min(16, 16)=16

    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    assert t._auto_n_envs() == 4    # 8//2=4 → max(4, 4)=4
