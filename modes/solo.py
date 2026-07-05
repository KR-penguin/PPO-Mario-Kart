# modes/solo.py
"""Solo 모드 — 맵 선택 → 차 선택 → 닉네임 입력 → LAPS_TO_WIN 바퀴 운전 → 결과 + DB 저장.

(이전 manual.py 의 후속. ranking 통합.)
"""
from audio import bgm, sfx
from config.game import LAPS_TO_WIN
from game import RacingEnv
from game.session import session, COLOR_TO_CHARACTER_NAME
from modes.game_loop import (
    handle_frame_chrome, RumbleCooldown, run_pre_game_flow,
    COUNTDOWN_SLOW, RaceState, RacePhases,
    show_loading, preload_race_audio,
)
from ranking import RankingDB
from ui.solo_result import run_solo_result


def play_solo(screen, clock, device) -> str:
    print("[mode] solo")
    bgm.stop()   # 메뉴/이전 모드 BGM 정리

    status, nickname = run_pre_game_flow(screen, clock, device, with_nickname=True)
    if status != "continue":
        return status   # "menu" or "quit"

    db = RankingDB()
    track_name = session.current_map   # solo 진행 도중 변경되면 안 됨 — 캡처

    try:
        while True:
            next_action = _play_one_attempt(screen, clock, device, nickname, db, track_name)
            if next_action in ("retry", "restart"):
                continue
            return next_action
    finally:
        bgm.stop()


def _play_one_attempt(screen, clock, device, nickname: str, db: RankingDB,
                       track_name: str) -> str:
    # 플레이어 캐릭터 — assets/sfx/<char>/ 폴더 키 (소문자)
    player_char = COLOR_TO_CHARACTER_NAME.get(tuple(session.car_color), "Mario").lower()

    # Preload — 게임 중 첫 BGM/SFX 재생 시 디스크 I/O hitch 제거.
    show_loading(screen, "로딩 중...")
    preload_race_audio(track_name, player_character=player_char)

    env = RacingEnv()
    env.reset()
    rumble = RumbleCooldown()
    race = RaceState(COUNTDOWN_SLOW)
    race.start_pre_grid()   # Starting Grid SFX
    prev_lap = 0

    while True:
        chrome = handle_frame_chrome(device, screen, clock)
        if chrome != "continue":
            return chrome

        # PRE_GRID — Starting Grid SFX 재생 중, 차 정지
        if race.phase == RacePhases.PRE_GRID:
            race.tick_pre_grid()
            env.render(extra_overlay={"countdown": " "})
            continue

        # COUNTDOWN — 3,2,1,Go! + Countdown SFX
        if race.countdown_active:
            text = race.countdown.text
            race.tick_countdown()
            env.render(extra_overlay={"countdown": text})
            continue

        # FINAL_LAP_FX — bgm 정지 + Final Lap! SFX 진행 중
        if race.phase == RacePhases.FINAL_LAP_FX:
            race.tick_final_lap_fx()
            # 차는 계속 진행 (게임 동작 그대로) — SFX 만 별도 cue
            action = device.get_action()
            obs, reward, terminated, truncated, info = env.step(action)
            env.render()
            rumble.trigger_if_collided(info, device)
            if terminated:
                race.enter_finished()
                return _on_terminated(screen, clock, device, env, nickname, db, track_name)
            continue

        # RACE — 평상시. lap 에 따라 BGM 결정 (final lap 이면 final BGM).
        # 같은 트랙 재호출은 BgmPlayer 가 noop 처리 (same-track guard).
        if race.phase == RacePhases.RACE:
            if env.lap_count >= LAPS_TO_WIN - 1:
                bgm.play(f"{track_name} (Final Lap)")
            else:
                bgm.play(track_name)

        action = device.get_action()
        obs, reward, terminated, truncated, info = env.step(action)
        env.render()
        rumble.trigger_if_collided(info, device)

        # 캐릭터 voice cue — 벽 충돌 시 negative (busy 면 자동 skip)
        if info.get("collided"):
            sfx.play_character(player_char, "negative")

        # Final Lap 진입 — lap_count 가 LAPS_TO_WIN-1 가 되는 frame
        if env.lap_count != prev_lap:
            # lap 통과 positive voice (final lap 진입 시는 Final Lap! sfx 가 우선이라 skip)
            if env.lap_count < LAPS_TO_WIN - 1:
                sfx.play_character(player_char, "positive")
            if env.lap_count == LAPS_TO_WIN - 1:
                race.enter_final_lap()
            prev_lap = env.lap_count

        if terminated:
            race.enter_finished()
            return _on_terminated(screen, clock, device, env, nickname, db, track_name)

        # truncated (시간 초과) 는 solo 에선 무시 — 사용자가 계속 운전


def _on_terminated(screen, clock, device, env, nickname, db, track_name) -> str:
    """경기 완주 처리 — DB 기록 + 결과 화면."""
    total_frames = env.frames
    laps = env.lap_times[:]
    if not laps:
        return "menu"
    best_lap = min(laps)
    avg_lap = sum(laps) / len(laps)

    record_id = db.insert(nickname, total_frames, best_lap, avg_lap,
                           map_name=track_name)
    rank = db.player_rank(record_id, sort_by="avg", map_name=track_name)
    total_records = len(db.top(n=10_000, sort_by="avg", map_name=track_name))

    print(f"[ranking] {nickname}@{track_name}: best={best_lap}f "
          f"avg={avg_lap:.0f}f rank=#{rank}/{total_records}")

    return run_solo_result(
        screen, clock, device,
        nickname=nickname,
        total_frames=total_frames,
        best_lap=best_lap,
        avg_lap=avg_lap,
        rank_total=rank,
        total_records=total_records,
    )
