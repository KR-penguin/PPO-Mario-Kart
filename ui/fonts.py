# ui/fonts.py
"""폰트 로딩 + 크기별 캐시.

- title(size) → SuperBrigadeHalftone-Jpax7.otf (메인 제목 — 영문 한정)
- body(size)  → VITRO CORE OTF.otf (본문, 한글 지원)

SuperBrigade 폰트는 한글 글리프 없음 → 한글 텍스트는 body() 만 사용.
"""
import os
import pygame


# 폰트 경로
_TITLE_FONT_PATH = os.path.join("assets", "fonts", "SuperBrigadeHalftone-Jpax7.otf")
_BODY_FONT_PATH  = os.path.join("assets", "fonts", "VITRO CORE OTF.otf")

# (path, size) → Font 캐시
_FONT_CACHE: dict = {}


def _load(path: str, size: int) -> pygame.font.Font:
    key = (path, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    if os.path.isfile(path):
        try:
            font = pygame.font.Font(path, size)
        except pygame.error as e:
            print(f"[fonts] {path} 로드 실패 → SysFont fallback: {e}")
            font = pygame.font.SysFont("Malgun Gothic", size, bold=True)
    else:
        print(f"[fonts] {path} 없음 → SysFont fallback")
        font = pygame.font.SysFont("Malgun Gothic", size, bold=True)
    _FONT_CACHE[key] = font
    return font


def title(size: int) -> pygame.font.Font:
    """메인 타이틀용 영문 디스플레이 폰트 (한글 불가)."""
    return _load(_TITLE_FONT_PATH, size)


def body(size: int) -> pygame.font.Font:
    """본문/한글 지원 폰트 (VITRO CORE)."""
    return _load(_BODY_FONT_PATH, size)
