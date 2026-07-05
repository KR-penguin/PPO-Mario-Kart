# ui/button.py
"""평행사변형 버튼 (30° skew).

Why 평행사변형: 사용자가 직사각형 대신 동적인 느낌의 버튼 원함.
한 polygon 4점으로 그리고, 글자는 가운데 정렬.

상태: idle / hover / pressed. hover/selected (메뉴 키보드 네비) 둘 다 같은 색.
클릭: 마우스 또는 메뉴 navigator 가 .activate() 호출.
"""
import math
import pygame
from typing import Callable, Optional


SKEW_DEG = 30  # 평행사변형 기울기 (degree)


class ParallelogramButton:
    def __init__(
        self,
        center_xy: tuple,
        size: tuple,
        label: str,
        font: pygame.font.Font,
        on_click: Optional[Callable[[], None]] = None,
        idle_color=(0, 170, 255),       # 하늘 (#00AAFF) — 흰 배경 대비
        hover_color=(0, 120, 200),      # 어두운 하늘 — 호버/포커스
        pressed_color=(0, 80, 150),
        label_color=(255, 255, 255),    # 흰 라벨 (하늘 버튼 위 가독)
        border_color=(0, 60, 120),
    ):
        self.cx, self.cy = center_xy
        self.w, self.h = size
        self.label = label
        self.font = font
        self.on_click = on_click

        self.idle_color = idle_color
        self.hover_color = hover_color
        self.pressed_color = pressed_color
        self.label_color = label_color
        self.border_color = border_color

        self.hovered = False
        self.pressed = False

        # 평행사변형 4점: 위 변/아래 변 평행, 좌/우 변이 30° 기울어짐.
        # skew offset = h * tan(skew_deg). 위 변이 오른쪽으로 offset 만큼 이동.
        self._skew = int(self.h * math.tan(math.radians(SKEW_DEG)) / 2)

    @property
    def polygon(self):
        """현재 중심 기준 4점 좌표 리스트 (시계방향)."""
        cx, cy, w, h, sk = self.cx, self.cy, self.w, self.h, self._skew
        return [
            (cx - w // 2 + sk, cy - h // 2),   # 좌상 (오른쪽으로 sk 이동)
            (cx + w // 2 + sk, cy - h // 2),   # 우상
            (cx + w // 2 - sk, cy + h // 2),   # 우하
            (cx - w // 2 - sk, cy + h // 2),   # 좌하
        ]

    def contains_point(self, x: int, y: int) -> bool:
        """polygon hit-test (마우스 hover/click 용)."""
        poly = self.polygon
        # Ray-casting (simple)
        inside = False
        j = len(poly) - 1
        for i in range(len(poly)):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
                inside = not inside
            j = i
        return inside

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.contains_point(*event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.contains_point(*event.pos):
                self.pressed = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was_pressed = self.pressed
            self.pressed = False
            if was_pressed and self.contains_point(*event.pos):
                self.activate()

    def activate(self):
        """프로그램 측에서 직접 발동 (키보드/게임패드 메뉴 네비)."""
        if self.on_click is not None:
            self.on_click()

    def draw(self, screen: pygame.Surface, selected: bool = False):
        poly = self.polygon
        if self.pressed:
            color = self.pressed_color
        elif self.hovered or selected:
            color = self.hover_color
        else:
            color = self.idle_color

        pygame.draw.polygon(screen, color, poly)
        pygame.draw.polygon(screen, self.border_color, poly, 3)

        # 라벨 가운데
        label_surf = self.font.render(self.label, True, self.label_color)
        rect = label_surf.get_rect(center=(self.cx, self.cy))
        screen.blit(label_surf, rect)
