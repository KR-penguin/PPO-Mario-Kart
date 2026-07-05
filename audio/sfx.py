# audio/sfx.py
"""짧은 효과음 (Sound Effect) 플레이어.

assets/sfxs/<name>.{mp3,ogg,wav} 자동 검색 + 캐시.
워프 같은 이벤트 발생 시 sfx.play("AccelRing") 호출.

BGM 과 달리 무한 loop X — fire-and-forget.
mixer 초기화는 lazy + guard (헤드리스 학습 환경 안전).
"""
import os
import random
import pygame


SFX_DIRS = [os.path.join("assets", "sfx"), os.path.join("assets", "sfxs")]
EXTENSIONS = (".mp3", ".ogg", ".wav")

# 캐릭터 음성 cue: assets/sfx/<character>/<mood>/*.{mp3,wav,ogg}
# 한 캐릭터 채널만 reserved — 동시 재생 차단 (busy → skip).
CHARACTER_SFX_DIR = os.path.join("assets", "sfx")


class SfxPlayer:
    def __init__(self):
        self._mixer_inited = False
        self._mixer_failed = False
        self._cache: dict = {}   # name → pygame.mixer.Sound
        self._volume = 0.7
        self._character_channel = None   # 캐릭터 voice cue 전용 채널
        # 캐릭터 폴더 파일 목록 cache: (character, mood) → [filename, ...]
        self._character_file_list: dict = {}

    def _ensure_init(self) -> bool:
        if self._mixer_inited:
            return True
        if self._mixer_failed:
            return False
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._mixer_inited = True
            return True
        except pygame.error as e:
            print(f"[sfx] mixer init 실패 — 효과음 비활성: {e}")
            self._mixer_failed = True
            return False

    def _find_file(self, name: str) -> str | None:
        for d in SFX_DIRS:
            for ext in EXTENSIONS:
                path = os.path.join(d, name + ext)
                if os.path.isfile(path):
                    return path
        return None

    def _load(self, name: str):
        if name in self._cache:
            return self._cache[name]
        path = self._find_file(name)
        if path is None:
            print(f"[sfx] '{name}' 효과음 없음")
            self._cache[name] = None   # negative-cache → 같은 이름 재호출 시 빠른 noop
            return None
        try:
            sound = pygame.mixer.Sound(path)
            sound.set_volume(self._volume)
            self._cache[name] = sound
            return sound
        except pygame.error as e:
            print(f"[sfx] 로드 실패 {path}: {e}")
            self._cache[name] = None
            return None

    def preload(self, name: str) -> bool:
        """디스크에서 미리 Sound 로드 → cache. 게임 중 첫 play 시 hitch 제거."""
        if not self._ensure_init():
            return False
        return self._load(name) is not None

    def play(self, name: str) -> None:
        if not self._ensure_init():
            return
        sound = self._load(name)
        if sound is None:
            return
        try:
            sound.play()
        except pygame.error as e:
            print(f"[sfx] 재생 실패 {name}: {e}")

    # ---------- 캐릭터 voice cue ----------
    def _list_character_files(self, character: str, mood: str) -> list:
        key = (character, mood)
        if key in self._character_file_list:
            return self._character_file_list[key]
        d = os.path.join(CHARACTER_SFX_DIR, character, mood)
        files = []
        if os.path.isdir(d):
            files = [f for f in os.listdir(d)
                     if f.lower().endswith(EXTENSIONS)]
        self._character_file_list[key] = files
        return files

    def _load_character_sound(self, character: str, mood: str, filename: str):
        cache_key = f"{character}/{mood}/{filename}"
        if cache_key in self._cache:
            return self._cache[cache_key]
        path = os.path.join(CHARACTER_SFX_DIR, character, mood, filename)
        try:
            sound = pygame.mixer.Sound(path)
            sound.set_volume(self._volume)
            self._cache[cache_key] = sound
            return sound
        except pygame.error as e:
            print(f"[sfx] '{path}' 로드 실패: {e}")
            self._cache[cache_key] = None
            return None

    def play_character(self, character: str, mood: str) -> bool:
        """assets/sfx/<character>/<mood>/ 안 random 1개 sfx 재생.

        - 같은 캐릭터 채널이 이미 재생 중이면 skip (False 반환) → 연속 cue 막음.
        - 폴더/파일 없으면 noop (False).
        - 정상 재생 시 True.
        """
        if not self._ensure_init():
            return False
        if self._character_channel is None:
            try:
                self._character_channel = pygame.mixer.find_channel(force=True)
            except pygame.error:
                return False
        if self._character_channel.get_busy():
            return False   # 앞 cue 끝나기 전 — skip
        files = self._list_character_files(character, mood)
        if not files:
            return False
        chosen = random.choice(files)
        sound = self._load_character_sound(character, mood, chosen)
        if sound is None:
            return False
        try:
            self._character_channel.play(sound)
            return True
        except pygame.error:
            return False

    def preload_character(self, character: str) -> None:
        """캐릭터 의 positive + negative 폴더 모든 sfx cache (게임 진입 시)."""
        if not self._ensure_init():
            return
        for mood in ("positive", "negative"):
            for fn in self._list_character_files(character, mood):
                self._load_character_sound(character, mood, fn)

    # ---------- 일반 SFX ----------
    def get_length(self, name: str) -> float | None:
        """SFX 파일 길이 (초). 없으면 None.
        race phase 가 SFX 끝나기를 기다릴 때 frame 카운트 변환에 사용.
        """
        if not self._ensure_init():
            return None
        sound = self._load(name)
        if sound is None:
            return None
        try:
            return float(sound.get_length())
        except pygame.error:
            return None


sfx = SfxPlayer()
