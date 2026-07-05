# rendering/sprite.py
"""차 sprite 로딩 + 캐시.
- COLOR_TO_CAR_IMAGE 매핑에 있으면 PNG 로드 + scale
- 없으면 코드로 그린 fallback sprite
"""
import os
import pygame

from config.game import CAR_WIDTH, CAR_HEIGHT

PLAYER_COLOR = (50, 130, 255)
CAR_SIZE = (CAR_WIDTH, CAR_HEIGHT)

CAR_IMAGE_DIR = os.path.join("assets", "cars")
COLOR_TO_CAR_IMAGE = {
    (50, 130, 255):  "blue_car.png",
    (255, 220, 30):  "yellow_car.png",
    (240, 240, 240): "white_car.png",
    (30, 30, 30):    "black_car.png",
}


def load_car_image(filename, size=CAR_SIZE):
    path = os.path.join(CAR_IMAGE_DIR, filename)
    img = pygame.image.load(path).convert_alpha()
    return pygame.transform.smoothscale(img, size)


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
