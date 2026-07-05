# ui/fonts.py
"""폰트 로딩 + 크기별 캐시.

사용자 요청으로 **모든 텍스트가 SuperBrigadeHalftone-Jpax7.otf 단일 폰트**.
title() / body() 둘 다 같은 폰트 — 호출부 변경 없이 통일.

로드 실패 시 시스템 기본(Consolas) 폰트로 폴백.
주의: SuperBrigadeHalftone 폰트는 한글 글리프 미포함 가능 → 한글 텍스트는 깨질 수 있음.
"""
import os
import pygame


# 단일 폰트 경로
_FONT_PATH = os.path.join(
    "assets", "fonts", "SuperBrigadeHalftone-Jpax7.otf"
)

# 크기별 캐시
_FONT_CACHE: dict = {}


def _load(size: int) -> pygame.font.Font:
    if size not in _FONT_CACHE:
        if os.path.isfile(_FONT_PATH):
            try:
                _FONT_CACHE[size] = pygame.font.Font(_FONT_PATH, size)
            except pygame.error as e:
                print(f"[fonts] {_FONT_PATH} 로드 실패 → SysFont fallback: {e}")
                _FONT_CACHE[size] = pygame.font.SysFont("Consolas", size, bold=True)
        else:
            print(f"[fonts] {_FONT_PATH} 없음 → SysFont fallback")
            _FONT_CACHE[size] = pygame.font.SysFont("Consolas", size, bold=True)
    return _FONT_CACHE[size]


def title(size: int) -> pygame.font.Font:
    return _load(size)


def body(size: int) -> pygame.font.Font:
    return _load(size)
