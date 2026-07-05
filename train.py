# train.py
"""학습 entry point — 메인 게임 안 거치고 바로 학습 시작.

사용법:
    python train.py

시작 시 assets/tracks/ 안 트랙 목록을 보여주고 입력 받음:
  - Enter (빈 입력) → 기본 트랙 'track' 사용
  - 트랙 이름 입력 → 그 트랙으로 학습 (e.g. 'track2')
  - 숫자 (1, 2, ...) → 그 인덱스의 트랙

장시간 실행 (PPO 2M timestep). 학습 완료 시 자동으로:
  - ppo_racing_model.zip + vec_normalize.pkl 저장
  - assets/ai/{easy,medium,hard}.* 슬롯 자동 export
"""
import sys

from game.map_loader import list_maps, DEFAULT_MAP_NAME


def _pick_map() -> str:
    """터미널에서 학습 트랙 선택. assets/tracks/ 스캔 후 input 으로 받음."""
    maps = list_maps()
    if not maps:
        print(f"[train] assets/tracks/ 비어있음 -> 기본 '{DEFAULT_MAP_NAME}' 시도")
        return DEFAULT_MAP_NAME

    print()
    print("=== 학습할 트랙 선택 ===")
    for i, name in enumerate(maps, start=1):
        marker = " (default)" if name == DEFAULT_MAP_NAME else ""
        print(f"  [{i}] {name}{marker}")
    print()

    while True:
        raw = input(f"트랙 이름 또는 번호 (Enter = {DEFAULT_MAP_NAME}): ").strip()
        if not raw:
            chosen = DEFAULT_MAP_NAME if DEFAULT_MAP_NAME in maps else maps[0]
            print(f"[train] 기본값 '{chosen}' 사용")
            return chosen
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(maps):
                print(f"[train] [{idx}] '{maps[idx-1]}' 선택")
                return maps[idx - 1]
            print(f"  -> 1..{len(maps)} 범위 밖. 다시.")
            continue
        if raw in maps:
            print(f"[train] '{raw}' 선택")
            return raw
        print(f"  -> '{raw}' 트랙 없음. 다시 (또는 Ctrl+C).")


if __name__ == "__main__":
    map_name = _pick_map()
    # session.current_map 도 같이 갱신 — train 안에서 lazy RacingEnv 가 참조할 수도
    from game.session import session
    session.current_map = map_name

    from modes.train import train_ai
    # train_ai 가 SubprocVecEnv 생성 시 RacingEnv(random_spawn=True) 호출 →
    # session.current_map 이 worker 에 전달 안 됨 (spawn 은 새 프로세스).
    # 명시적으로 env_kwargs 에 map_name 넣어야 함 → train_ai 에 인자 추가.
    train_ai(screen=None, clock=None, device=None, map_name=map_name)
