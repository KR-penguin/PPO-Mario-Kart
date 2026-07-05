# rendering/renderer.py
"""GameRenderer — 컴포넌트 list 를 호출하는 얇은 orchestrator.

매 프레임 순서:
  1) display 초기화 (lazy)
  2) Camera 생성 (사용자 차 중심 + 차 방향=위 회전)
  3) 트랙 회전 blit
  4) 드리프트 자국
  5) event 처리 (QUIT, F1)
  6) F1=ON 이면 Coverage overlay + Sensor (raycast)
  7) opponents 차 → 사용자 차 (사용자가 위에)
  8) 항상 표시: Minimap, LapCounter, LapPopup (회전 X)
  9) F1=ON 이면 DebugHud
  10) celebration > result > countdown 우선순위 (한 번만)
  11) pygame.display.flip + clock.tick

회전 카메라: 사용자 차는 화면 중앙에 위(= angle 90°) 를 향한 고정 자세.
다른 모든 월드 요소 (트랙, 자국, 상대 차, 센서, 셀) 가 cam.rot_deg = 90 - car.angle 만큼
시계 반대 방향 (pygame 양의 각도) 으로 같이 회전.
"""
import math
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from config.game import RAY_SPREAD, RAY_COUNT, MAX_RAY_LEN

from rendering.effects import SkidMarks
from rendering.sprite import SpriteCache, PLAYER_COLOR
from rendering.components import (
    Minimap, LapCounter, LapPopup, DebugHud, Countdown, ResultBanner,
    LiveRanking, RankTable,
)
from game.session import session


# 화면을 완전히 덮으려면 원래 view 의 대각선 길이만큼 한 변을 잡아 crop → 회전.
# (회전 후 정사각형의 내접원 반지름이 화면 반-대각선 이상이어야 모서리가 비지 않음.)
_VIEW_DIAG = int(math.ceil(math.hypot(WIDTH, HEIGHT))) + 2


class Camera:
    """차 중심 + 차 방향 = 위(screen up) 회전 카메라.

    pygame.transform.rotate 의 양의 각도 = 화면상 시계 반대 회전.
    world (x→오른쪽, y→아래) 에서 차의 진행 방향이 화면 위쪽이 되도록
    `rot_deg = 90 - car.angle` 만큼 모든 월드를 회전.
    """
    __slots__ = ("car_x", "car_y", "rot_deg", "_cos", "_sin")

    def __init__(self, car):
        self.car_x = car.x
        self.car_y = car.y
        self.rot_deg = 90.0 - car.angle
        theta = math.radians(self.rot_deg)
        self._cos = math.cos(theta)
        self._sin = math.sin(theta)

    def point(self, wx, wy):
        """월드 좌표 → 화면 좌표."""
        dx = wx - self.car_x
        dy = wy - self.car_y
        rx = dx * self._cos + dy * self._sin
        ry = -dx * self._sin + dy * self._cos
        return rx + WIDTH * 0.5, ry + HEIGHT * 0.5

    def vec(self, vx, vy):
        """월드 벡터 (방향) → 화면 벡터. 평행이동 없이 회전만."""
        rx = vx * self._cos + vy * self._sin
        ry = -vx * self._sin + vy * self._cos
        return rx, ry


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
        self.live_ranking = LiveRanking()
        self.rank_table = RankTable()

        # 트랙 회전용 작업 surface — display init 후 lazy 생성.
        self._crop = None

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

        cam = Camera(car)

        # 1) 트랙 (회전)
        self.screen.fill((30, 30, 30))
        self._blit_track(track, cam)

        # 2) 드리프트 자국
        self.skid_marks.maybe_add(car)
        if opponents:
            for opp_car, _ in opponents:
                self.skid_marks.maybe_add(opp_car)
        self.skid_marks.draw(self.screen, cam, WIDTH, HEIGHT)

        # 3) 이벤트 처리
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                self.show_overlay = not self.show_overlay

        # 4) 디버그 overlay: coverage + sensor
        if self.show_overlay and overlay and overlay.get("visited_cells"):
            self._draw_coverage(overlay, cam)
        if self.show_overlay and sensors:
            self._draw_sensors(car, sensors, cam)

        # 5) 차들 (opponents → user 순서로 사용자가 위에)
        if opponents:
            for opp_car, opp_color in opponents:
                self._blit_car(opp_car, opp_color, cam)
        # 사용자 차 색: session.car_color (차 선택 UI 결과 반영)
        self._blit_car(car, session.car_color, cam)

        # 6) 게임 essential UI (회전 X — 미니맵/HUD 는 화면 고정)
        cps_hit = overlay.get("checkpoints_hit") if overlay else None
        self.minimap.draw(self.screen, car, track, opponents, checkpoints_hit=cps_hit)
        if overlay:
            self.lap_counter.draw(self.screen, overlay)
            self.lap_popup.draw(self.screen, overlay)
            ranking = overlay.get("ranking")
            if ranking:
                self.live_ranking.draw(self.screen, ranking)

        # 7) 디버그 HUD (F1)
        if self.show_overlay:
            self.debug_hud.draw(self.screen, car, overlay or {})

        # 8) banner 우선순위: rank_table > celebration > result > countdown
        # rank_table 은 경주 종료 화면 — celebration 후에만 표시 (호출 측 제어).
        if overlay and overlay.get("rank_table"):
            self.rank_table.draw(self.screen, overlay["rank_table"])
        elif overlay and overlay.get("celebration") and overlay["celebration"].active:
            overlay["celebration"].update_and_draw(self.screen)
        elif overlay and overlay.get("result"):
            self.result_banner.draw(self.screen, overlay["result"])
        elif overlay and overlay.get("countdown"):
            self.countdown.draw(self.screen, overlay["countdown"])

        pygame.display.flip()
        self.clock.tick(FPS)

    # -------- private helpers --------
    def _blit_track(self, track, cam: Camera):
        if self._crop is None:
            self._crop = pygame.Surface((_VIEW_DIAG, _VIEW_DIAG))
        half = _VIEW_DIAG // 2
        # 차 중심을 crop 정중앙에 두고 트랙을 blit (pygame 이 자동 clip).
        self._crop.fill((30, 30, 30))
        self._crop.blit(track.surface, (half - int(cam.car_x), half - int(cam.car_y)))
        rotated = pygame.transform.rotate(self._crop, cam.rot_deg)
        rect = rotated.get_rect(center=(WIDTH // 2, HEIGHT // 2))
        self.screen.blit(rotated, rect.topleft)

    def _blit_car(self, car, color, cam: Camera):
        sprite = self.sprites.get(color)
        # 캐릭터 PNG 가 *왼쪽* 향함 → car.angle 좌표계 (0=오른쪽, 90=위) 와 180° 차이.
        # 회전 카메라: 월드가 cam.rot_deg 만큼 같이 회전하므로 sprite 회전도 보정.
        # 사용자 차 (car.angle == user.angle) 는 항상 270° → 화면 위 고정.
        rotated = pygame.transform.rotate(sprite, car.angle + 180 + cam.rot_deg)
        sx, sy = cam.point(car.x, car.y)
        rect = rotated.get_rect(center=(int(sx), int(sy)))
        self.screen.blit(rotated, rect.topleft)

    def _draw_coverage(self, overlay, cam: Camera):
        cell_size = overlay.get("cell_size", 32)
        cov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        color = (60, 200, 80, 70)
        for cx, cy in overlay["visited_cells"]:
            wx = cx * cell_size
            wy = cy * cell_size
            corners = [
                cam.point(wx, wy),
                cam.point(wx + cell_size, wy),
                cam.point(wx + cell_size, wy + cell_size),
                cam.point(wx, wy + cell_size),
            ]
            # cell (32px) 은 화면보다 훨씬 작으므로 4 corner 모두 밖이면 안전히 skip.
            if all(x < 0 or x >= WIDTH or y < 0 or y >= HEIGHT for x, y in corners):
                continue
            pygame.draw.polygon(cov, color, [(int(x), int(y)) for x, y in corners])
        self.screen.blit(cov, (0, 0))

    def _draw_sensors(self, car, sensors, cam: Camera):
        start_angle = car.angle - (RAY_SPREAD / 2)
        step = RAY_SPREAD / (RAY_COUNT - 1) if RAY_COUNT > 1 else 0
        cx, cy = cam.point(car.x, car.y)
        car_screen = (int(cx), int(cy))
        for i, dist_norm in enumerate(sensors):
            angle_rad = math.radians(start_angle + (i * step))
            dist = dist_norm * MAX_RAY_LEN
            ex = car.x + math.cos(angle_rad) * dist
            ey = car.y - math.sin(angle_rad) * dist
            esx, esy = cam.point(ex, ey)
            pygame.draw.line(
                self.screen, (255, 255, 0),
                car_screen, (int(esx), int(esy)), 1,
            )

    # -------- lifecycle --------
    def pump_events(self):
        pygame.event.pump()

    def close(self):
        if self.screen is not None:
            pygame.quit()
            self.screen = None
