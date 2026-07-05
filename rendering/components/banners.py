# rendering/components/banners.py
"""화면 가운데 큰 글자 banner — Countdown / ResultBanner.
Celebration 과 우선순위: celebration > result > countdown (둘 다 동시에 안 뜸).
"""
import pygame

from config.ui import WIDTH, HEIGHT
from ui import fonts


class Countdown:
    """'3'/'2'/'1' 노랑, 'Go!' 녹색. 가운데 + 반투명 배경."""
    def draw(self, screen, text: str):
        color = (60, 220, 100) if text == "Go!" else (255, 220, 60)
        font = fonts.body(140)
        surf = font.render(text, True, color)
        cx, cy = WIDTH // 2, HEIGHT // 2
        rect = surf.get_rect(center=(cx, cy))
        bg = pygame.Surface((rect.width + 80, rect.height + 40), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 180))
        screen.blit(bg, (cx - bg.get_width() // 2, cy - bg.get_height() // 2))
        screen.blit(surf, rect)


class ResultBanner:
    """celebration 끝난 후 'YOU WIN!' / 'AI WINS!' + 'Press R to restart' 안내."""
    def draw(self, screen, result: str):
        if result == "user":
            text, color = "YOU WIN!", (60, 220, 100)
        elif result == "ai":
            text, color = "AI WINS!", (220, 70, 70)
        else:
            return

        big = fonts.body(72)
        small = fonts.body(20)
        main_surf = big.render(text, True, color)
        hint_surf = small.render("Press R to restart", True, (240, 240, 240))

        cx, cy = WIDTH // 2, HEIGHT // 2
        main_rect = main_surf.get_rect(center=(cx, cy - 20))
        hint_rect = hint_surf.get_rect(center=(cx, cy + 50))

        bg_w = max(main_rect.width, hint_rect.width) + 80
        bg_h = (hint_rect.bottom - main_rect.top) + 40
        bg = pygame.Surface((bg_w, bg_h), pygame.SRCALPHA)
        bg.fill((0, 0, 0, 200))
        screen.blit(bg, (cx - bg.get_width() // 2, main_rect.top - 20))
        screen.blit(main_surf, main_rect)
        screen.blit(hint_surf, hint_rect)
