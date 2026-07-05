# rendering/components/rankings.py
"""6인전 순위 UI — 실시간 LiveRanking (HUD) + 종료 후 RankTable (오버레이).

overlay 의 "ranking" 키에 list[(rank_int, name, color, lap, progress, is_player,
finished_frame)] dict 가 들어오면 LiveRanking 이 우상단 minimap 아래 표시.
overlay 의 "rank_table" 키가 들어오면 RankTable 이 전체 화면 결과 표시.

flicker 방지: 두 컴포넌트 모두 단일 render pass 안에서 호출되어
별도 pygame.display.flip 호출이 없도록 한다.
"""
import pygame

from config.ui import WIDTH, HEIGHT, MINIMAP_SIZE
from config.game import LAPS_TO_WIN
from ui import fonts


class LiveRanking:
    """우상단 미니맵 아래 6명 순위 list. countdown / show_result 동안은 호출 측이 스킵."""

    def draw(self, screen, ranking: list):
        if not ranking:
            return
        font = fonts.body(18)
        row_h = 24
        pad_x = 8
        pad_y = 6
        n = len(ranking)
        box_w = 240
        box_h = pad_y * 2 + row_h * n

        x = WIDTH - box_w - 10
        # minimap (10, MINIMAP_SIZE+10) 아래 약간 띄우고
        y = 10 + MINIMAP_SIZE + 8

        bg = pygame.Surface((box_w, box_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 175))
        screen.blit(bg, (x, y))

        for i, info in enumerate(ranking):
            rank = info["rank"]
            name = info["name"]
            color = info["color"]
            lap = info["lap"]
            is_player = info["is_player"]
            finished = info.get("finished", False)

            ry = y + pad_y + i * row_h

            # 색 dot
            pygame.draw.circle(screen, color, (x + pad_x + 6, ry + row_h // 2), 6)
            pygame.draw.circle(screen, (20, 20, 20), (x + pad_x + 6, ry + row_h // 2), 6, 1)

            # 텍스트
            marker = "★ " if is_player else "  "
            lap_text = "✓" if finished else f"{lap}/{LAPS_TO_WIN}"
            text_color = (255, 230, 80) if is_player else (230, 230, 230)
            line = f"{rank}.{marker}{name}  {lap_text}"
            surf = font.render(line, True, text_color)
            screen.blit(surf, (x + pad_x + 20, ry + (row_h - surf.get_height()) // 2))


class RankTable:
    """경주 종료 후 전체 화면 순위표. _draw_result 의 별도 flip 을 대체해
    단일 render pass 안에서 그려지도록 한다.

    payload (overlay['rank_table']) 형식:
      {
        "player_rank": int,
        "rows": [
          {"rank":1, "name":"...", "color":(r,g,b),
           "is_player":bool, "finished":bool, "finished_frame":int|None,
           "lap":int},
          ...
        ],
      }
    """

    def draw(self, screen, payload: dict):
        title_font = fonts.body(56)
        row_font = fonts.body(28)

        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        screen.blit(overlay, (0, 0))

        player_rank = payload["player_rank"]
        if player_rank == 1:
            head_text = "1위 — 승리!"
            head_color = (60, 220, 100)
        else:
            head_text = f"{player_rank}위"
            head_color = (220, 220, 80)
        head = title_font.render(head_text, True, head_color)
        screen.blit(head, head.get_rect(center=(WIDTH // 2, 70)))

        rows = payload["rows"]
        base_y = 140
        for row in rows:
            rank = row["rank"]
            i = rank - 1
            bg_rect = pygame.Rect(WIDTH // 2 - 280, base_y + i * 60, 560, 50)
            bg_col = (80, 30, 30) if row["is_player"] else (40, 0, 0)
            pygame.draw.rect(screen, bg_col, bg_rect, border_radius=8)

            # 색 dot
            pygame.draw.circle(screen, row["color"],
                               (bg_rect.x + 22, bg_rect.centery), 9)
            pygame.draw.circle(screen, (20, 20, 20),
                               (bg_rect.x + 22, bg_rect.centery), 9, 1)

            marker = "★" if row["is_player"] else "  "
            if row["finished"] and row.get("finished_frame") is not None:
                f = row["finished_frame"]
                time_s = f"{f}f ({f/60:.2f}s)"
            else:
                time_s = f"미완 ({row['lap']}/{LAPS_TO_WIN}랩)"
            line = f"{rank}위  {marker} {row['name']}  —  {time_s}"
            text = row_font.render(line, True, (255, 235, 60))
            screen.blit(text, text.get_rect(midleft=(bg_rect.x + 42, bg_rect.centery)))

        hint = fonts.body(20).render(
            "R / B: 재시작     ESC / Start: 메뉴", True, (220, 220, 220))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 30)))
