# rendering/celebration.py
"""승리/패배 이펙트.
- style="victory": 168 confetti 입자 + 펄스 글자 + 가장자리 깜빡임
- style="defeat":  어두운 오버레이 + 정적 글자

GameRenderer 가 overlay["celebration"] 로 받아 update_and_draw 호출.
"""
import math
import random
import pygame

from config.ui import WIDTH, HEIGHT
from ui import fonts


PARTICLE_COUNT = 160
PARTICLE_GRAVITY = 0.25
PARTICLE_LIFE = 200
DURATION_FRAMES = 180

CONFETTI_COLORS = [
    (255, 80, 80), (80, 200, 255), (255, 220, 60),
    (130, 255, 130), (255, 150, 220), (200, 130, 255),
]


class _Particle:
    __slots__ = ("x", "y", "vx", "vy", "color", "life", "size", "rot", "vrot")

    def __init__(self):
        self.x = random.uniform(0, WIDTH)
        self.y = random.uniform(-100, -10)
        self.vx = random.uniform(-2.0, 2.0)
        self.vy = random.uniform(2.0, 5.0)
        self.color = random.choice(CONFETTI_COLORS)
        self.life = random.randint(int(PARTICLE_LIFE * 0.6), PARTICLE_LIFE)
        self.size = random.randint(5, 10)
        self.rot = random.uniform(0, 360)
        self.vrot = random.uniform(-8, 8)

    def update(self):
        self.vy += PARTICLE_GRAVITY
        self.x += self.vx
        self.y += self.vy
        self.rot += self.vrot
        self.life -= 1

    def draw(self, surf):
        alpha = max(0, min(255, int(255 * (self.life / PARTICLE_LIFE))))
        s = pygame.Surface((self.size, self.size), pygame.SRCALPHA)
        s.fill((*self.color, alpha))
        rotated = pygame.transform.rotate(s, self.rot)
        rect = rotated.get_rect(center=(int(self.x), int(self.y)))
        surf.blit(rotated, rect)


class Celebration:
    def __init__(self):
        self.particles: list = []
        self.frames_left = 0
        self.label = ""
        self.label_color = (255, 255, 255)
        self.style = "victory"

    def start(self, label: str = "YOU WIN!", color=(80, 240, 130), style: str = "victory"):
        self.style = style
        self.label = label
        self.label_color = color
        self.frames_left = DURATION_FRAMES
        self.particles = [_Particle() for _ in range(PARTICLE_COUNT)] if style == "victory" else []

    @property
    def active(self) -> bool:
        return self.frames_left > 0

    def update_and_draw(self, screen: pygame.Surface):
        if not self.active:
            return
        self.frames_left -= 1
        if self.style == "victory":
            self._draw_victory(screen)
        else:
            self._draw_defeat(screen)

    def _draw_victory(self, screen):
        if self.frames_left % 16 < 8:
            border = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            pygame.draw.rect(border, (*self.label_color, 60), border.get_rect(), 20)
            screen.blit(border, (0, 0))

        for p in self.particles:
            p.update()
            if p.life > 0:
                p.draw(screen)

        scale = 1.0 + 0.10 * math.sin(self.frames_left * 0.25)
        font_size = int(140 * scale)
        big = fonts.title(font_size)
        text_surf = big.render(self.label, True, self.label_color)
        rect = text_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            o = big.render(self.label, True, (0, 0, 0))
            screen.blit(o, rect.move(dx, dy))
        screen.blit(text_surf, rect)

    def _draw_defeat(self, screen):
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 130))
        screen.blit(dim, (0, 0))

        big = fonts.title(110)
        text_surf = big.render(self.label, True, self.label_color)
        rect = text_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            o = big.render(self.label, True, (0, 0, 0))
            screen.blit(o, rect.move(dx, dy))
        screen.blit(text_surf, rect)
