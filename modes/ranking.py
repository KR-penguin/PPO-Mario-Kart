# modes/ranking.py
"""Ranking 화면 (게임 X). 메뉴 dispatch 통합용 wrapper."""
from ui.ranking_screen import run_ranking_screen


def show_ranking(screen, clock, device) -> str:
    return run_ranking_screen(screen, clock, device)
