# rendering/renderer.py
"""GameRenderer — 컴포넌트 list 를 호출하는 얇은 orchestrator.

매 프레임 순서:
  1) display 초기화 (lazy)
  2) 트랙 blit (카메라 = 사용자 차 중심)
  3) 드리프트 자국 (SkidMarks)
  4) event 처리 (QUIT, F1)
  5) F1=ON 이면 Coverage overlay + Sensor (raycast)
  6) opponents 차 → 사용자 차 (사용자가 위에 오게)
  7) 항상 표시: Minimap, LapCounter, LapPopup
  8) F1=ON 이면 DebugHud
  9) celebration > result > countdown 우선순위 (한 번만)
  10) pygame.display.flip + clock.tick
"""
import math
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from config.game import RAY_SPREAD, RAY_COUNT, MAX_RAY_LEN

from rendering.effects import SkidMarks
from rendering.sprite import SpriteCache, PLAYER_COLOR
from rendering.components import (
    Minimap, LapCounter, LapPopup, DebugHud, Countdown, ResultBanner,
)


class GameRenderer:
    def __init__(self):
        self.screen = None
        self.clock = None
        self.show_overlay = False   # F1 토글

        self.skid_marks = SkidMarks()
        self.sprites = SpriteCache()

        # 컴포넌트 인스턴스 (상태 없는 것은 매번 새로 만들 필요 X)
        self.minimap = Minimap()
        self.lap_counter = LapCounter()
        self.lap_popup = LapPopup()
        self.debug_hud = DebugHud()
        self.countdown = Countdown()
        self.result_banner = ResultBanner()

    # -------- 초기화 --------
    def init_pygame(self):
        if self.screen is not None:
            return
        if not pygame.get_init():
            pygame.init()
        existing = pygame.display.get_surface()
        if existing is not None:
            self.screen = existing
        else:
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
            pygame.display.set_caption("Racing RL")
        self.clock = pygame.time.Clock()

    # -------- 메인 렌더 --------
    def render(self, car, track, sensors=None, overlay: dict | None = None, opponents=None):
        self.init_pygame()
        track.load()

        cam_x = car.x - (WIDTH / 2)
        cam_y = car.y - (HEIGHT / 2)

        # 1) 트랙
        self.screen.fill((30, 30, 30))
        self.screen.blit(track.surface, (int(-cam_x), int(-cam_y)))

        # 2) 드리프트 자국
        self.skid_marks.maybe_add(car)
        if opponents:
            for opp_car, _ in opponents:
                self.skid_marks.maybe_add(opp_car)
        self.skid_marks.draw(self.screen, cam_x, cam_y, WIDTH, HEIGHT)

        # 3) 이벤트 처리
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                self.show_overlay = not self.show_overlay

        # 4) 디버그 overlay: coverage + sensor
        if self.show_overlay and overlay and overlay.get("visited_cells"):
            self._draw_coverage(overlay, cam_x, cam_y)
        if self.show_overlay and sensors:
            self._draw_sensors(car, sensors, cam_x, cam_y)

        # 5) 차들 (opponents → user 순서로 사용자가 위에)
        if opponents:
            for opp_car, opp_color in opponents:
                self._blit_car(opp_car, opp_color, cam_x, cam_y)
        self._blit_car(car, PLAYER_COLOR, cam_x, cam_y)

        # 6) 게임 essential UI
        self.minimap.draw(self.screen, car, track, opponents)
        if overlay:
            self.lap_counter.draw(self.screen, overlay)
            self.lap_popup.draw(self.screen, overlay)

        # 7) 디버그 HUD (F1)
        if self.show_overlay:
            self.debug_hud.draw(self.screen, car, overlay or {})

        # 8) banner 우선순위: celebration > result > countdown
        if overlay and overlay.get("celebration") and overlay["celebration"].active:
            overlay["celebration"].update_and_draw(self.screen)
        elif overlay and overlay.get("result"):
            self.result_banner.draw(self.screen, overlay["result"])
        elif overlay and overlay.get("countdown"):
            self.countdown.draw(self.screen, overlay["countdown"])

        pygame.display.flip()
        self.clock.tick(FPS)

    # -------- private helpers --------
    def _blit_car(self, car, color, cam_x, cam_y):
        sprite = self.sprites.get(color)
        rotated = pygame.transform.rotate(sprite, car.angle)
        rect = rotated.get_rect(center=(int(car.x - cam_x), int(car.y - cam_y)))
        self.screen.blit(rotated, rect.topleft)

    def _draw_coverage(self, overlay, cam_x, cam_y):
        cell_size = overlay.get("cell_size", 32)
        cov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for cx, cy in overlay["visited_cells"]:
            sx = int(cx * cell_size - cam_x)
            sy = int(cy * cell_size - cam_y)
            if -cell_size < sx < WIDTH and -cell_size < sy < HEIGHT:
                pygame.draw.rect(cov, (60, 200, 80, 70), (sx, sy, cell_size, cell_size))
        self.screen.blit(cov, (0, 0))

    def _draw_sensors(self, car, sensors, cam_x, cam_y):
        start_angle = car.angle - (RAY_SPREAD / 2)
        step = RAY_SPREAD / (RAY_COUNT - 1) if RAY_COUNT > 1 else 0
        for i, dist_norm in enumerate(sensors):
            angle_rad = math.radians(start_angle + (i * step))
            dist = dist_norm * MAX_RAY_LEN
            ex = car.x + math.cos(angle_rad) * dist
            ey = car.y - math.sin(angle_rad) * dist
            pygame.draw.line(
                self.screen, (255, 255, 0),
                (int(car.x - cam_x), int(car.y - cam_y)),
                (int(ex - cam_x), int(ey - cam_y)), 1,
            )

    # -------- lifecycle --------
    def pump_events(self):
        pygame.event.pump()

    def close(self):
        if self.screen is not None:
            pygame.quit()
            self.screen = None
