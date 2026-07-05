# config/ui.py
"""화면 / 게임패드 / 시각 효과 상수."""

WIDTH, HEIGHT = 1280, 720
FPS = 60

# Gamepad / Drift
GAMEPAD_DEADZONE = 0.15
GAMEPAD_TRIGGER_RESTING = -1.0   # SDL2 트리거 미사용 raw 값
DRIFT_INTENSITY = 0.3            # |steer * speed/MAX_SPEED| > 이값 면 자국
SKIDMARK_MAX = 2000

# Minimap
MINIMAP_SIZE = 220
MINIMAP_VIEW_RANGE = 1600        # 트랙 좌표계 한 변
