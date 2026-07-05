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

from audio import bgm
from config import WIDTH, HEIGHT, FPS
from controls import HybridInput
from ui.button import ParallelogramButton
from ui import fonts


# 색상 팔레트 (메뉴) — 흰 배경 + 하늘(#00AAFF) 테마.
# 변수 이름(YELLOW/RED)은 그대로지만 값만 새 팔레트로 — 코드 위치 grep 가능성 보존.
BG_YELLOW = (255, 255, 255)        # 흰 배경
TITLE_RED = (0, 170, 255)          # 하늘 타이틀
SUBTITLE_DARK = (40, 40, 40)       # 흰 위 어두운 본문

PAUSE_OVERLAY = (0, 0, 0, 170)     # 반투명 검정 (유지)
PAUSE_TITLE_WHITE = (255, 255, 255)   # 어두운 overlay 위 흰 글자


def run_main_menu(screen: pygame.Surface, clock: pygame.time.Clock,
                  device: HybridInput) -> str:
    """메인 메뉴 루프. 선택된 모드 문자열 반환 또는 'quit'."""
    bgm.play("Title Screen")   # cross-fade — 이미 같은 트랙 재생 중이면 noop
    title_font = fonts.title(120)
    button_font = fonts.body(36)
    hint_font = fonts.body(20)

    # 선택지 — 맵/차 선택은 게임 진입 시 자동으로 띄움. 학습/맵 에디터는 별도 entry.
    options = [
        ("타임어택",       "solo"),
        ("경쟁",           "competition"),
        ("AI 플레이 감상", "test"),
        ("랭킹",           "ranking"),
        ("닉네임 설정",    "nickname"),
        ("종료",           "quit"),
    ]
    selected = 0
    result = {"value": None}  # closure 우회 (nonlocal 대신)

    def make_callback(value):
        return lambda: result.__setitem__("value", value)

    # 메뉴 항목 수에 따라 spacing 자동 축소 — 추가 항목 들어와도 화면 안 넘침
    btn_w = 380
    avail = HEIGHT - 250   # title/subtitle/hint 영역 제외한 영역
    spacing = min(90, avail // len(options))
    btn_h = min(70, spacing - 10)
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
        sub_surf = hint_font.render("PPO 자율주행 레이서", True, SUBTITLE_DARK)
        sub_rect = sub_surf.get_rect(center=(WIDTH // 2, 200))
        screen.blit(sub_surf, sub_rect)

        # 버튼
        for i, btn in enumerate(buttons):
            btn.draw(screen, selected=(i == selected))

        # 하단 안내
        hint_surf = hint_font.render(
            "방향키 / D-pad: 이동     Enter / A: 선택     마우스 클릭 가능",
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
    title_font = fonts.body(80)   # "일시정지" 한글이라 body
    button_font = fonts.body(32)
    hint_font = fonts.body(18)

    options = [
        ("계속하기",         "resume"),
        ("재시작",           "restart"),
        ("메인 메뉴로",      "quit_to_menu"),
    ]
    selected = 0
    result = {"value": None}

    def cb(v):
        return lambda: result.__setitem__("value", v)

    btn_w, btn_h = 360, 64
    spacing = 84
    first_y = HEIGHT // 2 - 60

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
        title_surf = title_font.render("일시정지", True, PAUSE_TITLE_WHITE)
        title_rect = title_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 180))
        screen.blit(title_surf, title_rect)

        for i, btn in enumerate(buttons):
            btn.draw(screen, selected=(i == selected))

        hint_surf = hint_font.render(
            "ESC / B 또는 Start: 다시 눌러 계속",
            True, (200, 200, 200),
        )
        hint_rect = hint_surf.get_rect(center=(WIDTH // 2, HEIGHT - 30))
        screen.blit(hint_surf, hint_rect)

        pygame.display.flip()
        clock.tick(FPS)

    return result["value"]
