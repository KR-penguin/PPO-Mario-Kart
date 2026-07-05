# ui/car_select.py
"""캐릭터 선택 화면 — 5명 (마리오/루이지/요시/피치/쿠파) 미리보기 + 좌우 화살표.

- 썸네일: assets/thumnails/<영문명>.png (Mario.png, Luigi.png, ...)
- 선택된 카드는 하이라이트 + 1.15× 확대
- nav_left/right 이동, nav_confirm 확정 후 session.car_color mutate
- nav_cancel: 변경 없이 'cancelled' 반환

main 메뉴 dispatch 의 일부로 호출 (run_pre_game_flow 안). session.car_color 갱신 후 'selected' 리턴.
"""
import os
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from game.session import session, CAR_OPTIONS, COLOR_TO_CHARACTER_NAME
from ui import fonts


BG_YELLOW = (255, 255, 255)       # 흰 배경
TITLE_RED = (0, 170, 255)         # 하늘 타이틀
TEXT_DARK = (40, 40, 40)

# 카드 5개를 1280 폭에 맞춤: 5*180 + 4*30 = 1020 (좌우 마진 130씩)
CARD_W, CARD_H = 180, 230
CARD_GAP = 30
CARD_SCALE_SELECTED = 1.15

# 카드 안 캐릭터 썸네일 — 정사각형 권장
PREVIEW_W, PREVIEW_H = 130, 130

THUMBS_DIR = os.path.join("assets", "thumnails")
THUMB_EXTENSIONS = (".png", ".jpg", ".jpeg")


def _load_character_thumb(character_name: str, cache: dict) -> pygame.Surface:
    """assets/thumnails/<character_name>.{png|jpg} 로드 + cache."""
    if character_name in cache:
        return cache[character_name]
    for ext in THUMB_EXTENSIONS:
        p = os.path.join(THUMBS_DIR, character_name + ext)
        if os.path.isfile(p):
            try:
                img = pygame.image.load(p).convert_alpha()
                cache[character_name] = img
                return img
            except pygame.error as e:
                print(f"[car_select] {p} 로드 실패: {e}")
                break
    # fallback — 회색 사각형
    surf = pygame.Surface((PREVIEW_W, PREVIEW_H), pygame.SRCALPHA)
    surf.fill((180, 180, 180))
    cache[character_name] = surf
    print(f"[car_select] 썸네일 없음: {character_name}")
    return surf


def run_car_select(screen: pygame.Surface, clock: pygame.time.Clock, device) -> str:
    """캐릭터 선택 루프. 반환: 'selected' / 'cancelled' / 'quit'."""
    print("[ui] character_select")

    title_font = fonts.body(80)
    label_font = fonts.body(28)
    hint_font = fonts.body(20)

    selected = 0
    for i, (color, _) in enumerate(CAR_OPTIONS):
        if tuple(color) == tuple(session.car_color):
            selected = i
            break

    thumb_cache: dict = {}

    total_w = len(CAR_OPTIONS) * CARD_W + (len(CAR_OPTIONS) - 1) * CARD_GAP
    start_x = (WIDTH - total_w) // 2 + CARD_W // 2
    card_y = HEIGHT // 2

    confirmed = False
    while not confirmed:
        device.update_nav_state()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                for i in range(len(CAR_OPTIONS)):
                    cx = start_x + i * (CARD_W + CARD_GAP)
                    if abs(mx - cx) < CARD_W // 2 and abs(my - card_y) < CARD_H // 2:
                        if i == selected:
                            confirmed = True
                        else:
                            selected = i
                        break

        if device.nav_left():
            selected = (selected - 1) % len(CAR_OPTIONS)
        if device.nav_right():
            selected = (selected + 1) % len(CAR_OPTIONS)
        if device.nav_confirm():
            confirmed = True
        if device.nav_cancel():
            return "cancelled"

        # ---- draw ----
        screen.fill(BG_YELLOW)

        title_surf = title_font.render("캐릭터 선택", True, TITLE_RED)
        screen.blit(title_surf, title_surf.get_rect(center=(WIDTH // 2, 100)))

        for i, (color, name) in enumerate(CAR_OPTIONS):
            cx = start_x + i * (CARD_W + CARD_GAP)
            is_sel = (i == selected)
            scale = CARD_SCALE_SELECTED if is_sel else 1.0
            cw, ch = int(CARD_W * scale), int(CARD_H * scale)

            # 흰 배경 위 카드 — 선택은 연한 하늘 + 짙은 하늘 테두리.
            card_rect = pygame.Rect(0, 0, cw, ch)
            card_rect.center = (cx, card_y)
            card_color = (220, 240, 255) if is_sel else (235, 235, 240)
            pygame.draw.rect(screen, card_color, card_rect, border_radius=18)
            border_col = (0, 170, 255) if is_sel else (180, 180, 195)
            pygame.draw.rect(screen, border_col, card_rect, 4 if is_sel else 2,
                             border_radius=18)

            # 캐릭터 썸네일 — 원본 비율 유지하면서 PREVIEW_W 의 max_dim 에 맞춤
            char_eng = COLOR_TO_CHARACTER_NAME.get(tuple(color), "Mario")
            thumb = _load_character_thumb(char_eng, thumb_cache)
            sw, sh = thumb.get_size()
            target = int(PREVIEW_W * scale)
            sc = target / max(sw, sh)
            pw = max(1, int(sw * sc))
            ph = max(1, int(sh * sc))
            scaled = pygame.transform.smoothscale(thumb, (pw, ph))
            screen.blit(scaled, scaled.get_rect(center=(cx, card_y - 10)))

            # 라벨
            label_surf = label_font.render(name, True, TEXT_DARK)
            screen.blit(label_surf, label_surf.get_rect(center=(cx, card_y + ch // 2 - 30)))

        # 하단 안내
        hint = hint_font.render(
            "← → 또는 A/D: 이동     Enter / A: 확정     ESC / B: 취소",
            True, TEXT_DARK,
        )
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)

    # 확정 — session 에 반영
    session.car_color = CAR_OPTIONS[selected][0]
    print(f"[car_select] 선택: {CAR_OPTIONS[selected][1]} {session.car_color}")
    return "selected"
