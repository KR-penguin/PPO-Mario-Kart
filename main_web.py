# main_web.py
"""웹 빌드용 진입점 (pygbag).

pygbag 가 이 파일을 transpile → WASM (build/web/index.html 등).
실행:
  pip install pygbag
  python -m pygbag main_web.py

asyncio.run + 각 frame 후 await asyncio.sleep(0) 으로 브라우저에 yield.

웹에서 비활성 모드 (torch / stable-baselines3 / multiprocessing 의존):
  - train (PPO 학습 — 다 process 필요)
  - competition (6인전 — PPO 추론)
  - test (AI 주행 — PPO 추론)

웹에서 동작:
  - solo (사용자 단독 주행)
  - car_select / map_select / map_editor (정적 UI)
  - ranking (단, SQLite 가 web 동작 X — 현재 비활성, 향후 localStorage 마이그레이션)
"""
import asyncio
import pygame

from config.ui import WIDTH, HEIGHT


# torch / sb3 / multiprocessing 의존 모드 — 웹에서 비활성
WEB_DISABLED_MODES = {"train", "competition", "test", "ranking"}


async def main():
    pygame.init()
    # SCALED 사용 — 브라우저 캔버스 크기에 맞춤
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
    pygame.display.set_caption("Racing RL (Web)")
    clock = pygame.time.Clock()

    # lazy import — pygbag 가 모듈 의존성 추적
    from controls import HybridInput
    from ui.menu import run_main_menu
    from modes import DISPATCH

    device = HybridInput()

    while True:
        choice = run_main_menu(screen, clock, device)
        if choice == "quit":
            break
        if choice in WEB_DISABLED_MODES:
            await _show_message(screen, clock,
                                "이 기능은 데스크톱 전용입니다.",
                                duration_ms=2500)
            continue
        fn = DISPATCH.get(choice)
        if fn is None:
            continue
        result = fn(screen, clock, device)
        if result == "quit":
            break
        # 모드 종료 직후 1 frame yield
        await asyncio.sleep(0)

    pygame.quit()


async def _show_message(screen, clock, msg: str, duration_ms: int = 2000):
    """비활성 모드 안내 — 일정 시간 후 자동 메뉴 복귀."""
    from config.ui import FPS
    from ui import fonts
    font = fonts.body(40)
    surf = font.render(msg, True, (255, 215, 60))
    start = pygame.time.get_ticks()
    while pygame.time.get_ticks() - start < duration_ms:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
        screen.fill((40, 0, 0))
        screen.blit(surf, surf.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        pygame.display.flip()
        clock.tick(FPS)
        await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(main())
