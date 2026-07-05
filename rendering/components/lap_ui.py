# rendering/components/lap_ui.py
"""LapCounter (좌상단 상시) + LapPopup (상단 중앙 fade)."""
import pygame

from config.ui import WIDTH
from ui import fonts


class LapCounter:
    """좌상단 'X/5 바퀴'. show_overlay 와 무관, 항상 표시. 한글이라 body 폰트."""
    def draw(self, screen, overlay: dict):
        lap = overlay.get("lap_count")
        if lap is None:
            return
        total = overlay.get("laps_total", 5)
        text = f"{lap}/{total}바퀴"
        font = fonts.body(40)
        surf = font.render(text, True, (255, 255, 255))
        bg = pygame.Surface((surf.get_width() + 24, surf.get_height() + 12), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 180))
        screen.blit(bg, (10, 10))
        screen.blit(surf, (22, 16))


class LapPopup:
    """Lap 통과 직후 상단 중앙 popup (한글 + lap 시간). alpha fade.
    LapCounter (좌상단) / Minimap (우상단) 둘 다 안 가리는 중앙 영역.
    """
    def draw(self, screen, overlay: dict):
        text = overlay.get("lap_popup")
        if not text:
            return
        alpha_norm = overlay.get("lap_popup_alpha", 1.0)
        if alpha_norm <= 0:
            return
        font = fonts.body(60)
        surf = font.render(text, True, (255, 230, 60))
        surf.set_alpha(int(255 * alpha_norm))
        rect = surf.get_rect(midtop=(WIDTH // 2, 30))
        bg = pygame.Surface((rect.width + 60, rect.height + 24), pygame.SRCALPHA)
        bg.fill((0, 0, 0, int(180 * alpha_norm)))
        screen.blit(bg, (rect.x - 30, rect.y - 12))
        screen.blit(surf, rect)
