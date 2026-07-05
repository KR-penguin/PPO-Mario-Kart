# audio/bgm.py
"""BGM 플레이어 — Channel 기반 cross-fade.

매핑 규약: assets/bgms/<name>.{mp3,ogg,wav}

호출 패턴:
  bgm.play("Title Screen")            # 메인 메뉴
  bgm.play("Main Menu")               # 맵/차 선택
  bgm.play("Ranking")                 # 랭킹
  bgm.play("Rainbow Road")            # 인게임
  bgm.play("Rainbow Road (Final Lap)")# 마지막 lap
  bgm.stop()                          # 모드 종료

같은 트랙 으로 재호출 시 noop (이미 재생 중).
새 트랙 호출 시 이전 채널 fadeout + 새 채널 fade-in (cross-fade).

mixer.music API 와 다르게 Sound + Channel 사용 — 두 채널 동시 재생 가능해야
cross-fade 자연. 대신 Sound 객체가 mp3 전체를 메모리에 압축 해제 (대략
50MB/mp3) → cache 로 한 번만 load.
"""
import os
import pygame


BGMS_DIR = os.path.join("assets", "bgms")
EXTENSIONS = (".mp3", ".ogg", ".wav")
DEFAULT_FADE_MS = 800


class BgmPlayer:
    def __init__(self):
        self._mixer_inited = False
        self._mixer_failed = False
        self._sound_cache: dict = {}     # name → Sound | None (negative cache)
        self._channel = None             # 현재 재생 채널
        self._current: str | None = None
        self._volume = 0.6

    def _ensure_init(self) -> bool:
        if self._mixer_inited:
            return True
        if self._mixer_failed:
            return False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            # 여유 채널 확보 — find_channel(force=True) 가 8 채널 안에서 잡음
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            self._mixer_inited = True
            return True
        except pygame.error as e:
            print(f"[bgm] mixer init 실패: {e}")
            self._mixer_failed = True
            return False

    def _find_file(self, name: str) -> str | None:
        for ext in EXTENSIONS:
            p = os.path.join(BGMS_DIR, name + ext)
            if os.path.isfile(p):
                return p
        return None

    def _load(self, name: str):
        if name in self._sound_cache:
            return self._sound_cache[name]
        path = self._find_file(name)
        if path is None:
            self._sound_cache[name] = None
            return None
        try:
            sound = pygame.mixer.Sound(path)
            self._sound_cache[name] = sound
            return sound
        except pygame.error as e:
            print(f"[bgm] '{path}' 로드 실패: {e}")
            self._sound_cache[name] = None
            return None

    def preload(self, name: str) -> bool:
        """디스크에서 미리 Sound 로드 → cache. 게임 중 첫 play 시 hitch 제거.
        성공 시 True. (mixer 미초기화/파일 없음 등 False.)"""
        if not self._ensure_init():
            return False
        return self._load(name) is not None

    def play(self, name: str, fade_ms: int = DEFAULT_FADE_MS,
             loops: int = -1) -> None:
        """name 의 BGM 을 재생 (default 무한 loop). 이전 트랙은 fade-out, 새 트랙은 fade-in.

        loops=0 면 한 번만 재생 (예: Finish Race 같은 jingle). 끝나면 채널 자연 해제 →
        다음 bgm.play 의 cross-fade 가 깔끔.
        """
        # 같은 트랙 이미 재생 중이면 noop
        if self._current == name and self._channel is not None and self._channel.get_busy():
            return
        if not self._ensure_init():
            return
        sound = self._load(name)
        if sound is None:
            print(f"[bgm] '{name}' 없음 — 정지")
            self.stop(fade_ms)
            return
        # 이전 채널 fade out (비동기 — 새 채널과 동시에 재생되어 cross-fade)
        if self._channel is not None and self._channel.get_busy():
            try:
                self._channel.fadeout(fade_ms)
            except pygame.error:
                pass
        # 새 채널 + fade in
        try:
            new_chan = pygame.mixer.find_channel(force=True)
            new_chan.set_volume(self._volume)
            new_chan.play(sound, loops=loops, fade_ms=fade_ms)
            self._channel = new_chan
            self._current = name
            print(f"[bgm] play '{name}' (fade {fade_ms}ms, loops={loops})")
        except pygame.error as e:
            print(f"[bgm] 재생 실패 '{name}': {e}")

    def stop(self, fade_ms: int = 300) -> None:
        if self._channel is not None:
            try:
                self._channel.fadeout(fade_ms)
            except pygame.error:
                pass
        self._current = None
        # 채널 참조는 유지 — fadeout 끝까지 그 채널이 살아 있음

    def set_volume(self, v: float) -> None:
        self._volume = max(0.0, min(1.0, float(v)))
        if self._channel is not None:
            try:
                self._channel.set_volume(self._volume)
            except pygame.error:
                pass


# 글로벌 인스턴스
bgm = BgmPlayer()
