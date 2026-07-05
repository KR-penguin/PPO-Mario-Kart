# modes/map_editor.py
"""맵 에디터 — 그림판 방식.

도구:
  - 도로 / 벽(잔디) / CP / 골 / 지우개  (5 색)
  - 브러시 크기 (마우스 휠 또는 +/- 키)
  - start_angle 0~360 (Q/E 키 5° 단위)

조작:
  - 마우스 좌클릭 드래그 = 현재 색으로 그리기
  - 마우스 우클릭 드래그 = 잔디색으로 지움
  - S = 저장 (이름 입력 화면)
  - L = 불러오기 (기존 맵 PNG 가져와 캔버스에 blit)
  - C = 클리어 (확인 X — 주의)
  - ESC = 메뉴 복귀

캔버스: 1080×720 (config.ui WIDTH 1280 에서 우 패널 200 제외).
저장: assets/tracks/<이름>.png + .json (start_angle + 자동 검출 CP 순서).

CP 순서:
  - 자동으로 검출된 cluster 의 픽셀 스캔 순서 (top-left → bottom-right) 가 default 순서.
  - 사용자가 정밀 조정 원하면 JSON 직접 편집 또는 추후 phase 에서 GUI 기능 추가.
"""
import os
import pygame
import numpy as np
from collections import deque

from config.ui import WIDTH, HEIGHT, FPS
from config.colors import (
    COLOR_ROAD, COLOR_GOAL, COLOR_CHECKPOINT,
)
from game.map_loader import MapData, save_map, list_maps, TRACKS_DIR
from ui import fonts
from ui.nickname_input import run_nickname_input


# ---------- 캔버스 / 패널 레이아웃 ----------
PANEL_W = 240
CANVAS_W = WIDTH - PANEL_W
CANVAS_H = HEIGHT


# ---------- 색 ----------
COLOR_GRASS = (130, 200, 130)   # 캔버스 빈 영역 = 잔디 (off-track)
COLOR_PANEL_BG = (40, 0, 0)
COLOR_PANEL_TEXT = (255, 235, 60)
COLOR_PANEL_BTN = (200, 30, 30)
COLOR_PANEL_BTN_SEL = (255, 100, 100)


TOOLS = [
    ("road",     "도로",      COLOR_ROAD),
    ("grass",    "벽/잔디",   COLOR_GRASS),
    ("cp",       "체크포인트", COLOR_CHECKPOINT),
    ("goal",     "결승선",    COLOR_GOAL),
    ("eraser",   "지우개",    COLOR_GRASS),
]


def _next_default_name() -> str:
    """assets/tracks/ 안 'map_NNN' 패턴 중 다음 번호."""
    existing = list_maps()
    n = 1
    while f"map_{n:03d}" in existing:
        n += 1
    return f"map_{n:03d}"


def _detect_cp_order(canvas: pygame.Surface) -> list:
    """저장 시 CP 픽셀 cluster 검출 → 순서대로 좌표 list.
    Track._detect_checkpoints 와 동일 알고리즘이지만 캔버스 surface 에서 바로.
    """
    arr = pygame.surfarray.array3d(canvas)
    mask = (
        (arr[:, :, 0] == COLOR_CHECKPOINT[0])
        & (arr[:, :, 1] == COLOR_CHECKPOINT[1])
        & (arr[:, :, 2] == COLOR_CHECKPOINT[2])
    ).T
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return []
    visited = np.zeros_like(mask)
    components = []
    H, W = mask.shape
    for sy, sx in zip(ys, xs):
        if visited[sy, sx]:
            continue
        comp_xs, comp_ys = [], []
        q = deque([(sy, sx)])
        visited[sy, sx] = True
        while q:
            cy_, cx_ = q.popleft()
            comp_xs.append(cx_)
            comp_ys.append(cy_)
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = cy_ + dy, cx_ + dx
                if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    q.append((ny, nx))
        if len(comp_xs) >= 30:   # 작은 노이즈 무시
            components.append((
                float(sum(comp_xs) / len(comp_xs)),
                float(sum(comp_ys) / len(comp_ys)),
            ))
    return components


def _draw_panel(screen, font, tool_idx, brush_size, start_angle, status_msg):
    """우측 도구 패널 그리기. 클릭 영역은 호출자가 알아서."""
    panel_x = CANVAS_W
    pygame.draw.rect(screen, COLOR_PANEL_BG, (panel_x, 0, PANEL_W, HEIGHT))

    y = 20
    title = font.render("도구", True, COLOR_PANEL_TEXT)
    screen.blit(title, (panel_x + 16, y))
    y += 50

    for i, (key, label, color) in enumerate(TOOLS):
        rect = pygame.Rect(panel_x + 16, y, PANEL_W - 32, 44)
        bg = COLOR_PANEL_BTN_SEL if i == tool_idx else COLOR_PANEL_BTN
        pygame.draw.rect(screen, bg, rect, border_radius=6)
        # 색 견본
        sw = pygame.Rect(rect.x + 8, rect.y + 8, 28, 28)
        pygame.draw.rect(screen, color, sw)
        pygame.draw.rect(screen, (20, 20, 20), sw, 2)
        lab = font.render(label, True, COLOR_PANEL_TEXT)
        screen.blit(lab, lab.get_rect(midleft=(sw.right + 12, rect.centery)))
        y += 52

    y += 12
    bs_label = font.render(f"브러시: {brush_size}px", True, COLOR_PANEL_TEXT)
    screen.blit(bs_label, (panel_x + 16, y))
    y += 30
    ang = font.render(f"출발각: {start_angle:.0f}°", True, COLOR_PANEL_TEXT)
    screen.blit(ang, (panel_x + 16, y))
    y += 30

    # 안내
    hint_lines = [
        "마우스 좌: 그리기",
        "마우스 우: 지움",
        "휠: 브러시 크기",
        "Q/E: 각도 ±5°",
        "S: 저장",
        "L: 불러오기",
        "C: 클리어",
        "ESC: 메뉴",
    ]
    sf = fonts.body(16)
    y = HEIGHT - len(hint_lines) * 22 - 40
    for line in hint_lines:
        s = sf.render(line, True, COLOR_PANEL_TEXT)
        screen.blit(s, (panel_x + 16, y))
        y += 22

    if status_msg:
        s = sf.render(status_msg, True, (160, 255, 160))
        screen.blit(s, (panel_x + 16, HEIGHT - 20))


def _panel_button_at(mx, my):
    """패널 안 도구 버튼 클릭 시 tool_idx 반환, 아니면 None."""
    if mx < CANVAS_W:
        return None
    base_y = 70
    for i in range(len(TOOLS)):
        rect = pygame.Rect(CANVAS_W + 16, base_y + i * 52, PANEL_W - 32, 44)
        if rect.collidepoint(mx, my):
            return i
    return None


def run_map_editor(screen, clock, device) -> str:
    print("[mode] map_editor")

    canvas = pygame.Surface((CANVAS_W, CANVAS_H))
    canvas.fill(COLOR_GRASS)

    tool_idx = 0
    brush_size = 20
    start_angle = 90.0
    drawing_color = None   # 마우스 좌/우 누른 동안 currnet 색 캐시 (None=안 그림)
    last_pos = None

    panel_font = fonts.body(20)
    status_msg = ""

    def color_at_tool(idx):
        return TOOLS[idx][2]

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return "menu"
                if event.key == pygame.K_s:
                    # 저장 — 이름 입력
                    default = _next_default_name()
                    name = run_nickname_input(screen, clock, device,
                                              f"맵 이름 입력 (기본 {default})")
                    if not name:
                        name = default
                    md = MapData(
                        name=name,
                        image_path="",   # save_map 가 결정
                        start_angle=start_angle,
                        checkpoint_order=_detect_cp_order(canvas),
                    )
                    save_map(md, canvas)
                    status_msg = f"저장됨: {name}"
                elif event.key == pygame.K_l:
                    # 불러오기 — 메뉴는 단순. 최근 저장된 map_NNN 또는 default 'track' 불러오기
                    # MVP: 가장 최근 PNG 불러오기 (mtime 기준)
                    maps = list_maps()
                    if maps:
                        target = max(maps, key=lambda n: os.path.getmtime(
                            os.path.join(TRACKS_DIR, f"{n}.png")
                        ))
                        path = os.path.join(TRACKS_DIR, f"{target}.png")
                        try:
                            loaded = pygame.image.load(path).convert()
                            scaled = pygame.transform.smoothscale(loaded, (CANVAS_W, CANVAS_H))
                            canvas.blit(scaled, (0, 0))
                            status_msg = f"불러옴: {target}"
                        except pygame.error as e:
                            status_msg = f"불러오기 실패: {e}"
                elif event.key == pygame.K_c:
                    canvas.fill(COLOR_GRASS)
                    status_msg = "클리어됨"
                elif event.key == pygame.K_q:
                    start_angle = (start_angle - 5) % 360
                elif event.key == pygame.K_e:
                    start_angle = (start_angle + 5) % 360
                elif event.key == pygame.K_PLUS or event.key == pygame.K_EQUALS:
                    brush_size = min(120, brush_size + 4)
                elif event.key == pygame.K_MINUS:
                    brush_size = max(2, brush_size - 4)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                btn_idx = _panel_button_at(mx, my)
                if btn_idx is not None:
                    tool_idx = btn_idx
                    continue
                if mx < CANVAS_W:
                    if event.button == 1:
                        drawing_color = color_at_tool(tool_idx)
                        last_pos = (mx, my)
                    elif event.button == 3:
                        drawing_color = COLOR_GRASS
                        last_pos = (mx, my)

            elif event.type == pygame.MOUSEBUTTONUP:
                drawing_color = None
                last_pos = None

            elif event.type == pygame.MOUSEMOTION:
                if drawing_color is not None:
                    mx, my = event.pos
                    if mx < CANVAS_W:
                        # 마지막 점 ↔ 현재 점 사이를 짧은 선으로 연결 (드래그 빈틈 X)
                        if last_pos is not None:
                            pygame.draw.line(canvas, drawing_color, last_pos,
                                             (mx, my), brush_size)
                        pygame.draw.circle(canvas, drawing_color, (mx, my), brush_size // 2)
                        last_pos = (mx, my)

            elif event.type == pygame.MOUSEWHEEL:
                brush_size = max(2, min(120, brush_size + event.y * 2))

        # ---- draw ----
        screen.fill((30, 30, 30))
        screen.blit(canvas, (0, 0))
        # 캔버스 테두리
        pygame.draw.rect(screen, (200, 30, 30), (0, 0, CANVAS_W, CANVAS_H), 2)
        # 패널
        _draw_panel(screen, panel_font, tool_idx, brush_size, start_angle, status_msg)

        # 현재 마우스 브러시 미리보기 (캔버스 위)
        mx, my = pygame.mouse.get_pos()
        if mx < CANVAS_W:
            preview = color_at_tool(tool_idx)
            pygame.draw.circle(screen, preview, (mx, my), brush_size // 2, 2)

        # 출발 방향 화살표 (start_angle 표시) — 화면 좌상단 작은 인디케이터
        import math
        cx, cy = 60, HEIGHT - 60
        rad = math.radians(start_angle)
        ex = cx + math.cos(rad) * 30
        ey = cy - math.sin(rad) * 30
        pygame.draw.circle(screen, (255, 220, 60), (cx, cy), 32, 3)
        pygame.draw.line(screen, (255, 220, 60), (cx, cy), (int(ex), int(ey)), 4)
        ang_label = panel_font.render(f"{start_angle:.0f}°", True, (255, 220, 60))
        screen.blit(ang_label, (cx + 40, cy - 12))

        pygame.display.flip()
        clock.tick(FPS)
