# ui/nickname_settings.py
"""메인 메뉴의 닉네임 설정 UI.

진입 시 Ranking BGM (사용자 지정). 닉네임 입력 UI 재사용.
입력 취소(None) 면 session.nickname 변화 X. 빈 문자열도 무시.
"""
from audio import bgm
from game.session import session
from ui.nickname_input import run_nickname_input


def run_nickname_settings(screen, clock, device) -> str:
    bgm.play("Ranking")
    prompt = "닉네임 변경" if session.nickname else "닉네임 등록"
    new_name = run_nickname_input(screen, clock, device, prompt)
    if new_name is None:
        return "menu"
    new_name = new_name.strip()
    if new_name:
        old = session.nickname
        session.nickname = new_name
        print(f"[nickname] '{old}' -> '{new_name}'")
    return "menu"
