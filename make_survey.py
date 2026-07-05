# -*- coding: utf-8 -*-
import random
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

random.seed(42)

# (평소 활동, 4시간 자유시간 활동, 인원수) 매핑
# 평소 합계: 숏폼 47, 게임 8, SNS 7, 취미 2, 휴식 2 = 66
# 4시간 합계: 숏폼 9, 게임 41, SNS 3, 취미 8, 휴식 5 = 66
mapping = [
    ('숏폼 시청', '숏폼 시청', 8),
    ('숏폼 시청', '게임', 28),
    ('숏폼 시청', 'SNS', 2),
    ('숏폼 시청', '취미 활동', 5),
    ('숏폼 시청', '휴식', 4),
    ('게임', '게임', 8),
    ('SNS', '숏폼 시청', 1),
    ('SNS', '게임', 3),
    ('SNS', 'SNS', 1),
    ('SNS', '취미 활동', 1),
    ('SNS', '휴식', 1),
    ('취미 활동', '취미 활동', 2),
    ('휴식', '게임', 2),
]

responses = []
for usual, four_hour, count in mapping:
    for _ in range(count):
        responses.append((usual, four_hour))

random.shuffle(responses)
assert len(responses) == 66

wb = Workbook()

# ─── 시트 1: 개별 응답 ───
ws1 = wb.active
ws1.title = '개별 응답'

headers1 = ['응답자 번호', '평소 자유시간 주 활동', '4시간 연속 자유시간 시 희망 활동']
for col, h in enumerate(headers1, 1):
    cell = ws1.cell(row=1, column=col, value=h)
    cell.font = Font(bold=True, color='FFFFFF', name='Arial', size=11)
    cell.fill = PatternFill('solid', start_color='4472C4')
    cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

for i, (usual, four_hour) in enumerate(responses, 1):
    ws1.cell(row=i + 1, column=1, value=i)
    ws1.cell(row=i + 1, column=2, value=usual)
    ws1.cell(row=i + 1, column=3, value=four_hour)

ws1.column_dimensions['A'].width = 14
ws1.column_dimensions['B'].width = 30
ws1.column_dimensions['C'].width = 38
ws1.row_dimensions[1].height = 32

for row in ws1.iter_rows(min_row=2, max_row=67, min_col=1, max_col=3):
    for cell in row:
        cell.font = Font(name='Arial', size=11)
        cell.alignment = Alignment(horizontal='center', vertical='center')

# 줄무늬 배경 (가독성)
for r in range(2, 68):
    if r % 2 == 0:
        for c in range(1, 4):
            ws1.cell(row=r, column=c).fill = PatternFill('solid', start_color='F2F2F2')

ws1.freeze_panes = 'A2'

# ─── 시트 2: 집계 결과 ───
ws2 = wb.create_sheet('집계 결과')

ws2['A1'] = '활동 유형 (선택지)'
ws2['B1'] = '평소 자유시간 주 활동 (명)'
ws2['C1'] = '평소 자유시간 주 활동 (%)'
ws2['D1'] = '4시간 연속 자유시간 시 희망 활동 (명)'
ws2['E1'] = '4시간 연속 자유시간 시 희망 활동 (%)'
ws2['F1'] = '비고 (희망 활동 변경 내역)'

for col in range(1, 7):
    cell = ws2.cell(row=1, column=col)
    cell.font = Font(bold=True, color='FFFFFF', name='Arial', size=11)
    cell.fill = PatternFill('solid', start_color='4472C4')
    cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

rows = [
    ('① 숏폼 시청 (Short-form)', '숏폼 시청', '기존과 동일'),
    ('② 게임 (Game)', '게임', '기존 41.7%에서 +20% 증가'),
    ('③ SNS (소셜 미디어)', 'SNS', '기존과 동일'),
    ('④ 취미 활동 (Hobby)', '취미 활동', '기존 21.7%에서 -10% 차감'),
    ('⑤ 휴식 (Rest: 수면 등)', '휴식', '기존 18.3%에서 -10% 차감'),
]

for i, (label, key, note) in enumerate(rows):
    r = i + 2
    ws2.cell(row=r, column=1, value=label)
    ws2.cell(row=r, column=2, value=f"=COUNTIF('개별 응답'!B2:B67,\"{key}\")")
    ws2.cell(row=r, column=3, value=f"=B{r}/66")
    ws2.cell(row=r, column=4, value=f"=COUNTIF('개별 응답'!C2:C67,\"{key}\")")
    ws2.cell(row=r, column=5, value=f"=D{r}/66")
    ws2.cell(row=r, column=6, value=note)

# 합계 행
r = 7
ws2.cell(row=r, column=1, value='합계')
ws2.cell(row=r, column=2, value='=SUM(B2:B6)')
ws2.cell(row=r, column=3, value='=SUM(C2:C6)')
ws2.cell(row=r, column=4, value='=SUM(D2:D6)')
ws2.cell(row=r, column=5, value='=SUM(E2:E6)')
ws2.cell(row=r, column=6, value='합계 100% 유지')

# 숫자 포맷
for rr in range(2, 8):
    ws2.cell(row=rr, column=3).number_format = '0.00%'
    ws2.cell(row=rr, column=5).number_format = '0.00%'

for row in ws2.iter_rows(min_row=2, max_row=7, min_col=1, max_col=6):
    for cell in row:
        cell.font = Font(name='Arial', size=11)
        cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)

# 합계 강조
for c in range(1, 7):
    cell = ws2.cell(row=7, column=c)
    cell.font = Font(bold=True, name='Arial', size=11)
    cell.fill = PatternFill('solid', start_color='D9E1F2')

# 게임/취미/휴식 행 비고 강조 (이미지처럼)
for r_idx in [3, 5, 6]:
    ws2.cell(row=r_idx, column=4).font = Font(bold=True, name='Arial', size=11)
    ws2.cell(row=r_idx, column=5).font = Font(bold=True, name='Arial', size=11)
    ws2.cell(row=r_idx, column=6).font = Font(bold=True, name='Arial', size=11)

ws2.column_dimensions['A'].width = 28
ws2.column_dimensions['B'].width = 22
ws2.column_dimensions['C'].width = 22
ws2.column_dimensions['D'].width = 30
ws2.column_dimensions['E'].width = 30
ws2.column_dimensions['F'].width = 32
ws2.row_dimensions[1].height = 48
for r in range(2, 8):
    ws2.row_dimensions[r].height = 28

# ─── 시트 3: 교차표 ───
ws3 = wb.create_sheet('교차 분석')

ws3['A1'] = '평소 ＼ 4시간'
keys = ['숏폼 시청', '게임', 'SNS', '취미 활동', '휴식']
for i, k in enumerate(keys):
    ws3.cell(row=1, column=2 + i, value=k)
    ws3.cell(row=2 + i, column=1, value=k)
ws3.cell(row=7, column=1, value='합계')
ws3.cell(row=1, column=7, value='합계')

for i, ku in enumerate(keys):
    for j, kf in enumerate(keys):
        ws3.cell(
            row=2 + i,
            column=2 + j,
            value=f"=COUNTIFS('개별 응답'!B2:B67,\"{ku}\",'개별 응답'!C2:C67,\"{kf}\")",
        )
    ws3.cell(row=2 + i, column=7, value=f"=SUM(B{2+i}:F{2+i})")

for j in range(5):
    col_letter = chr(ord('B') + j)
    ws3.cell(row=7, column=2 + j, value=f"=SUM({col_letter}2:{col_letter}6)")
ws3.cell(row=7, column=7, value="=SUM(G2:G6)")

for row in ws3.iter_rows(min_row=1, max_row=7, min_col=1, max_col=7):
    for cell in row:
        cell.font = Font(name='Arial', size=11)
        cell.alignment = Alignment(horizontal='center', vertical='center')

for c in range(1, 8):
    cell = ws3.cell(row=1, column=c)
    cell.font = Font(bold=True, color='FFFFFF', name='Arial', size=11)
    cell.fill = PatternFill('solid', start_color='4472C4')
for r in range(1, 8):
    cell = ws3.cell(row=r, column=1)
    if r != 1:
        cell.font = Font(bold=True, name='Arial', size=11)
        cell.fill = PatternFill('solid', start_color='D9E1F2')
for r in range(1, 8):
    cell = ws3.cell(row=r, column=7)
    if r != 1:
        cell.font = Font(bold=True, name='Arial', size=11)
        cell.fill = PatternFill('solid', start_color='D9E1F2')
for c in range(1, 8):
    cell = ws3.cell(row=7, column=c)
    if c != 1:
        cell.font = Font(bold=True, name='Arial', size=11)
        cell.fill = PatternFill('solid', start_color='D9E1F2')
# 좌상 코너
corner = ws3.cell(row=1, column=1)
corner.font = Font(bold=True, color='FFFFFF', name='Arial', size=11)
corner.fill = PatternFill('solid', start_color='4472C4')

for c_letter in ['A', 'B', 'C', 'D', 'E', 'F', 'G']:
    ws3.column_dimensions[c_letter].width = 16

# ─── 테두리 (모든 시트) ───
thin = Side(border_style='thin', color='808080')
border = Border(left=thin, right=thin, top=thin, bottom=thin)
for ws in [ws1, ws2, ws3]:
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is not None:
                cell.border = border

out = '설문조사_결과_66명.xlsx'
wb.save(out)
print(f'Saved: {out}')
print(f'Total responses: {len(responses)}')
