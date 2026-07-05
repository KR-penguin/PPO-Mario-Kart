# tests/test_bgm.py
"""BGM cross-fade + scene 호출 + SFX 검색 경로."""
import os
import pytest
import pygame


@pytest.fixture
def _audio():
    """mixer 초기화 (dummy driver)."""
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    if not pygame.mixer.get_init():
        pygame.mixer.init()
    yield
    pygame.mixer.stop()


def test_bgm_play_same_track_noop(_audio, monkeypatch, tmp_path):
    """같은 트랙 다시 play 호출 시 새 채널 잡지 않음."""
    from audio.bgm import BgmPlayer
    # 임시 mp3 가 없어도 sound load 시도 → _load 실패 + stop. 그래도 noop 검증 가능.
    p = BgmPlayer()
    # _find_file 가 None 반환하면 stop → _current = None. 같은 트랙 noop X.
    # 그래서 진짜 noop 검증은 실제 BGM 가 있어야. assets/bgms 의 한 트랙 사용:
    from audio.bgm import BGMS_DIR
    candidates = [f for f in os.listdir(BGMS_DIR) if f.endswith(".mp3")]
    if not candidates:
        pytest.skip("assets/bgms 가 비어 있음")
    name = os.path.splitext(candidates[0])[0]
    p.play(name, fade_ms=0)
    first_chan = p._channel
    p.play(name, fade_ms=0)   # 같은 트랙 — noop
    assert p._channel is first_chan


def test_bgm_play_different_track_cross_fade(_audio):
    """다른 트랙 호출 시 새 채널로 전환."""
    from audio.bgm import BgmPlayer, BGMS_DIR
    candidates = [os.path.splitext(f)[0] for f in os.listdir(BGMS_DIR)
                  if f.endswith(".mp3")]
    if len(candidates) < 2:
        pytest.skip("BGM 2개 이상 필요")
    p = BgmPlayer()
    p.play(candidates[0], fade_ms=0)
    chan_a = p._channel
    p.play(candidates[1], fade_ms=0)
    assert p._channel is not chan_a   # 새 채널 잡음
    assert p._current == candidates[1]


def test_bgm_missing_file_does_not_crash(_audio, monkeypatch):
    from audio.bgm import BgmPlayer
    p = BgmPlayer()
    p.play("__definitely_not_a_real_bgm_name__", fade_ms=0)
    assert p._current is None   # stop 이후 None


def test_sfx_searches_both_dirs():
    """assets/sfx 와 assets/sfxs 둘 다 검색 가능."""
    from audio.sfx import SFX_DIRS
    assert os.path.join("assets", "sfx") in SFX_DIRS
    assert os.path.join("assets", "sfxs") in SFX_DIRS
