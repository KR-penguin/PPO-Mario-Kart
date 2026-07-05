# tests/test_character_sfx.py
"""캐릭터 voice cue (positive/negative random) + busy-skip 검증."""
import os
import pytest
import pygame


@pytest.fixture
def _audio():
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    if not pygame.mixer.get_init():
        pygame.mixer.init()
    yield
    pygame.mixer.stop()


@pytest.fixture
def tmp_sfx_dir(tmp_path, monkeypatch):
    """임시 캐릭터 sfx 디렉토리. audio.sfx module 의 CHARACTER_SFX_DIR 변경."""
    import sys
    sfx_root = tmp_path / "sfx"
    char = sfx_root / "test_char"
    (char / "positive").mkdir(parents=True)
    (char / "negative").mkdir(parents=True)
    import wave, struct
    def _silent_wav(path):
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(22050)
            w.writeframes(struct.pack("<h", 0) * 100)
    for i in range(3):
        _silent_wav(char / "positive" / f"p{i}.wav")
        _silent_wav(char / "negative" / f"n{i}.wav")
    # audio/__init__.py 의 `from audio.sfx import sfx` 가 audio.sfx 를 instance 로
    # shadow → attr 접근이 instance 로 감. sys.modules 의 module 객체 직접 patch.
    import audio.sfx as _ensure_imported   # noqa: F401  (sys.modules 등록 보장)
    sfx_mod = sys.modules['audio.sfx']
    monkeypatch.setattr(sfx_mod, "CHARACTER_SFX_DIR", str(sfx_root))
    return sfx_root


def test_play_character_returns_true_with_files(_audio, tmp_sfx_dir):
    from audio.sfx import SfxPlayer
    p = SfxPlayer()
    assert p.play_character("test_char", "positive") is True


def test_play_character_returns_false_missing_dir(_audio):
    from audio.sfx import SfxPlayer
    p = SfxPlayer()
    assert p.play_character("__does_not_exist__", "positive") is False


def test_busy_skip_blocks_second_call(_audio, tmp_sfx_dir):
    """채널 busy 면 다음 호출 False (앞 cue 끝나기 전 skip)."""
    from audio.sfx import SfxPlayer
    p = SfxPlayer()
    assert p.play_character("test_char", "positive") is True

    class _BusyChan:
        def get_busy(self): return True
        def play(self, *a, **k): pass
    p._character_channel = _BusyChan()
    assert p.play_character("test_char", "negative") is False


def test_random_choice_uses_multiple_files(_audio, tmp_sfx_dir):
    """3개 파일에서 random — 30번 호출하면 최소 2개 이상 사용."""
    from audio.sfx import SfxPlayer
    p = SfxPlayer()

    class _FreeChan:
        def __init__(self): self.played = []
        def get_busy(self): return False
        def play(self, sound): self.played.append(id(sound))
    free = _FreeChan()
    p._character_channel = free
    for _ in range(30):
        p.play_character("test_char", "positive")
    assert len(set(free.played)) >= 2


def test_preload_character_loads_all_files(_audio, tmp_sfx_dir):
    from audio.sfx import SfxPlayer
    p = SfxPlayer()
    p.preload_character("test_char")
    keys = [k for k in p._cache.keys() if k.startswith("test_char/")]
    assert len(keys) == 6   # positive 3 + negative 3
