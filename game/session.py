# game/session.py
"""런타임 사용자 선택 상태 (singleton).

Why singleton: 차 색, 맵 이름 같은 "현재 게임 시작 옵션" 은 process 전역 1개면
충분. dataclass 단일 인스턴스 + 모듈 레벨 변수로 노출. test 시 reset 가능.

확장 예정:
- car_color: 사용자 차 색 (Phase 8-C) ✓
- current_map: 선택된 맵 이름 (Phase 8-D)
- ai_difficulty: 학습 슬롯 선택 (Phase 8-F)
"""
from dataclasses import dataclass, field


# 차 색 디폴트 — 마리오 (빨강). 미니맵 dot 색에도 사용.
DEFAULT_CAR_COLOR = (220, 30, 30)


# 차 옵션: (RGB, 표시 이름). 이미지 매핑은 rendering/sprite.py 의 COLOR_TO_CAR_IMAGE.
# 색 RGB 는 미니맵 dot / opponent 표식 / car_select 카드 테두리에 사용.
# PNG 자체는 캐릭터 색이 그려져 있으므로 비슷한 톤이면 충분.
CAR_OPTIONS = [
    ((220, 30, 30),    "마리오"),
    ((40, 180, 60),    "루이지"),
    ((180, 230, 100),  "요시"),
    ((255, 150, 200),  "피치"),
    ((240, 180, 40),   "쿠파"),
]

# 캐릭터 영문명 (썸네일 파일명 / 식별자) — assets/thumnails/<name>.png 와 매칭.
COLOR_TO_CHARACTER_NAME = {
    (220, 30, 30):    "Mario",
    (40, 180, 60):    "Luigi",
    (180, 230, 100):  "Yoshi",
    (255, 150, 200):  "Peach",
    (240, 180, 40):   "Boswer",
}


DEFAULT_MAP_NAME = "track"   # assets/tracks/track.png + track.json


@dataclass
class Session:
    """프로세스 전역 사용자 선택 상태."""
    car_color: tuple = DEFAULT_CAR_COLOR
    current_map: str = DEFAULT_MAP_NAME

    # 경쟁 모드 적응적 난이도. 0=easy, 1=medium, 2=hard. cap=MAX_DIFFICULTY.
    # 게임 시작 시 0. 이긴 race 후 +1, 진 race 후 변화 없음. 게임 재실행 시 0 으로.
    # UI 표시 X — 내부 변수.
    difficulty: int = 0

    # 솔로 모드 닉네임. None 이면 첫 솔로 진입 시 입력 받음.
    # 이후 게임 종료 (process 종료) 까지 유지. 메인 메뉴의 닉네임 설정 UI 에서 수동 변경.
    nickname: str | None = None

    def bump_difficulty(self):
        """이긴 후 호출. cap 까지만 증가."""
        from game.session import MAX_DIFFICULTY  # 자기 모듈 const
        self.difficulty = min(MAX_DIFFICULTY, self.difficulty + 1)

    def reset(self):
        """테스트 격리용 — 디폴트로 되돌림."""
        self.car_color = DEFAULT_CAR_COLOR
        self.current_map = DEFAULT_MAP_NAME
        self.difficulty = 0
        self.nickname = None


MAX_DIFFICULTY = 2   # easy(0), medium(1), hard(2)


# 글로벌 인스턴스
session = Session()


def get_player_color() -> tuple:
    """rendering / minimap 등에서 동적 차 색이 필요할 때."""
    return session.car_color
