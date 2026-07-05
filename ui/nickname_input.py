# ui/nickname_input.py
"""닉네임 입력 화면 — 키보드 + Xbox 컨트롤러 둘 다 지원.

- 화면에 OSK (on-screen keyboard) 그리드. 한글 자모 + 영문 + 숫자.
- D-pad/스틱: 셀 이동, A/Enter: 셀 적용, B/ESC: 취소.
- 그리드 안 특수 셀: ← (지움), ⏎ (확정).
- 한글 자모는 간단 IME 로 자동 조합 (cho+jung+jong → 완성 음절).
- 물리 키보드도 동시 사용 가능 (영문/숫자 직접 타이핑).

반환: 닉네임 문자열 또는 None(취소).
"""
import pygame

from config.ui import WIDTH, HEIGHT, FPS
from ui import fonts


_BG = (255, 255, 255)              # 흰 배경
_TITLE = (0, 170, 255)             # 하늘 타이틀
_HINT = (80, 80, 80)
_BOX_BG = (235, 240, 250)          # 입력 박스 연한 회청
_BOX_BORDER = (0, 170, 255)
_INPUT_FG = (40, 40, 40)
_CELL_BG = (235, 235, 240)         # idle cell 연한 회색
_CELL_BG_SEL = (0, 170, 255)       # 선택 cell 하늘
_CELL_BORDER = (180, 180, 195)
_CELL_BORDER_SEL = (0, 80, 150)    # 선택 cell 짙은 하늘 테두리
_CELL_FG = (40, 40, 40)            # idle cell 검정 글자
_CELL_FG_SEL = (255, 255, 255)     # 선택 cell 흰 글자 (하늘 위 가독)

MAX_LEN = 12


# ----------------- 한글 자모 조합 IME -----------------
CHO  = ['ㄱ','ㄲ','ㄴ','ㄷ','ㄸ','ㄹ','ㅁ','ㅂ','ㅃ','ㅅ','ㅆ','ㅇ','ㅈ','ㅉ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ']
JUNG = ['ㅏ','ㅐ','ㅑ','ㅒ','ㅓ','ㅔ','ㅕ','ㅖ','ㅗ','ㅘ','ㅙ','ㅚ','ㅛ','ㅜ','ㅝ','ㅞ','ㅟ','ㅠ','ㅡ','ㅢ','ㅣ']
JONG = [' ','ㄱ','ㄲ','ㄳ','ㄴ','ㄵ','ㄶ','ㄷ','ㄹ','ㄺ','ㄻ','ㄼ','ㄽ','ㄾ','ㄿ','ㅀ','ㅁ','ㅂ','ㅄ','ㅅ','ㅆ','ㅇ','ㅈ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ']


def _is_consonant(j: str) -> bool:
    return j in CHO


def _is_vowel(j: str) -> bool:
    return j in JUNG


def _compose(cho: str, jung: str, jong: str = ' ') -> str:
    return chr(0xAC00 + CHO.index(cho) * 21 * 28 + JUNG.index(jung) * 28 + JONG.index(jong))


class HangulIME:
    """초성+중성+(종성?) 자동 조합. composing 은 [cho, jung, jong] 또는 None."""
    def __init__(self):
        self.committed = ""
        self.composing = None

    def add(self, jamo: str):
        if _is_consonant(jamo):
            self._add_cons(jamo)
        elif _is_vowel(jamo):
            self._add_vowel(jamo)

    def _add_cons(self, j):
        c = self.composing
        if c is None:
            self.composing = [j, None, None]
        elif c[1] is None:
            # cho 만 — 이전 cho 자모 그대로 확정, 새 시작
            self.committed += c[0]
            self.composing = [j, None, None]
        elif c[2] is None:
            # cho+jung — 종성 가능하면 추가, 아니면 음절 확정 후 새 시작
            if j in JONG:
                self.composing = [c[0], c[1], j]
            else:
                self.committed += _compose(c[0], c[1])
                self.composing = [j, None, None]
        else:
            # cho+jung+jong — 확정 후 새 시작
            self.committed += _compose(c[0], c[1], c[2])
            self.composing = [j, None, None]

    def _add_vowel(self, j):
        c = self.composing
        if c is None:
            # 모음 단독 → ㅇ + 모음
            self.composing = ['ㅇ', j, None]
        elif c[1] is None:
            # cho 만 — 중성 채움
            self.composing = [c[0], j, None]
        elif c[2] is None:
            # cho+jung — 새 음절 시작 (ㅇ + 모음)
            self.committed += _compose(c[0], c[1])
            self.composing = ['ㅇ', j, None]
        else:
            # cho+jung+jong — 종성이 새 음절 초성이 됨 (도깨비불)
            if c[2] in CHO:
                self.committed += _compose(c[0], c[1])
                self.composing = [c[2], j, None]
            else:
                # 복합 종성 — 단순 처리: 그대로 확정
                self.committed += _compose(c[0], c[1], c[2])
                self.composing = ['ㅇ', j, None]

    def add_char(self, ch: str):
        """영문/숫자 그대로 추가. 진행 중 한글 음절 먼저 확정."""
        self.commit()
        self.committed += ch

    def backspace(self):
        if self.composing:
            c = self.composing
            if c[2] is not None:
                c[2] = None
            elif c[1] is not None:
                c[1] = None
            else:
                self.composing = None
        elif self.committed:
            self.committed = self.committed[:-1]

    def commit(self):
        if self.composing is None:
            return
        c = self.composing
        if c[1] is not None:
            self.committed += _compose(c[0], c[1], c[2] if c[2] else ' ')
        else:
            self.committed += c[0]
        self.composing = None

    def display(self) -> str:
        if self.composing is None:
            return self.committed
        c = self.composing
        if c[1] is None:
            return self.committed + c[0]
        return self.committed + _compose(c[0], c[1], c[2] if c[2] else ' ')

    def final(self) -> str:
        self.commit()
        return self.committed


# ----------------- OSK 그리드 -----------------
SPECIAL_BACK = '지움'
SPECIAL_DONE = '완료'

# 14 단자음 + 5 쌍자음 + 10 단모음 + 11 이중모음 = 40
HANGUL_JAMO = (
    list('ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ')
    + list('ㄲㄸㅃㅆㅉ')
    + list('ㅏㅑㅓㅕㅗㅛㅜㅠㅡㅣ')
    + list('ㅐㅒㅔㅖㅘㅙㅚㅝㅞㅟㅢ')
)
ALPHA = list('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
DIGIT = list('0123456789')
SPECIALS = [SPECIAL_BACK, SPECIAL_DONE]

ALL_CELLS = HANGUL_JAMO + ALPHA + DIGIT + SPECIALS   # 40 + 26 + 10 + 2 = 78

GRID_COLS = 14
GRID_ROWS = (len(ALL_CELLS) + GRID_COLS - 1) // GRID_COLS   # 6
CELL_W = 60
CELL_H = 56
PADDING = 4


def _is_empty_cell(row: int, col: int) -> bool:
    """그리드 (row, col) 가 ALL_CELLS 범위 밖이면 빈 셀."""
    return row * GRID_COLS + col >= len(ALL_CELLS)


def _skip_empty(row: int, col: int, drow: int, dcol: int) -> tuple:
    """현재 (row, col) 이 빈 셀이면 같은 방향으로 valid 셀 만날 때까지 wrap-around 이동.
    무한 루프 안전: 최대 ROWS*COLS 반복.
    """
    for _ in range(GRID_ROWS * GRID_COLS):
        if not _is_empty_cell(row, col):
            return row, col
        row = (row + drow) % GRID_ROWS
        col = (col + dcol) % GRID_COLS
    return row, col   # 모두 빈 경우 (불가능) — fallback


def run_nickname_input(screen, clock, device, prompt: str = "닉네임 입력") -> str | None:
    ime = HangulIME()
    cursor_row, cursor_col = 0, 0

    title_font = fonts.body(60)
    input_font = fonts.body(48)
    osk_font = fonts.body(30)
    osk_font_small = fonts.body(22)   # 두 글자 특수 셀용 ('지움' / '완료')
    hint_font = fonts.body(18)

    grid_w = GRID_COLS * (CELL_W + PADDING) - PADDING
    grid_h = GRID_ROWS * (CELL_H + PADDING) - PADDING
    grid_x = (WIDTH - grid_w) // 2
    grid_y = HEIGHT - grid_h - 70

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    name = ime.final()
                    return name if name else None
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.key == pygame.K_BACKSPACE:
                    ime.backspace()
                else:
                    ch = event.unicode
                    if ch and ch.isascii() and ch.isalnum() and len(ime.display()) < MAX_LEN:
                        ime.add_char(ch.upper())

        device.update_nav_state()
        if device.nav_up():
            cursor_row = (cursor_row - 1) % GRID_ROWS
            cursor_row, cursor_col = _skip_empty(cursor_row, cursor_col, -1, 0)
        if device.nav_down():
            cursor_row = (cursor_row + 1) % GRID_ROWS
            cursor_row, cursor_col = _skip_empty(cursor_row, cursor_col, 1, 0)
        if device.nav_left():
            cursor_col = (cursor_col - 1) % GRID_COLS
            cursor_row, cursor_col = _skip_empty(cursor_row, cursor_col, 0, -1)
        if device.nav_right():
            cursor_col = (cursor_col + 1) % GRID_COLS
            cursor_row, cursor_col = _skip_empty(cursor_row, cursor_col, 0, 1)
        if device.nav_confirm():
            idx = cursor_row * GRID_COLS + cursor_col
            if idx < len(ALL_CELLS):
                cell = ALL_CELLS[idx]
                if cell == SPECIAL_BACK:
                    ime.backspace()
                elif cell == SPECIAL_DONE:
                    name = ime.final()
                    if name:
                        return name
                elif cell in HANGUL_JAMO:
                    if len(ime.display()) < MAX_LEN:
                        ime.add(cell)
                else:
                    if len(ime.display()) < MAX_LEN:
                        ime.add_char(cell)
        if device.nav_cancel():
            return None

        # 그리기
        screen.fill(_BG)

        ts = title_font.render(prompt, True, _TITLE)
        screen.blit(ts, ts.get_rect(center=(WIDTH // 2, 60)))

        # 입력 박스
        box = pygame.Rect(WIDTH // 2 - 280, 130, 560, 70)
        pygame.draw.rect(screen, _BOX_BG, box, border_radius=8)
        pygame.draw.rect(screen, _BOX_BORDER, box, 3, border_radius=8)
        cursor_blink = "|" if (pygame.time.get_ticks() // 500) % 2 == 0 else " "
        display = ime.display() + cursor_blink
        text_surf = input_font.render(display, True, _INPUT_FG)
        # 박스 안에 맞게 좌측 정렬 (긴 닉네임도 보이게)
        screen.blit(text_surf, text_surf.get_rect(midleft=(box.x + 16, box.centery)))

        # OSK 그리드
        for i, ch in enumerate(ALL_CELLS):
            row, col = divmod(i, GRID_COLS)
            x = grid_x + col * (CELL_W + PADDING)
            y = grid_y + row * (CELL_H + PADDING)
            is_sel = (row == cursor_row and col == cursor_col)
            bg = _CELL_BG_SEL if is_sel else _CELL_BG
            border = _CELL_BORDER_SEL if is_sel else _CELL_BORDER
            pygame.draw.rect(screen, bg, (x, y, CELL_W, CELL_H), border_radius=6)
            pygame.draw.rect(screen, border, (x, y, CELL_W, CELL_H), 2, border_radius=6)
            font_for_cell = osk_font_small if len(ch) > 1 else osk_font
            fg = _CELL_FG_SEL if is_sel else _CELL_FG
            surf = font_for_cell.render(ch, True, fg)
            screen.blit(surf, surf.get_rect(center=(x + CELL_W // 2, y + CELL_H // 2)))

        # 안내
        hint1 = hint_font.render(
            "방향키 / D-pad: 이동     Enter / A: 선택     키보드 직접 입력 가능",
            True, _HINT,
        )
        hint2 = hint_font.render(
            "[지움]: 한 글자 지움     [완료]: 확정     ESC / B: 취소     최대 12자",
            True, _HINT,
        )
        screen.blit(hint1, hint1.get_rect(center=(WIDTH // 2, grid_y - 40)))
        screen.blit(hint2, hint2.get_rect(center=(WIDTH // 2, HEIGHT - 30)))

        pygame.display.flip()
        clock.tick(FPS)
