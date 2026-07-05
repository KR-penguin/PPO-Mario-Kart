# ui/solo_result.py
"""Solo 완주 결과 화면. 최단 랩/평균 랩 + 순위. R 재시도, ESC 메뉴.
lap 수는 LAPS_TO_WIN 에 따름."""
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from ui import fonts


_BG = (255, 255, 255)
_TITLE = (0, 170, 255)
_DARK = (40, 40, 40)


def _fmt(f) -> str:
    sec = float(f) / 60.0
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def run_solo_result(screen, clock, device, *, nickname: str,
                    total_frames: int, best_lap: int, avg_lap: float,
                    rank_total: int | None = None,
                    total_records: int | None = None) -> str:
    """결과 화면 — 총 시간은 평균 × 5 라 표시 안 함, 최단/평균 랩만.
    total_frames 인자는 DB 저장 호환 위해 유지 (호출 측에서 db.insert 에 사용)."""
    """반환: 'retry' / 'menu' / 'quit'."""
    title_font = fonts.body(80)
    name_font = fonts.body(40)
    label_font = fonts.body(28)
    value_font = fonts.body(48)
    hint_font = fonts.body(20)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            # R 키 단독 retry (키보드 사용자 편의)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                return "retry"

        device.update_nav_state()
        # A / Enter / Space = retry, B / ESC = menu (일반 UX)
        if device.nav_confirm():
            return "retry"
        if device.nav_cancel():
            return "menu"

        screen.fill(_BG)

        ts = title_font.render("완주!", True, _TITLE)
        screen.blit(ts, ts.get_rect(center=(WIDTH // 2, 80)))

        ns = name_font.render(nickname, True, _DARK)
        screen.blit(ns, ns.get_rect(center=(WIDTH // 2, 160)))

        labels = ["최단 랩", "평균 랩"]
        values = [_fmt(best_lap), _fmt(avg_lap)]
        col_x = [WIDTH // 3, 2 * WIDTH // 3]

        for x, lbl, val in zip(col_x, labels, values):
            ls = label_font.render(lbl, True, _DARK)
            vs = value_font.render(val, True, _TITLE)
            screen.blit(ls, ls.get_rect(center=(x, 280)))
            screen.blit(vs, vs.get_rect(center=(x, 340)))

        if rank_total is not None and total_records is not None:
            rank_text = f"순위:  #{rank_total} / {total_records}"
            rs = label_font.render(rank_text, True, _DARK)
            screen.blit(rs, rs.get_rect(center=(WIDTH // 2, 440)))

        hint = hint_font.render(
            "R / Enter / A: 재시도     ESC / B: 메인 메뉴",
            True, _DARK,
        )
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 40)))

        pygame.display.flip()
        clock.tick(FPS)
