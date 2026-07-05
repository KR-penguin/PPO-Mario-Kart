# modes/game_loop.py
"""공통 game loop boilerplate.

각 모드 함수가 매 frame 시작에 호출:
  chrome = handle_frame_chrome(device, screen, clock)
  if chrome != "continue": return chrome

반환값:
  - "quit": 창 닫힘 또는 pause→quit → 모드 즉시 종료, main 도 종료
  - "menu": pause→quit to menu → 모드 종료, main 은 메뉴로 복귀
  - "continue": 정상 진행
"""
import pygame

from ui.menu import run_pause_menu


def handle_frame_chrome(device, screen, clock) -> str:
    """이벤트 펌프 + nav 갱신 + pause 메뉴 검사. 반환은 모드가 어떻게 끝낼지 시그널.

    반환값:
      - "continue": 평상시
      - "menu":     pause → 메인 메뉴로
      - "restart":  pause → 현재 모드 재시작 (caller 가 env.reset 등 처리)
      - "quit":     창 닫힘 또는 pause → quit
    """
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return "quit"

    device.update_nav_state()

    if device.is_pause_pressed():
        result = run_pause_menu(screen, clock, device)
        if result == "quit":
            return "quit"
        if result == "quit_to_menu":
            return "menu"
        if result == "restart":
            return "restart"
        # "resume" 은 그냥 continue 로
    return "continue"


def run_pre_game_flow(screen, clock, device, *, with_nickname: bool = False):  # noqa: PLR0911
    """진입 전 공통 flow: 맵 → 차 → (옵션) 닉네임.

    nickname 은 session.nickname 가 None 일 때만 입력 받음 — 게임 한 번 정하면
    process 종료까지 그대로 유지. 입력 완료 시 BGM 즉시 stop (메인 메뉴 BGM 끝).
    """
    from audio import bgm
    from game.session import session as _session
    bgm.play("Main Menu")   # 맵/차/닉네임 선택 화면 동안 — cross-fade
    """모든 게임 모드 진입 직전 공통 flow: 맵 선택 -> 차 선택 -> (선택) 닉네임 입력.

    어느 단계에서든 ESC/B 로 빠져나오면 ('menu', None) 반환 → 메인 메뉴 복귀.

    반환:
      ("menu", None)         — 어느 단계 취소
      ("quit", None)         — 창 닫힘
      ("continue", nickname) — 모두 통과. nickname 은 with_nickname=False 면 None.
    """
    from ui.map_select import run_map_select
    from ui.car_select import run_car_select
    from ui.nickname_input import run_nickname_input

    r = run_map_select(screen, clock, device)
    if r == "quit":
        return ("quit", None)
    if r == "cancelled":
        return ("menu", None)
    # r == "selected" -> 진행

    r = run_car_select(screen, clock, device)
    if r == "quit":
        return ("quit", None)
    if r == "cancelled":
        return ("menu", None)

    if with_nickname:
        # 이미 설정돼 있으면 재사용 — 게임 끝까지 같은 닉네임. 변경은 메인 메뉴의
        # "닉네임 설정" UI 에서.
        if _session.nickname is not None:
            return ("continue", _session.nickname)
        nickname = run_nickname_input(screen, clock, device, "닉네임 입력")
        if nickname is None:
            return ("menu", None)
        if not nickname.strip():
            nickname = "Player"
        _session.nickname = nickname
        bgm.stop()   # 닉네임 입력 끝 — 메뉴 BGM 즉시 정리, 이후 race phase 가 자체 cue 재생
        return ("continue", nickname)

    return ("continue", None)


class CountdownState:
    """3-2-1-Go! 카운트다운 상태 머신.

    solo / competition 가 매 frame 호출:
      cd.tick()                       # idx/frame 증가
      if cd.active: text = cd.text    # 카운트다운 보이는 frame
      else:        # 끝남 → step 시작

    schedule = [(text, duration_frames), ...]
    """
    def __init__(self, schedule):
        self.schedule = list(schedule)
        self.idx = 0
        self.frame = 0

    @property
    def active(self) -> bool:
        return self.idx < len(self.schedule)

    @property
    def text(self) -> str | None:
        return self.schedule[self.idx][0] if self.active else None

    def tick(self) -> None:
        """매 frame 호출 — duration 다 차면 다음 항목으로 넘어감."""
        if not self.active:
            return
        self.frame += 1
        _, duration = self.schedule[self.idx]
        if self.frame >= duration:
            self.idx += 1
            self.frame = 0

    def reset(self) -> None:
        self.idx = 0
        self.frame = 0


# 기본 카운트다운 schedule — 사용자가 mode 별로 override 가능.
COUNTDOWN_FAST = [("3", 30), ("2", 30), ("1", 30), ("Go!", 15)]   # solo 용 ~1.75초
COUNTDOWN_SLOW = [("3", 60), ("2", 60), ("1", 60), ("Go!", 30)]   # competition 용 3.5초


def show_loading(screen, msg: str = "로딩 중...") -> None:
    """공통 로딩 화면 — pre-race preload / asset 로드 동안 한 frame 표시."""
    import pygame
    from ui import fonts
    from config.ui import WIDTH, HEIGHT
    screen.fill((40, 0, 0))
    font = fonts.body(36)
    surf = font.render(msg, True, (255, 215, 60))
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
    pygame.display.flip()


def preload_race_audio(track_name: str) -> None:
    """솔로/경쟁 진입 직전 호출 — 게임 중 디스크 I/O 로 인한 hitch 제거.

    트랙 BGM (기본 + Final Lap) + Finish Race + 모든 race SFX 를 Sound 객체로
    미리 cache. 게임 중 첫 play 시 mp3 디코드 안 일어남.
    """
    from audio import bgm, sfx
    for name in (track_name, f"{track_name} (Final Lap)", "Finish Race"):
        bgm.preload(name)
    for name in ("Starting Grid", "Countdown", "Final Lap!", "AccelRing"):
        sfx.preload(name)


# ============================================================
# 로딩 화면 + 오디오 preload
# ============================================================
def show_loading(screen, message: str = "로딩 중...") -> None:
    """단일 frame 로딩 화면. 흰 배경 + 어두운 글자.
    호출 직후 pygame.display.flip — 메인 루프 차단 동안 사용자 시각 피드백.
    """
    import pygame
    from ui import fonts
    screen.fill((255, 255, 255))
    font = fonts.body(36)
    surf = font.render(message, True, (40, 40, 40))
    rect = surf.get_rect(center=(screen.get_width() // 2, screen.get_height() // 2))
    screen.blit(surf, rect)
    pygame.display.flip()


# 게임 중 호출되는 BGM/SFX 목록. 진입 시 미리 디스크 → Sound 객체 로드 → cache.
# 이후 play() 호출 시 cache hit → mp3 디코드/메모리 할당 없이 즉시 채널 잡음.
_RACE_SFX_NAMES = ("Starting Grid", "Countdown", "Final Lap!", "AccelRing")


def preload_race_audio(track_name: str, player_character: str | None = None) -> None:
    """솔로/경쟁 진입 시 호출 — 트랙 BGM 2종 + 공통 SFX 4종 + 플레이어 캐릭터 voice cue cache.
    Finish Race BGM 도 함께 (경기 종료 직후 hitch 없게).
    """
    from audio import bgm, sfx
    bgm.preload(track_name)
    bgm.preload(f"{track_name} (Final Lap)")
    bgm.preload("Finish Race")
    for name in _RACE_SFX_NAMES:
        sfx.preload(name)
    if player_character:
        sfx.preload_character(player_character.lower())


# ============================================================
# Race phase 상태 머신 — Starting Grid SFX → Countdown → Race
# ============================================================
class RacePhases:
    """경기 시작 전 phase 관리.

    Phase 진행:
      PRE_GRID     : Starting Grid SFX 재생 중. 끝나면 COUNTDOWN.
      COUNTDOWN    : 3-2-1-Go (시작 시 Countdown SFX 한 번). 끝나면 RACE.
      RACE         : env.step 진행. 사용자가 인게임 BGM 재생.
      FINAL_LAP_FX : 마지막 lap 진입 — bgm.stop + Final Lap! SFX 재생 중.
                     SFX 끝나면 final lap BGM 재생 + RACE 로 복귀.
      FINISHED     : 마지막 lap 통과 — bgm.stop + Finish Race SFX. 결과 화면 호출자가.
    """
    PRE_GRID = "pre_grid"
    COUNTDOWN = "countdown"
    RACE = "race"
    FINAL_LAP_FX = "final_lap_fx"
    FINISHED = "finished"


class RaceState:
    """RacePhases 상태 추적 + 각 phase 의 frame 카운트.

    호출자가 매 frame begin_frame() 호출하면 자동으로 phase 전이.
    """
    def __init__(self, countdown_schedule):
        from audio import sfx
        self.phase = RacePhases.PRE_GRID
        self.countdown = CountdownState(countdown_schedule)
        # SFX 길이 (초) → frame 으로 변환. 누락 SFX 는 reasonable default.
        self._pre_grid_frames = max(1, int((sfx.get_length("Starting Grid") or 2.0) * 60))
        self._final_lap_sfx_frames = max(1, int((sfx.get_length("Final Lap!") or 1.5) * 60))
        self._pre_grid_counter = self._pre_grid_frames
        self._final_lap_counter = 0
        self._countdown_sfx_played = False
        self._final_lap_bgm_target = None

    # -------- PRE_GRID --------
    def start_pre_grid(self):
        """phase 진입 — Starting Grid SFX 재생."""
        from audio import sfx, bgm
        bgm.stop()
        sfx.play("Starting Grid")
        self.phase = RacePhases.PRE_GRID
        self._pre_grid_counter = self._pre_grid_frames

    def tick_pre_grid(self) -> bool:
        """PRE_GRID 진행 한 frame. True 면 phase 끝나서 COUNTDOWN 으로 전이됨."""
        self._pre_grid_counter -= 1
        if self._pre_grid_counter <= 0:
            self.phase = RacePhases.COUNTDOWN
            self._countdown_sfx_played = False
            return True
        return False

    # -------- COUNTDOWN --------
    @property
    def countdown_active(self) -> bool:
        return self.phase == RacePhases.COUNTDOWN and self.countdown.active

    def tick_countdown(self) -> bool:
        """COUNTDOWN 한 frame. True 면 끝나서 RACE 진입."""
        from audio import sfx
        if not self._countdown_sfx_played:
            sfx.play("Countdown")
            self._countdown_sfx_played = True
        self.countdown.tick()
        if not self.countdown.active:
            self.phase = RacePhases.RACE
            return True
        return False

    # -------- FINAL LAP transition --------
    def enter_final_lap(self, final_bgm_name: str | None = None):
        """마지막 lap 진입 시 호출. 기존 BGM 끄고 Final Lap! SFX 재생.

        SFX 끝나면 phase 만 RACE 로 전환 — BGM 재생은 호출자(main loop)가
        lap 기준으로 결정 (final lap 이면 final BGM, 아니면 기본). RaceState 가
        직접 bgm.play 하면 다음 frame 의 RACE 분기가 기본 BGM 으로 덮어써서
        cross-fade 가 동시 재생처럼 들리는 문제 회피.

        final_bgm_name 인자는 backward-compat 으로 받지만 사용 X.
        """
        from audio import sfx, bgm
        bgm.stop()
        sfx.play("Final Lap!")
        self.phase = RacePhases.FINAL_LAP_FX
        self._final_lap_counter = self._final_lap_sfx_frames
        self._final_lap_bgm_target = None   # 호출자가 직접 결정

    def tick_final_lap_fx(self) -> bool:
        """FINAL_LAP_FX 한 frame. True 면 SFX 끝나서 RACE 로 복귀.
        BGM 재생은 호출자의 RACE 분기가 lap_count 기준으로 처리.
        """
        self._final_lap_counter -= 1
        if self._final_lap_counter <= 0:
            self.phase = RacePhases.RACE
            return True
        return False

    # -------- FINISHED --------
    def enter_finished(self):
        """경기 끝 — Finish Race BGM 한 번 재생 (loop X).

        assets/bgms/Finish Race.mp3 — SFX 채널이 아니라 BGM 채널로 재생해야
        다음 화면의 bgm.play("Title Screen") 가 cross-fade 로 깔끔히 교체됨.
        SFX 로 재생하면 별도 채널이라 메뉴 BGM 과 동시에 들림.
        """
        from audio import bgm
        bgm.play("Finish Race", loops=0)   # BGM 채널 + 한 번만
        self.phase = RacePhases.FINISHED


class RumbleCooldown:
    """벽 충돌 진동 cooldown — 매 frame state 추적."""
    def __init__(self, frames: int = 30):
        self.max_cooldown = frames
        self.remaining = 0

    def trigger_if_collided(self, info: dict, device):
        if info.get("collided") and self.remaining == 0:
            device.rumble()
            self.remaining = self.max_cooldown
        self.remaining = max(0, self.remaining - 1)
