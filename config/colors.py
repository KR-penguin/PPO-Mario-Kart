# config/colors.py
"""트랙 픽셀 색 규약. track.png 가 이 색으로 칠해져 있어야 함."""

COLOR_ROAD = (195, 195, 195)         # 도로 (회색)
COLOR_GOAL = (0, 255, 0)             # 출발/결승선 (녹색)
COLOR_CHECKPOINT = (127, 127, 127)   # 체크포인트 (진한 회색 #7F7F7F)
COLOR_WARP = (0, 0, 255)             # 워프 판 — 파랑. 맵에 0 또는 2개 (A→B 단방향).

# 색 매칭 — 각 채널의 절대 차이가 COLOR_TOLERANCE 이내면 같은 색으로 취급.
# 채널별 ±10 — 그림판/PNG 압축으로 인한 약간의 색 흔들림을 흡수.
COLOR_TOLERANCE = 10
