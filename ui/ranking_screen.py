# ui/ranking_screen.py
"""Solo 모드 ranking 표시 화면 — 트랙별 분리.

진입 시 우선 맵 선택 (run_map_select). 그 트랙의 best/avg lap 6등까지 표시.
좌/우 키로 정렬 (best ↔ avg) 전환. ESC/B 로 메뉴 복귀.
"""
import pygame

from audio import bgm
from config.ui import WIDTH, HEIGHT, FPS
from game.session import session
from ranking import RankingDB
from ui import fonts


_BG_YELLOW = (255, 255, 255)       # 흰 배경
_TITLE_RED = (0, 170, 255)         # 하늘 타이틀
_TXT_DARK = (40, 40, 40)
_TXT_TOP3 = (0, 120, 200)          # 짙은 하늘 — 상위 3등 강조
_HINT = (80, 80, 80)

SORT_OPTIONS = [
    ("최단 랩",     "best"),
    ("평균 랩",     "avg"),
]

MAX_DISPLAY = 6   # 트랙당 6등까지만


def format_frames(f) -> str:
    """frames → 'MM:SS.cc' (60fps 가정)."""
    sec = float(f) / 60.0
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def run_ranking_screen(screen, clock, device, *, highlight_id: int = None) -> str:
    """진입 시 맵 선택 → 그 맵의 랭킹. 'menu' / 'quit' 반환."""
    bgm.play("Ranking")
    # 먼저 맵 선택 (취소 시 메뉴 복귀) — Main Menu BGM 임시 전환됐다가 다시 Ranking 으로
    from ui.map_select import run_map_select
    r = run_map_select(screen, clock, device)
    if r == "quit":
        return "quit"
    if r == "cancelled":
        return "menu"
    # r == "selected" — session.current_map 갱신됨
    bgm.play("Ranking")   # map_select 가 Main Menu 로 바꿨을 수 있어 복원

    db = RankingDB()
    track_name = session.current_map

    title_font = fonts.body(64)
    sub_font = fonts.body(28)
    header_font = fonts.body(24)
    body_font = fonts.body(22)
    hint_font = fonts.body(18)

    sort_idx = 0

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"

        device.update_nav_state()
        if device.nav_cancel():
            return "menu"
        if device.nav_left():
            sort_idx = (sort_idx - 1) % len(SORT_OPTIONS)
        if device.nav_right():
            sort_idx = (sort_idx + 1) % len(SORT_OPTIONS)

        sort_label, sort_key = SORT_OPTIONS[sort_idx]
        records = db.top(n=MAX_DISPLAY, sort_by=sort_key, map_name=track_name)

        screen.fill(_BG_YELLOW)

        ts = title_font.render("랭킹", True, _TITLE_RED)
        screen.blit(ts, ts.get_rect(center=(WIDTH // 2, 55)))

        sub = sub_font.render(f"맵: {track_name}", True, _TXT_DARK)
        screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 105)))

        sort_surf = header_font.render(f"<  정렬: {sort_label}  >", True, _TXT_DARK)
        screen.blit(sort_surf, sort_surf.get_rect(center=(WIDTH // 2, 155)))

        col_xs = [180, 360, 740, 1000]
        headers = ["#", "닉네임", "최단 랩", "평균 랩"]
        for x, h in zip(col_xs, headers):
            screen.blit(header_font.render(h, True, _TXT_DARK), (x, 200))

        if not records:
            no = body_font.render(
                f"'{track_name}' 트랙 기록이 없습니다. 솔로 주행으로 첫 기록을 만들어보세요!",
                True, _TXT_DARK,
            )
            screen.blit(no, no.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        y_start = 245
        for i, row in enumerate(records):
            nickname, _total_f, best_f, avg_f, _created, _mp = row
            y = y_start + i * 38
            cells = [
                f"{i + 1}",
                nickname,
                format_frames(best_f),
                format_frames(avg_f),
            ]
            color = _TXT_TOP3 if i < 3 else _TXT_DARK
            for x, c in zip(col_xs, cells):
                screen.blit(body_font.render(c, True, color), (x, y))

        hint = hint_font.render(
            "좌/우: 정렬 변경     ESC / B: 메뉴로 돌아가기",
            True, _HINT,
        )
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 30)))

        pygame.display.flip()
        clock.tick(FPS)
