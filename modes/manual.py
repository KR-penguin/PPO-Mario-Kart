# modes/manual.py
"""매뉴얼 운전 모드. 5바퀴 완주 시 자동 reset, ESC/Start 로 메뉴 복귀."""
from game import RacingEnv
from modes.game_loop import handle_frame_chrome, RumbleCooldown


def play_manual(screen, clock, device) -> str:
    print("[mode] manual")
    env = RacingEnv()
    env.reset()
    rumble = RumbleCooldown()

    while True:
        chrome = handle_frame_chrome(device, screen, clock)
        if chrome != "continue":
            return chrome

        action = device.get_action()
        obs, reward, terminated, truncated, info = env.step(action)
        env.render()
        rumble.trigger_if_collided(info, device)

        # 5바퀴 완주 시 새 에피소드. truncated(시간초과) 는 매뉴얼에선 무시.
        if terminated:
            env.reset()
