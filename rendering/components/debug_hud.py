# rendering/components/debug_hud.py
"""디버그 HUD — F1 토글. frames / reward / cells / speed / angle / pos.
좌상단(LapCounter) 바로 아래에 작은 글씨로.
"""
import pygame

from ui import fonts


class DebugHud:
    def __init__(self):
        self.font = fonts.body(14)

    def draw(self, screen, car, overlay: dict):
        lines = []
        if overlay:
            if "frames" in overlay:
                lines.append(f"frame:  {overlay['frames']}")
            if "total_reward" in overlay:
                lines.append(f"reward: {overlay['total_reward']:+.2f}")
            if "visited_cells" in overlay:
                lines.append(f"cells:  {len(overlay['visited_cells'])}")
        lines.append(f"speed:  {car.speed:+.2f}")
        lines.append(f"angle:  {car.angle:6.1f}")
        lines.append(f"x,y:    {car.x:.0f}, {car.y:.0f}")
        lines.append("F1: toggle overlay")

        # LapCounter 가 (10, 10)~(약 250, 65) 차지. 그 아래로.
        y = 80
        for line in lines:
            surf = self.font.render(line, True, (255, 255, 255))
            bg = pygame.Surface((surf.get_width() + 6, surf.get_height() + 2), pygame.SRCALPHA)
            bg.fill((0, 0, 0, 160))
            screen.blit(bg, (6, y - 1))
            screen.blit(surf, (8, y))
            y += surf.get_height() + 2
