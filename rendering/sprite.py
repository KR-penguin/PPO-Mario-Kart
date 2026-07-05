# rendering/sprite.py
"""차 sprite 로딩 + 캐시.
- COLOR_TO_CAR_IMAGE 매핑에 있으면 PNG 로드 + scale
- 없으면 코드로 그린 fallback sprite

PLAYER_COLOR (default) 와 session 의 car_color (사용자 선택) 가 같이 존재.
사용자 차 그릴 때는 session.car_color 를 직접 참조 (renderer/minimap 측).
"""
import os
import pygame

from config.game import CAR_WIDTH, CAR_HEIGHT

PLAYER_COLOR = (220, 30, 30)    # 디폴트 — 마리오 (session 미선택 시 fallback)
CAR_SIZE = (CAR_WIDTH, CAR_HEIGHT)

# 캐릭터 PNG 가 보통 정사각형이라 가로:세로 강제 scale 하면 짜부러짐.
# CAR_MAX_DIM 을 가장 큰 축으로 고정 + 비율 유지해서 scale.
CAR_MAX_DIM = max(CAR_WIDTH, CAR_HEIGHT)

CAR_IMAGE_DIR = os.path.join("assets", "cars")
# 색 → 캐릭터 PNG. game.session.CAR_OPTIONS 와 동기화 필요.
COLOR_TO_CAR_IMAGE = {
    (220, 30, 30):    "mario.png",
    (40, 180, 60):    "luigi.png",
    (180, 230, 100):  "yoshi.png",
    (255, 150, 200):  "peach.png",
    (240, 180, 40):   "boswer.png",   # 파일명 그대로 ('bowser' 가 아니라 'boswer')
}


def load_car_image(filename, max_dim: int = CAR_MAX_DIM):
    """PNG 원본 비율 유지하며 가장 큰 축이 max_dim 이 되도록 scale."""
    path = os.path.join(CAR_IMAGE_DIR, filename)
    img = pygame.image.load(path).convert_alpha()
    w, h = img.get_size()
    scale = max_dim / max(w, h)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return pygame.transform.smoothscale(img, (new_w, new_h))


def make_car_sprite(color, size=CAR_SIZE):
    """Fallback top-down sprite: 본체 + 윈드실드 + 바퀴 + 헤드라이트."""
    w, h = size
    surf = pygame.Surface(size, pygame.SRCALPHA)
    wheel_color = (30, 30, 30)
    ww, wh = 6, 4
    pygame.draw.rect(surf, wheel_color, (3, 0, ww, wh))
    pygame.draw.rect(surf, wheel_color, (3, h - wh, ww, wh))
    pygame.draw.rect(surf, wheel_color, (w - 3 - ww, 0, ww, wh))
    pygame.draw.rect(surf, wheel_color, (w - 3 - ww, h - wh, ww, wh))

    pygame.draw.rect(surf, color, pygame.Rect(0, 3, w, h - 6), border_radius=4)

    darker = tuple(max(0, c - 90) for c in color)
    pygame.draw.rect(surf, darker, pygame.Rect(int(w * 0.55), 5, int(w * 0.22), h - 10),
                     border_radius=2)
    pygame.draw.circle(surf, (255, 255, 200), (w - 2, 5), 2)
    pygame.draw.circle(surf, (255, 255, 200), (w - 2, h - 5), 2)
    pygame.draw.circle(surf, (180, 30, 30), (2, 5), 2)
    pygame.draw.circle(surf, (180, 30, 30), (2, h - 5), 2)
    return surf


class SpriteCache:
    """색 → 차 sprite. PNG 매핑이 있으면 PNG, 없으면 fallback."""
    def __init__(self):
        self._cache: dict = {}

    def get(self, color):
        key = tuple(color)
        sprite = self._cache.get(key)
        if sprite is not None:
            return sprite
        img_name = COLOR_TO_CAR_IMAGE.get(key)
        if img_name is not None:
            try:
                sprite = load_car_image(img_name)
            except (pygame.error, FileNotFoundError) as e:
                print(f"[sprite] {img_name} 로드 실패 → fallback: {e}")
                sprite = make_car_sprite(color)
        else:
            sprite = make_car_sprite(color)
        self._cache[key] = sprite
        return sprite
