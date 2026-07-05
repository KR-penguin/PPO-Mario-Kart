# modes/__init__.py
"""메인 메뉴에서 진입 가능한 모드/UI dispatch.

학습 (modes.train) 과 맵 에디터 (modes.map_editor) 는 의도적으로 *제외* —
별도 entry 로 분리 (root 의 train.py / map_editor.py).
이유: 학습은 long-running + display 불필요, 맵 에디터는 RL 무관 + 독립 도구.
모듈 자체는 그대로 import 가능 (별도 entry 에서 사용).
"""
from modes.solo import play_solo
from modes.test_mode import test_ai
from modes.competition import play_competition
from modes.ranking import show_ranking
from ui.nickname_settings import run_nickname_settings


# 메인 메뉴에서 진입 가능한 모드. 맵 선택 / 차 선택은 메뉴에서 빠지고
# 각 게임 모드 진입 함수가 시작 시 내부적으로 호출 (UI flow 변경).
DISPATCH = {
    "solo":        play_solo,
    "test":        test_ai,
    "competition": play_competition,
    "ranking":     show_ranking,
    "nickname":    run_nickname_settings,
}
