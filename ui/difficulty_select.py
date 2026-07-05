# ui/difficulty_select.py
"""난이도 선택 화면 — easy / medium / hard 3장 카드.
AI 주행 모드 진입 시 호출. session 에 저장 X — 호출자가 반환값 사용.
"""
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from ui import fonts


BG = (255, 255, 255)
TITLE = (0, 170, 255)
TEXT_DARK = (40, 40, 40)


DIFFICULTY_OPTIONS = [
    ("EASY",   "easy",   "약한 AI"),
    ("MEDIUM", "medium", "보통 AI"),
    ("HARD",   "hard",   "강한 AI"),
]


CARD_W, CARD_H = 260, 220
CARD_GAP = 50
CARD_SCALE_SELECTED = 1.15


def run_difficulty_select(screen: pygame.Surface, clock: pygame.time.Clock,
                          device) -> tuple:
    """난이도 선택 루프.

    반환:
      ("selected", "easy"|"medium"|"hard")
      ("cancelled", None)
      ("quit", None)
    """
    title_font = fonts.body(80)
    label_font = fonts.body(44)
    desc_font = fonts.body(22)
    hint_font = fonts.body(20)

    selected = 1   # 기본 medium

    total_w = len(DIFFICULTY_OPTIONS) * CARD_W + (len(DIFFICULTY_OPTIONS) - 1) * CARD_GAP
    start_x = (WIDTH - total_w) // 2 + CARD_W // 2
    card_y = HEIGHT // 2

    confirmed = False
    while not confirmed:
        device.update_nav_state()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return ("quit", None)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                for i in range(len(DIFFICULTY_OPTIONS)):
                    cx = start_x + i * (CARD_W + CARD_GAP)
                    if abs(mx - cx) < CARD_W // 2 and abs(my - card_y) < CARD_H // 2:
                        if i == selected:
                            confirmed = True
                        else:
                            selected = i
                        break

        if device.nav_left():
            selected = (selected - 1) % len(DIFFICULTY_OPTIONS)
        if device.nav_right():
            selected = (selected + 1) % len(DIFFICULTY_OPTIONS)
        if device.nav_confirm():
            confirmed = True
        if device.nav_cancel():
            return ("cancelled", None)

        # ---- draw ----
        screen.fill(BG)
        ts = title_font.render("난이도 선택", True, TITLE)
        screen.blit(ts, ts.get_rect(center=(WIDTH // 2, 100)))

        for i, (label, _slot, desc) in enumerate(DIFFICULTY_OPTIONS):
            cx = start_x + i * (CARD_W + CARD_GAP)
            is_sel = (i == selected)
            scale = CARD_SCALE_SELECTED if is_sel else 1.0
            cw, ch = int(CARD_W * scale), int(CARD_H * scale)

            card_rect = pygame.Rect(0, 0, cw, ch)
            card_rect.center = (cx, card_y)
            card_color = (220, 240, 255) if is_sel else (235, 235, 240)
            pygame.draw.rect(screen, card_color, card_rect, border_radius=18)
            border_col = (0, 170, 255) if is_sel else (180, 180, 195)
            pygame.draw.rect(screen, border_col, card_rect,
                             4 if is_sel else 2, border_radius=18)

            label_surf = label_font.render(label, True, TEXT_DARK)
            screen.blit(label_surf, label_surf.get_rect(center=(cx, card_y - 30)))
            desc_surf = desc_font.render(desc, True, TEXT_DARK)
            screen.blit(desc_surf, desc_surf.get_rect(center=(cx, card_y + 40)))

        hint = hint_font.render(
            "← → 또는 A/D: 이동     Enter / A: 확정     ESC / B: 취소",
            True, TEXT_DARK,
        )
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)

    slot = DIFFICULTY_OPTIONS[selected][1]
    print(f"[difficulty_select] {slot}")
    return ("selected", slot)
