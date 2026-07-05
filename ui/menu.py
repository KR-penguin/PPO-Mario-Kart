# ui/menu.py
"""게임 메인 메뉴 + Pause 메뉴.

설계:
  - MainMenu: 게임 시작 시 첫 화면. 노란 배경, 빨간 제목.
              버튼: Manual / Train AI / Test AI / Competition / Quit
  - PauseMenu: 게임 중 ESC/Start 버튼 → 일시정지 overlay.
              버튼: Resume / Quit to Main Menu

입력: HybridInput.update_nav_state() + nav_up/down/confirm/cancel/is_pause_pressed
      마우스 hover/click 도 지원 (ParallelogramButton 내부).
"""
import pygame

from config import WIDTH, HEIGHT, FPS
from controls import HybridInput
from ui.button import ParallelogramButton
from ui import fonts


# 색상 팔레트 (메뉴)
BG_YELLOW = (255, 215, 60)
TITLE_RED = (200, 30, 30)
SUBTITLE_DARK = (60, 0, 0)

PAUSE_OVERLAY = (0, 0, 0, 170)   # 반투명 검정
PAUSE_TITLE_WHITE = (240, 240, 240)


def run_main_menu(screen: pygame.Surface, clock: pygame.time.Clock,
                  device: HybridInput) -> str:
    """메인 메뉴 루프. 선택된 모드 문자열 반환 또는 'quit'."""
    title_font = fonts.title(120)
    button_font = fonts.body(36)
    hint_font = fonts.body(20)

    # 선택지
    options = [
        ("Manual",       "manual"),
        ("Train AI",     "train"),
        ("Test AI",      "test"),
        ("Competition",  "competition"),
        ("Quit",         "quit"),
    ]
    selected = 0
    result = {"value": None}  # closure 우회 (nonlocal 대신)

    def make_callback(value):
        return lambda: result.__setitem__("value", value)

    btn_w, btn_h = 380, 70
    spacing = 90
    first_y = HEIGHT // 2 - (len(options) * spacing) // 2 + 100

    buttons = []
    for i, (label, value) in enumerate(options):
        btn = ParallelogramButton(
            center_xy=(WIDTH // 2, first_y + i * spacing),
            size=(btn_w, btn_h),
            label=label,
            font=button_font,
            on_click=make_callback(value),
        )
        buttons.append(btn)

    while result["value"] is None:
        # 입력 갱신
        device.update_nav_state()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            for btn in buttons:
                btn.handle_event(event)

        # 키보드/패드 네비
        if device.nav_up():
            selected = (selected - 1) % len(options)
        if device.nav_down():
            selected = (selected + 1) % len(options)
        if device.nav_confirm():
            buttons[selected].activate()

        # 그리기
        screen.fill(BG_YELLOW)

        # 제목
        title_surf = title_font.render("RACING RL", True, TITLE_RED)
        title_rect = title_surf.get_rect(center=(WIDTH // 2, 130))
        screen.blit(title_surf, title_rect)

        # 부제
        sub_surf = hint_font.render("PPO Self-Driving Racer", True, SUBTITLE_DARK)
        sub_rect = sub_surf.get_rect(center=(WIDTH // 2, 200))
        screen.blit(sub_surf, sub_rect)

        # 버튼
        for i, btn in enumerate(buttons):
            btn.draw(screen, selected=(i == selected))

        # 하단 안내
        hint_surf = hint_font.render(
            "  방향키 / D-pad: 이동    Enter / A: 선택    마우스 클릭 가능  ",
            True, SUBTITLE_DARK,
        )
        hint_rect = hint_surf.get_rect(center=(WIDTH // 2, HEIGHT - 30))
        screen.blit(hint_surf, hint_rect)

        pygame.display.flip()
        clock.tick(FPS)

    return result["value"]


def run_pause_menu(screen: pygame.Surface, clock: pygame.time.Clock,
                   device: HybridInput) -> str:
    """일시정지 메뉴. 'resume' / 'quit_to_menu' / 'quit' 중 하나 반환.
    화면 위 반투명 overlay (게임 화면을 가리지 않음, 그대로 위에).
    """
    title_font = fonts.title(80)
    button_font = fonts.body(32)
    hint_font = fonts.body(18)

    options = [
        ("Resume",            "resume"),
        ("Quit to Main Menu", "quit_to_menu"),
    ]
    selected = 0
    result = {"value": None}

    def cb(v):
        return lambda: result.__setitem__("value", v)

    btn_w, btn_h = 360, 64
    spacing = 90
    first_y = HEIGHT // 2 - 20

    buttons = [
        ParallelogramButton(
            center_xy=(WIDTH // 2, first_y + i * spacing),
            size=(btn_w, btn_h),
            label=label,
            font=button_font,
            on_click=cb(value),
        )
        for i, (label, value) in enumerate(options)
    ]

    # 현재 화면 스냅샷 (overlay 아래 게임 화면 유지)
    snapshot = screen.copy()

    while result["value"] is None:
        device.update_nav_state()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            for btn in buttons:
                btn.handle_event(event)

        if device.nav_up():
            selected = (selected - 1) % len(options)
        if device.nav_down():
            selected = (selected + 1) % len(options)
        if device.nav_confirm():
            buttons[selected].activate()
        if device.nav_cancel():
            # ESC / B 한번 더 = Resume
            return "resume"

        # 게임 스냅샷 위에 반투명 overlay
        screen.blit(snapshot, (0, 0))
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill(PAUSE_OVERLAY)
        screen.blit(overlay, (0, 0))

        # 제목
        title_surf = title_font.render("PAUSED", True, PAUSE_TITLE_WHITE)
        title_rect = title_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 180))
        screen.blit(title_surf, title_rect)

        for i, btn in enumerate(buttons):
            btn.draw(screen, selected=(i == selected))

        hint_surf = hint_font.render(
            "ESC / B 또는 Start: 다시 누르면 Resume",
            True, (200, 200, 200),
        )
        hint_rect = hint_surf.get_rect(center=(WIDTH // 2, HEIGHT - 30))
        screen.blit(hint_surf, hint_rect)

        pygame.display.flip()
        clock.tick(FPS)

    return result["value"]
