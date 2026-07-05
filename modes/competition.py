# modes/competition.py
"""경쟁 모드 — 사용자 1 + 같은 난이도 AI 2 (총 3명).

AI 난이도는 session.difficulty (0/1/2) 가 결정:
  - 0 → easy slot
  - 1 → medium slot
  - 2 → hard slot
AI 2명 모두 같은 slot 의 model + vec_normalize stats 공유.
stochastic policy (deterministic=False) 라 sampling 분산으로 서로 다른 궤적.

사용자가 이기면 session.bump_difficulty() 호출 (다음 race 가 한 단계 위 AI).
사용자가 지면 그대로 — 같은 난이도 재도전. UI 에 difficulty 표시 X (내부 변수).

순위 UI (LiveRanking / RankTable) 는 6인전 때 만든 그대로 — 3명도 표시.

런타임 정책:
  - deterministic / stochastic 만 슬롯별로 (현재 모두 stochastic).
  - 학습된 정책 그대로 사용 — 추가 보정/오버라이드 없음.
"""
import random
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
import pygame

from config.ui import WIDTH, HEIGHT
from config.game import AI_RACE_TIMEOUT_FRAMES, LAPS_TO_WIN
from config.physics import MAX_SPEED
from config.training import AI_SLOT_RUNTIME, COMPETITION_AI_SPEED_CAP
from game import RacingEnv
from game.session import session, MAX_DIFFICULTY, CAR_OPTIONS, COLOR_TO_CHARACTER_NAME
from audio import bgm, sfx
from config.game import LAPS_TO_WIN
from modes.ai_loader import load_slot, is_slot_available
from modes.game_loop import (
    handle_frame_chrome, RumbleCooldown, run_pre_game_flow,
    COUNTDOWN_SLOW, RaceState, RacePhases,
    preload_race_audio,
)
from rendering import Celebration
from ui import fonts


# difficulty 인덱스 → AI slot 이름
DIFFICULTY_TO_SLOT = ["easy", "medium", "hard"]

# 경쟁 한 race 의 AI 수. 사용자 1 + AI N = (N+1) 인전.
NUM_AI_OPPONENTS = 2

# AI 차 색 default (플레이어가 같은 색 고르면 다른 색으로 회피)
AI_DEFAULT_COLOR = (255, 220, 30)   # 노란색


@dataclass
class Racer:
    """경주 참가자."""
    name: str
    env: "RacingEnv"
    color: tuple
    is_player: bool
    model: object = None
    normalize: Optional[Callable] = None
    slot: str = "player"
    finished_frame: Optional[int] = None
    last_lap: int = 0
    deterministic: bool = False


# -------- 유틸 --------
def _ai_colors(player_color: tuple, n: int) -> list:
    """플레이어 색 제외 후 n 개 색을 무작위 (중복 X) 로 추출.
    pool 이 n 보다 작으면 부족분은 cycle 로 채움.
    """
    pc = tuple(player_color)
    pool = [tuple(c) for c, _ in CAR_OPTIONS if tuple(c) != pc]
    if not pool:
        return [AI_DEFAULT_COLOR] * n
    if n <= len(pool):
        return random.sample(pool, n)
    picks = random.sample(pool, len(pool))
    return [picks[i % len(picks)] for i in range(n)]


def _slot_display_name(slot: str, idx: int | None = None) -> str:
    """슬롯 이름 raw label. AI 표시명은 색→캐릭터 매핑 (_character_label) 우선."""
    base = {"easy": "EASY", "medium": "MEDIUM", "hard": "HARD"}.get(slot, slot.upper())
    return base if idx is None else f"{base} {idx}"


# 색→캐릭터 한글 이름 매핑 (LiveRanking / RankTable 표시용).
_COLOR_TO_KOREAN_NAME = {color: name for color, name in CAR_OPTIONS}


def _character_label(color: tuple) -> str:
    """AI 차 색을 한글 캐릭터 이름으로. 매핑 없으면 영문 fallback 또는 색 RGB."""
    return _COLOR_TO_KOREAN_NAME.get(tuple(color),
                                     COLOR_TO_CHARACTER_NAME.get(tuple(color), "AI"))


def _stagger_spawn(racers):
    """차들을 출발선 y 방향으로 살짝 분산."""
    n = len(racers)
    for i, r in enumerate(racers):
        offset = (i - (n - 1) / 2.0) * 40.0
        new_y = r.env.car.y + offset
        if not r.env.track.is_off_track(r.env.car.x, new_y):
            r.env.car.y = new_y
            r.env.car.prev_y = new_y


def _draw_loading(screen, font, msg):
    screen.fill((40, 0, 0))
    surf = font.render(msg, True, (255, 215, 60))
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
    pygame.display.flip()


# -------- 순위 payload --------
def _build_ranking_payload(racers):
    """LiveRanking 용 list. 완주 순 + 미완 progress 순."""
    finished = sorted([r for r in racers if r.finished_frame is not None],
                      key=lambda r: r.finished_frame)
    unfinished = sorted([r for r in racers if r.finished_frame is None],
                        key=lambda r: -r.env.track_progress())
    ordered = finished + unfinished
    out = []
    for rank, r in enumerate(ordered, start=1):
        out.append({
            "rank": rank, "name": r.name, "color": r.color,
            "lap": r.last_lap, "is_player": r.is_player,
            "finished": r.finished_frame is not None,
            "progress": r.env.track_progress(),
        })
    return out


def _build_rank_table_payload(racers, player_rank):
    """RankTable (전체 화면) payload."""
    finished = sorted([r for r in racers if r.finished_frame is not None],
                      key=lambda r: r.finished_frame)
    unfinished = sorted([r for r in racers if r.finished_frame is None],
                        key=lambda r: -r.env.track_progress())
    ordered = finished + unfinished
    rows = []
    for rank, r in enumerate(ordered, start=1):
        rows.append({
            "rank": rank, "name": r.name, "color": r.color,
            "is_player": r.is_player,
            "finished": r.finished_frame is not None,
            "finished_frame": r.finished_frame,
            "lap": r.last_lap,
        })
    return {"player_rank": player_rank, "rows": rows}


def _compute_player_rank(racers, player):
    finished = sorted([r for r in racers if r.finished_frame is not None],
                      key=lambda r: r.finished_frame)
    if player.finished_frame is not None:
        return next(i + 1 for i, r in enumerate(finished) if r.is_player)
    unfinished = sorted([r for r in racers if r.finished_frame is None],
                        key=lambda r: -r.env.track_progress())
    base = len(finished)
    return base + next(i + 1 for i, r in enumerate(unfinished) if r.is_player)


# -------- 엔트리 --------
def play_competition(screen, clock, device) -> str:
    """retry / pause-restart 루프. 한 race 가 끝나면 다음 race 는 새 difficulty 의 slot.
    진입 시 한 번만 맵/차 선택 — 같은 race 의 restart 는 같은 맵/차 유지.
    """
    print(f"[mode] competition (1+{NUM_AI_OPPONENTS}, difficulty={session.difficulty})")
    bgm.stop()

    status, _ = run_pre_game_flow(screen, clock, device, with_nickname=False)
    if status != "continue":
        return status

    try:
        while True:
            result = _run_one_race(screen, clock, device)
            if result == "restart":
                continue
            return result
    finally:
        bgm.stop()


def _run_one_race(screen, clock, device) -> str:
    """한 race 실행. 'menu' / 'quit' / 'restart' 반환."""
    slot_idx = max(0, min(MAX_DIFFICULTY, session.difficulty))
    slot = DIFFICULTY_TO_SLOT[slot_idx]
    map_name = session.current_map
    load_font = fonts.body(36)

    if not is_slot_available(map_name, slot):
        _draw_loading(screen, load_font,
                      f"'{map_name}' AI 없음 — train.py 로 학습 필요")
        pygame.time.wait(3000)
        return "menu"

    _draw_loading(screen, load_font, "로딩 중...")
    # 오디오 cache (BGM 2 + SFX 4 + player 캐릭터 voice) — 게임 중 디스크 I/O hitch 방지
    player_char = COLOR_TO_CHARACTER_NAME.get(tuple(session.car_color), "Mario").lower()
    preload_race_audio(map_name, player_character=player_char)
    model, normalize = load_slot(map_name, slot)   # 트랙별 슬롯
    cfg = AI_SLOT_RUNTIME.get(slot, {})

    _draw_loading(screen, load_font, "로딩 중...")
    player_color = tuple(session.car_color)
    ai_colors = _ai_colors(player_color, NUM_AI_OPPONENTS)

    user_env = RacingEnv()
    user_env.reset()
    racers = [
        Racer(name="플레이어", env=user_env, color=player_color, is_player=True),
    ]
    for i in range(NUM_AI_OPPONENTS):
        env_i = RacingEnv()
        env_i.reset()
        racers.append(Racer(
            # 표시명 = 차 색에 매핑된 캐릭터 한글 이름 ('마리오', '루이지' 등).
            # 슬롯 난이도는 내부 정보라 노출 X.
            name=_character_label(ai_colors[i]),
            env=env_i,
            color=ai_colors[i],
            is_player=False,
            model=model,
            normalize=normalize,
            slot=slot,
            deterministic=cfg.get("deterministic", False),
        ))
    player = racers[0]
    ai_racers = racers[1:]
    _stagger_spawn(racers)

    rumble = RumbleCooldown()
    celebration = Celebration()
    finished_count = 0
    show_result = False
    bumped = False   # 이번 race 에서 이미 difficulty 올렸는지 (한 번만)
    prev_player_lap = 0
    finish_sfx_fired = False   # show_result 진입 시 Finish Race SFX 한 번만

    race = RaceState(COUNTDOWN_SLOW)
    race.start_pre_grid()   # Starting Grid SFX

    # 초기 한 frame 렌더
    opponents = [(r.env.car, r.color) for r in ai_racers]
    player.env.render(opponents=opponents)

    while True:
        chrome = handle_frame_chrome(device, screen, clock)
        if chrome == "restart":
            return "restart"
        if chrome != "continue":
            return chrome

        if show_result and device.is_reset_pressed():
            return "restart"

        # PRE_GRID — Starting Grid SFX 재생 중
        if race.phase == RacePhases.PRE_GRID:
            race.tick_pre_grid()
            opponents = [(r.env.car, r.color) for r in ai_racers]
            player.env.render(opponents=opponents,
                              extra_overlay={"countdown": " "})
            continue

        # COUNTDOWN
        if race.countdown_active:
            text = race.countdown.text
            race.tick_countdown()
            opponents = [(r.env.car, r.color) for r in ai_racers]
            player.env.render(opponents=opponents,
                              extra_overlay={"countdown": text})
            continue

        # FINAL_LAP_FX — bgm 끄고 Final Lap! SFX 재생 중 — 차는 계속 진행
        if race.phase == RacePhases.FINAL_LAP_FX:
            race.tick_final_lap_fx()
            # 아래의 step 흐름 그대로 실행 (race phase 가 RACE 로 자동 전환됨)

        if not show_result and race.phase == RacePhases.RACE:
            # 인게임 BGM — lap 에 따라 final or 기본 (same-track noop).
            if player.env.lap_count >= LAPS_TO_WIN - 1:
                bgm.play(f"{session.current_map} (Final Lap)")
            else:
                bgm.play(session.current_map)

        if not show_result:
            # 사용자 step
            action = device.get_action()
            _, _, user_term, _, user_info = player.env.step(action)
            rumble.trigger_if_collided(user_info, device)
            player.last_lap = player.env.lap_count
            if user_term and player.finished_frame is None:
                player.finished_frame = player.env.frames
                finished_count += 1
            # 캐릭터 voice cue — 벽 충돌 시 negative
            if user_info.get("collided"):
                sfx.play_character(player_char, "negative")
            # Final Lap 진입 — bgm.stop + SFX + (SFX 끝나면 final BGM)
            if player.env.lap_count != prev_player_lap:
                # lap 통과 positive (final lap 진입은 Final Lap! sfx 가 우선)
                if player.env.lap_count < LAPS_TO_WIN - 1:
                    sfx.play_character(player_char, "positive")
                if player.env.lap_count == LAPS_TO_WIN - 1:
                    race.enter_final_lap()
                prev_player_lap = player.env.lap_count

            # AI step — 각 AI 가 독립적으로 정책 sampling (같은 model 공유).
            for r in ai_racers:
                if r.finished_frame is not None:
                    continue
                raw = r.env._get_obs()
                norm = r.normalize(raw).reshape(1, -1)
                act, _ = r.model.predict(norm, deterministic=r.deterministic)
                action_vec = np.asarray(act[0], dtype=np.float32)
                _, _, ai_term, _, _ = r.env.step(action_vec)
                # AI 최고 속도 cap — 플레이어 MAX_SPEED 의 80%.
                # car.update 의 MAX_SPEED clamp 후 한 번 더 잘라서 다음 step friction
                # 누적 시작점을 cap 으로 강제 → 정상상태 ≈ cap.
                ai_cap = MAX_SPEED * COMPETITION_AI_SPEED_CAP
                if r.env.car.speed > ai_cap:
                    r.env.car.speed = ai_cap
                r.last_lap = r.env.lap_count
                if ai_term:
                    r.finished_frame = r.env.frames
                    finished_count += 1

            # 결과 결정
            if player.finished_frame is not None or finished_count >= len(racers):
                show_result = True
                if not finish_sfx_fired:
                    race.enter_finished()   # bgm.stop + Finish Race SFX
                    finish_sfx_fired = True
                player_rank = _compute_player_rank(racers, player)
                if not celebration.active:
                    if player_rank == 1:
                        celebration.start("승리!", color=(80, 240, 130), style="victory")
                        if not bumped:
                            old = session.difficulty
                            session.bump_difficulty()
                            bumped = True
                            print(f"[competition] 승리 -> difficulty {old} -> {session.difficulty}")
                    else:
                        celebration.start(f"{player_rank}위", color=(220, 220, 220), style="defeat")

        # 렌더 (단일 pass, flicker 방지) — race phase 진입 후 (no countdown overlay)
        opponents = [(r.env.car, r.color) for r in ai_racers]
        extra: dict = {}
        if not show_result:
            extra["ranking"] = _build_ranking_payload(racers)
        if show_result:
            if celebration.active:
                extra["celebration"] = celebration
            else:
                player_rank = _compute_player_rank(racers, player)
                extra["rank_table"] = _build_rank_table_payload(racers, player_rank)

        player.env.render(opponents=opponents, extra_overlay=extra or None)
