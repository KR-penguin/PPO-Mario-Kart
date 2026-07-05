# modes/test_mode.py
"""학습된 PPO 모델로 자율 주행 시연.

흐름:
  메뉴 → 맵 선택 → 차 선택 → 난이도 선택 (easy/medium/hard) → AI 자율 주행.
  ESC/Start 로 pause → 메뉴 복귀.

competition 과 같은 패턴: load_slot(map_name, slot) → (PPO, normalize_fn).
PPO + raw RacingEnv 직접 step. (이전엔 VecNormalize wrap 모델 + root zip 단일)
"""
from audio import bgm
from game import RacingEnv
from game.session import session
from modes.ai_loader import is_slot_available, load_slot
from modes.game_loop import (
    handle_frame_chrome, run_pre_game_flow,
    show_loading, preload_race_audio,
)
from ui import fonts
from ui.difficulty_select import run_difficulty_select


USE_DETERMINISTIC = False   # stochastic 이 좁은 통로 통과 잘 함


def _draw_message(screen, msg: str):
    """간단 풀스크린 메시지 (슬롯 누락 등)."""
    import pygame
    from config.ui import WIDTH, HEIGHT
    screen.fill((255, 255, 255))
    font = fonts.body(36)
    surf = font.render(msg, True, (40, 40, 40))
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
    pygame.display.flip()
    import pygame as _pg
    _pg.time.wait(2500)


def test_ai(screen, clock, device) -> str:
    bgm.stop()

    # 1) 맵 + 차 선택
    status, _ = run_pre_game_flow(screen, clock, device, with_nickname=False)
    if status != "continue":
        return status

    # 2) 난이도 선택
    sel_status, slot = run_difficulty_select(screen, clock, device)
    if sel_status == "quit":
        return "quit"
    if sel_status == "cancelled":
        return "menu"

    map_name = session.current_map
    if not is_slot_available(map_name, slot):
        _draw_message(screen, f"'{map_name}' / {slot} AI 없음 — train.py 로 학습 필요")
        return "menu"

    print(f"[mode] test_ai — map={map_name} slot={slot}")
    show_loading(screen, "로딩 중...")
    preload_race_audio(map_name)
    model, normalize = load_slot(map_name, slot)

    env = RacingEnv()
    env.reset()

    # AI 주행은 카운트다운 X — 진입 즉시 BGM
    bgm.play(map_name)
    try:
        while True:
            chrome = handle_frame_chrome(device, screen, clock)
            if chrome != "continue":
                return chrome

            raw = env._get_obs()
            norm = normalize(raw).reshape(1, -1)
            action, _ = model.predict(norm, deterministic=USE_DETERMINISTIC)
            action_vec = action[0]
            obs, reward, terminated, truncated, info = env.step(action_vec)
            env.render()
            if terminated or truncated:
                env.reset()
    finally:
        bgm.stop()
