# rendering/celebration.py
"""승리/패배 이펙트.
- style="victory": 168 confetti 입자 + 트로피 + 펄스 글자 + 가장자리 깜빡임
- style="defeat":  어두운 오버레이 + 정적 글자

GameRenderer 가 overlay["celebration"] 로 받아 update_and_draw 호출.
"""
import math
import os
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

TROPHY_PATH = os.path.join("assets", "ui", "trophy.png")
TROPHY_DISPLAY_SIZE = 240   # 원본 740 → 240 으로 축소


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
        self._trophy: pygame.Surface | None = None   # lazy load (display 필요)

    def _load_trophy(self) -> pygame.Surface | None:
        """첫 victory draw 시 한 번만. 파일 없으면 None — 트로피 그리기 스킵."""
        if self._trophy is not None:
            return self._trophy
        try:
            img = pygame.image.load(TROPHY_PATH).convert_alpha()
            self._trophy = pygame.transform.smoothscale(
                img, (TROPHY_DISPLAY_SIZE, TROPHY_DISPLAY_SIZE)
            )
        except (pygame.error, FileNotFoundError) as e:
            print(f"[celebration] trophy.png 로드 실패 → 트로피 생략: {e}")
            self._trophy = pygame.Surface((1, 1), pygame.SRCALPHA)   # sentinel
        return self._trophy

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

        # 트로피 — 부드러운 펄스 (2%), 글자 위쪽에 배치.
        # 펄스 진폭이 크면 매 frame smoothscale 결과가 픽셀 단위로 이동해서 "깜빡임"
        # 으로 인식 → 2% 로 줄임.
        trophy = self._load_trophy()
        if trophy is not None and trophy.get_width() > 1:
            trophy_scale = 1.0 + 0.02 * math.sin(self.frames_left * 0.12)
            tw = int(TROPHY_DISPLAY_SIZE * trophy_scale)
            th = int(TROPHY_DISPLAY_SIZE * trophy_scale)
            scaled = pygame.transform.smoothscale(trophy, (tw, th))
            t_rect = scaled.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 180))
            screen.blit(scaled, t_rect)

        # 글자 — 부드러운 펄스 (4%). 큰 변동은 글자 size 자체가 변하면서 anti-aliasing
        # 이 frame 마다 다르게 → 깜빡임. 4% 가 안정 + 살아있는 느낌의 트레이드오프.
        scale = 1.0 + 0.04 * math.sin(self.frames_left * 0.12)
        font_size = int(140 * scale)
        big = fonts.body(font_size)
        text_surf = big.render(self.label, True, self.label_color)
        rect = text_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 40))   # 트로피 아래로
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            o = big.render(self.label, True, (0, 0, 0))
            screen.blit(o, rect.move(dx, dy))
        screen.blit(text_surf, rect)

    def _draw_defeat(self, screen):
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 130))
        screen.blit(dim, (0, 0))

        big = fonts.body(110)   # 한글 가능
        text_surf = big.render(self.label, True, self.label_color)
        rect = text_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            o = big.render(self.label, True, (0, 0, 0))
            screen.blit(o, rect.move(dx, dy))
        screen.blit(text_surf, rect)
