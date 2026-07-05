# ui/map_select.py
"""맵 선택 화면 — assets/tracks/ 안 모든 PNG 자동 감지.

- 각 맵의 작은 미리보기 (PNG 축소판) + 이름 표시
- 좌/우 화살표로 이동, Enter/A 확정 → session.current_map 갱신
- ESC/B 취소 — 변경 없이 메뉴 복귀

미리보기는 PNG 가 큰 경우 (5860x3160 등) 너무 무거우므로 200x112 로 thumbnail.
처음 호출 시 한 번 generate + 캐시.
"""
import os
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from game.session import session
from game.map_loader import list_maps, TRACKS_DIR
from ui import fonts


THUMBS_DIR = os.path.join("assets", "thumnails")   # 사용자 폴더명 그대로
THUMB_EXTENSIONS = (".png", ".jpg", ".jpeg")


BG_YELLOW = (255, 255, 255)       # 흰 배경
TITLE_RED = (0, 170, 255)         # 하늘 타이틀
TEXT_DARK = (40, 40, 40)

CARD_W, CARD_H = 280, 230
CARD_GAP = 30
PREVIEW_W, PREVIEW_H = 240, 135

# 난이도 배지 색
DIFFICULTY_COLOR = {
    "easy":   (40, 180, 60),
    "medium": (240, 180, 40),
    "hard":   (220, 30, 30),
}
DIFFICULTY_LABEL = {
    "easy": "EASY",
    "medium": "MEDIUM",
    "hard": "HARD",
}


def _find_thumb_path(name: str) -> str | None:
    """assets/thumnails/<name>.{png,jpg,jpeg} 검색."""
    for ext in THUMB_EXTENSIONS:
        p = os.path.join(THUMBS_DIR, name + ext)
        if os.path.isfile(p):
            return p
    return None


def _load_difficulty(name: str, cache: dict) -> str:
    """assets/tracks/<name>.json 에서 difficulty 읽기. 없으면 medium."""
    if name in cache:
        return cache[name]
    try:
        from game.map_loader import load_map
        md = load_map(name)
        cache[name] = md.difficulty
    except Exception as e:
        print(f"[map_select] {name} difficulty 읽기 실패 → medium: {e}")
        cache[name] = "medium"
    return cache[name]


def _load_thumbnail(name: str, cache: dict) -> pygame.Surface:
    """맵 이름 → 작은 미리보기 surface.
    1) assets/thumnails/<name>.{png|jpg} (사용자 지정 작은 이미지) — 가벼움, 빠름.
    2) fallback: assets/tracks/<name>.png 자체 smoothscale (큰 PNG 라 무거움).
    """
    if name in cache:
        return cache[name]
    src_path = _find_thumb_path(name)
    fallback_msg = None
    if src_path is None:
        src_path = os.path.join(TRACKS_DIR, f"{name}.png")
        fallback_msg = "thumbnail 없음 → tracks/ 사용"
    try:
        img = pygame.image.load(src_path)
        thumb = pygame.transform.smoothscale(img, (PREVIEW_W, PREVIEW_H))
        if fallback_msg:
            print(f"[map_select] {name}: {fallback_msg}")
    except (pygame.error, FileNotFoundError) as e:
        thumb = pygame.Surface((PREVIEW_W, PREVIEW_H))
        thumb.fill((80, 80, 80))
        f = fonts.body(20)
        msg = f.render("load error", True, (255, 100, 100))
        thumb.blit(msg, msg.get_rect(center=(PREVIEW_W // 2, PREVIEW_H // 2)))
        print(f"[map_select] {name} 썸네일 실패: {e}")
    cache[name] = thumb
    return thumb


def run_map_select(screen: pygame.Surface, clock: pygame.time.Clock, device) -> str:
    """반환: 'selected' / 'cancelled' / 'quit'.

    'selected' 면 session.current_map 가 갱신됨.
    'cancelled' 는 사용자가 ESC/B 로 빠져나옴 (변경 X).
    'quit' 는 창 닫힘 신호.
    """
    print("[ui] map_select")

    maps = list_maps()
    if not maps:
        # assets/tracks/ 비어 있음 — 메시지 표시 후 복귀
        print("[map_select] assets/tracks/ 에 PNG 없음 → 메뉴 복귀")
        return "cancelled"

    title_font = fonts.body(80)
    label_font = fonts.body(28)
    hint_font = fonts.body(20)

    selected = max(0, maps.index(session.current_map)) if session.current_map in maps else 0
    thumb_cache: dict = {}
    difficulty_cache: dict = {}
    badge_font = fonts.body(20)

    # 가로 스크롤: 한 번에 최대 3장 표시. selected 가 중앙에 오게.
    VISIBLE = 3

    confirmed = False
    while not confirmed:
        device.update_nav_state()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"

        if device.nav_left():
            selected = (selected - 1) % len(maps)
        if device.nav_right():
            selected = (selected + 1) % len(maps)
        if device.nav_confirm():
            confirmed = True
        if device.nav_cancel():
            return "cancelled"

        # ---- draw ----
        screen.fill(BG_YELLOW)

        title_surf = title_font.render("맵 선택", True, TITLE_RED)
        screen.blit(title_surf, title_surf.get_rect(center=(WIDTH // 2, 90)))

        # 카드 배치: selected 가운데, 좌/우 1장씩
        # selected, selected-1 (왼), selected+1 (오)
        center_x = WIDTH // 2
        card_y = HEIGHT // 2 + 20

        for off in range(-(VISIBLE // 2), VISIBLE // 2 + 1):
            idx = (selected + off) % len(maps)
            name = maps[idx]
            cx = center_x + off * (CARD_W + CARD_GAP)
            is_sel = (off == 0)
            scale = 1.1 if is_sel else 0.9
            cw, ch = int(CARD_W * scale), int(CARD_H * scale)

            card_rect = pygame.Rect(0, 0, cw, ch)
            card_rect.center = (cx, card_y)
            card_color = (220, 240, 255) if is_sel else (235, 235, 240)
            pygame.draw.rect(screen, card_color, card_rect, border_radius=14)
            border = (0, 170, 255) if is_sel else (180, 180, 195)
            pygame.draw.rect(screen, border, card_rect, 4 if is_sel else 2,
                             border_radius=14)

            # 미리보기
            thumb = _load_thumbnail(name, thumb_cache)
            pw = int(PREVIEW_W * scale)
            ph = int(PREVIEW_H * scale)
            scaled = pygame.transform.smoothscale(thumb, (pw, ph))
            screen.blit(scaled, scaled.get_rect(center=(cx, card_y - 30)))

            # 라벨
            label = label_font.render(name, True, TEXT_DARK)
            screen.blit(label, label.get_rect(center=(cx, card_y + ch // 2 - 60)))

            # 난이도 배지 (라벨 아래)
            diff = _load_difficulty(name, difficulty_cache)
            diff_color = DIFFICULTY_COLOR.get(diff, (160, 160, 160))
            diff_text = DIFFICULTY_LABEL.get(diff, diff.upper())
            badge_surf = badge_font.render(diff_text, True, (255, 255, 255))
            badge_w = badge_surf.get_width() + 18
            badge_h = badge_surf.get_height() + 8
            badge_rect = pygame.Rect(0, 0, badge_w, badge_h)
            badge_rect.center = (cx, card_y + ch // 2 - 24)
            pygame.draw.rect(screen, diff_color, badge_rect, border_radius=10)
            screen.blit(badge_surf, badge_surf.get_rect(center=badge_rect.center))

        # 하단 안내 + 현재 선택
        hint = hint_font.render(
            f"현재: {maps[selected]}     ← → 이동     Enter/A 확정     ESC/B 취소",
            True, TEXT_DARK,
        )
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)

    session.current_map = maps[selected]
    print(f"[map_select] 선택: {session.current_map}")
    return "selected"
