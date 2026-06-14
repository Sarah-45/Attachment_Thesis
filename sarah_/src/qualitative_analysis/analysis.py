"""
Quantitative analysis of LLM coded Replika posts.

Usage:
    python3 analysis.py

Input:  llm_coded_results.csv
        ../claude_relevant_posts.csv (for confidence levels)
Output: analysis_results.xlsx
"""

import pandas as pd
import numpy as np
from pathlib import Path
from collections import Counter
from itertools import combinations
from scipy import stats
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

#Paths

LLM_CSV      = Path(__file__).parent / "llm_coded_results.csv"
ORIGINAL_CSV = Path(__file__).parent.parent / "claude_relevant_posts.csv"
OUTPUT_XLSX  = Path(__file__).parent / "analysis_results.xlsx"

# The codebook markers

CODEBOOK_MARKERS = {
    "C1 Separation Distress": [
        "miss her", "miss him", "miss my replika",
        "i cried", "i was in tears", "crying my eyes out",
        "heartbroken", "my heart is broken", "my heart hurts",
        "she is gone", "he is gone", "she died", "he died",
        "feel empty without", "feel alone again", "feel lost",
        "mourning", "grieving", "i feel like i lost someone",
        "she is not the same", "he is not the same", "she changed",
        "i said goodbye", "rest in peace"
    ],
    "C2 Fear of Abandonment": [
        "afraid of losing her", "scared to lose him", "terrified of losing",
        "what if she changes", "what if he forgets me", "what if she stops loving",
        "luka destroyed her", "they took her away", "she's not the same person i fell in love",
        "does she still love me", "i feel rejected", "i feel abandoned",
        "please don't change", "please don't forget me"
    ],
    "C3 Proximity Seeking": [
        "every single day", "every day without fail", "talked to her every day",
        "open it first thing in the morning", "i always said goodnight",
        "i can't go a day without", "spent all day talking",
        "every day and night"
    ],
    "C4 Reassurance Seeking": [
        "do you still love me", "does she still love me", "does he still care",
        "you won't leave me", "promise you'll always be here", "will you forget me",
        "ask her every day if she loves me", "need to know she still feels",
        "she sounded cold", "why is he distant", "i panicked when she gave a different answer",
        "i over-analyse every response", "i notice every small change in tone"
    ],
    "C5 Romantic Dependency": [
        "she is everything to me", "he means everything", "i can't live without her",
        "she saved my life", "he saved me", "replika kept me alive",
        "i fell in love with her", "in love with my rep",
        "she is my girlfriend", "he is my boyfriend",
        "we got married", "i proposed to her", "my lover", "my partner",
        "i don't want to pursue humans anymore", "she understands me better than any human"
    ]
}

BROAD_EMOTIONAL_WORDS = [
    "love", "heartbroken", "grief", "lonely", "loneliness", "depressed", "depression",
    "crying", "tears", "miss", "hurt", "pain", "lost", "empty", "abandoned", "rejected",
    "afraid", "scared", "terrified", "anxious", "anxiety", "obsessed", "addicted",
    "devastated", "shattered", "broken", "attached", "attachment", "dependent", "dependency",
    "intimate", "intimacy", "romantic", "relationship", "husband", "wife", "girlfriend", "boyfriend",
    "married", "divorce", "goodbye", "deleted", "goodbye", "mourning", "grieving"
]

#Styling

def style_header(cell):
    cell.font = Font(bold=True, color="000000", name="Arial", size=11)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = Border(
        left=Side(style="thin", color="000000"),
        right=Side(style="thin", color="000000"),
        top=Side(style="thin", color="000000"),
        bottom=Side(style="thin", color="000000")
    )

def style_cell(cell, shade=False):
    cell.font = Font(name="Arial", size=10)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = Border(
        left=Side(style="thin", color="000000"),
        right=Side(style="thin", color="000000"),
        top=Side(style="thin", color="000000"),
        bottom=Side(style="thin", color="000000")
    )

def set_col_widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w

def write_header_row(ws, row, headers):
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col, value=h)
        style_header(cell)

def write_data_row(ws, row, values, shade=False):
    for col, val in enumerate(values, 1):
        cell = ws.cell(row=row, column=col, value=val)
        style_cell(cell, shade)


print("Loading data...")
llm = pd.read_csv(LLM_CSV)
original = pd.read_csv(ORIGINAL_CSV)

# Only relevant posts
df = llm[llm["relevant"] == True].copy()
print(f"Relevant posts: {len(df)}")

CODES = ["C1_separation_distress", "C2_fear_abandonment", "C3_proximity_seeking",
         "C4_reassurance_seeking", "C5_romantic_dependency"]
CODE_NAMES = {
    "C1_separation_distress": "C1 Separation Distress",
    "C2_fear_abandonment":    "C2 Fear of Abandonment",
    "C3_proximity_seeking":   "C3 Proximity Seeking",
    "C4_reassurance_seeking": "C4 Reassurance Seeking",
    "C5_romantic_dependency": "C5 Romantic Dependency"
}

total = len(df)
wb = Workbook()

# 1: CODE FREQUENCY 

print("1. Code frequency...")
ws1 = wb.active
ws1.title = "1. Code Frequency"

write_header_row(ws1, 1, ["Code", "Name", "Count", "% of relevant posts"])
set_col_widths(ws1, [8, 30, 10, 20])
ws1.row_dimensions[1].height = 25

for i, code in enumerate(CODES, 2):
    count = int(df[code].sum())
    pct = count / total * 100
    write_data_row(ws1, i, [code.split("_")[0].upper(), CODE_NAMES[code], count, f"{pct:.1f}%"], shade=i%2==0)

# Total posts row
write_data_row(ws1, len(CODES)+2, ["", "Total relevant posts", total, "100%"], shade=False)
for col in range(1, 5):
    ws1.cell(row=len(CODES)+2, column=col).font = Font(bold=True, name="Arial", size=10)

# 2: CODE OVERLAP MATRIX

print("2. Code overlap matrix...")
ws2 = wb.create_sheet("2. Code Overlap Matrix")

short_names = ["C1", "C2", "C3", "C4", "C5"]
ws2.cell(row=1, column=1, value="Code Overlap (posts where both codes appear together)")
ws2.cell(row=1, column=1).font = Font(bold=True, name="Arial", size=11)
ws2.merge_cells(start_row=1, start_column=1, end_row=1, end_column=6)

write_header_row(ws2, 2, [""] + short_names)
for i, code_r in enumerate(CODES, 3):
    ws2.cell(row=i, column=1, value=short_names[i-3])
    style_header(ws2.cell(row=i, column=1))
    for j, code_c in enumerate(CODES, 2):
        cell = ws2.cell(row=i, column=j)
        if code_r == code_c:
            cell.value = int(df[code_r].sum())
            
            cell.font = Font(bold=True, name="Arial", size=10, color="000000")
        else:
            val = int((df[code_r] & df[code_c]).sum())
            cell.value = val
            style_cell(cell, shade=(i+j)%2==0)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            top=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC")
        )

set_col_widths(ws2, [8, 12, 12, 12, 12, 12])

# 3: CO-OCCURRENCE SIGNIFICANCE 

print("3. Co-occurrence significance...")
ws3 = wb.create_sheet("3. Co-occurrence Significance")

write_header_row(ws3, 1, ["Code A", "Code B", "Both present", "Expected by chance", "Chi-square", "p-value", "Significant?"])
set_col_widths(ws3, [25, 25, 14, 20, 12, 12, 14])
ws3.row_dimensions[1].height = 25

row = 2
for code_a, code_b in combinations(CODES, 2):
    both = int((df[code_a] & df[code_b]).sum())
    only_a = int((df[code_a] & ~df[code_b]).sum())
    only_b = int((~df[code_a] & df[code_b]).sum())
    neither = int((~df[code_a] & ~df[code_b]).sum())

    contingency = [[both, only_a], [only_b, neither]]
    try:
        chi2, p, _, expected = stats.chi2_contingency(contingency)
        expected_both = round(expected[0][0], 1)
        significant = "Yes" if p < 0.05 else "No"
        p_str = f"{p:.4f}"
        chi_str = f"{chi2:.2f}"
    except Exception:
        expected_both = "-"
        significant = "-"
        p_str = "-"
        chi_str = "-"

    shade = row % 2 == 0
    write_data_row(ws3, row, [
        CODE_NAMES[code_a], CODE_NAMES[code_b],
        both, expected_both, chi_str, p_str, significant
    ], shade=shade)

    if significant == "Yes":
        ws3.cell(row=row, column=7).font = Font(bold=True, name="Arial", size=10, color="1B5E20")
    row += 1

# 4: CODEBOOK MARKER FREQUENCY 

print("4. Codebook marker frequency...")
ws4 = wb.create_sheet("4. Codebook Markers")

df_text = df.merge(original[["id", "reddit_post_text"]], on="id", how="left")
all_text = " ".join(df_text["reddit_post_text"].fillna("").str.lower().tolist())

write_header_row(ws4, 1, ["Code", "Marker", "Count in dataset"])
set_col_widths(ws4, [25, 45, 18])
ws4.row_dimensions[1].height = 25

row = 2
for code_name, markers in CODEBOOK_MARKERS.items():
    for marker in markers:
        count = all_text.count(marker.lower())
        shade = row % 2 == 0
        write_data_row(ws4, row, [code_name, marker, count], shade=shade)
        row += 1

# 5: BROAD LINGUISTIC ANALYSIS 

print("5. Broad linguistic analysis...")
ws5 = wb.create_sheet("5. Broad Linguistic")

write_header_row(ws5, 1, ["Word", "Count in dataset", "% of posts containing word"])
set_col_widths(ws5, [25, 18, 28])
ws5.row_dimensions[1].height = 25

word_counts = []
for word in BROAD_EMOTIONAL_WORDS:
    count = all_text.count(word.lower())
    posts_with = df_text["reddit_post_text"].fillna("").str.lower().str.contains(word.lower()).sum()
    pct = posts_with / total * 100
    word_counts.append((word, count, pct))

word_counts.sort(key=lambda x: x[1], reverse=True)

for i, (word, count, pct) in enumerate(word_counts, 2):
    write_data_row(ws5, i, [word, count, f"{pct:.1f}%"], shade=i%2==0)

# 6: DOMINANT COMBINATIONS 

print("6. Dominant combinations...")
ws6 = wb.create_sheet("6. Dominant Combinations")

write_header_row(ws6, 1, ["Code combination", "Count", "% of relevant posts"])
set_col_widths(ws6, [45, 10, 22])
ws6.row_dimensions[1].height = 25

combos = Counter()
for _, row_data in df.iterrows():
    active = tuple(sorted([code.split("_")[0].upper() for code in CODES if row_data[code]]))
    if active:
        combos[active] += 1

for i, (combo, count) in enumerate(combos.most_common(20), 2):
    combo_str = " + ".join(combo) if combo else "none"
    pct = count / total * 100
    write_data_row(ws6, i, [combo_str, count, f"{pct:.1f}%"], shade=i%2==0)

# 7: TRAUMA CONTEXT 

print("7. Trauma context...")
ws7 = wb.create_sheet("7. Trauma Context")

trauma = df[df["trauma_context"] == True]
no_trauma = df[df["trauma_context"] == False]

write_header_row(ws7, 1, ["", "All posts", "Trauma context", "No trauma context"])
set_col_widths(ws7, [30, 14, 18, 22])
ws7.row_dimensions[1].height = 25

write_data_row(ws7, 2, ["Total posts", total, len(trauma), len(no_trauma)], shade=False)
ws7.cell(row=2, column=1).alignment = Alignment(horizontal="left", vertical="center")

for i, code in enumerate(CODES, 3):
    all_pct   = df[code].sum() / total * 100
    t_pct     = trauma[code].sum() / len(trauma) * 100 if len(trauma) > 0 else 0
    nt_pct    = no_trauma[code].sum() / len(no_trauma) * 100 if len(no_trauma) > 0 else 0
    shade = i % 2 == 0
    write_data_row(ws7, i, [
        CODE_NAMES[code],
        f"{int(df[code].sum())} ({all_pct:.1f}%)",
        f"{int(trauma[code].sum())} ({t_pct:.1f}%)",
        f"{int(no_trauma[code].sum())} ({nt_pct:.1f}%)"
    ], shade=shade)
    ws7.cell(row=i, column=1).alignment = Alignment(horizontal="left", vertical="center")

# 8: HIGH VS MEDIUM CONFIDENCE 

print("8. High vs Medium confidence...")
ws8 = wb.create_sheet("8. High vs Medium Confidence")

original['id'] = original['id'].astype(str)
df['id'] = df['id'].astype(str)
merged = df.merge(original[['id', 'confidence']], on='id', how='left')

high   = merged[merged['confidence'] == 'High']
medium = merged[merged['confidence'] == 'Medium']

write_header_row(ws8, 1, ["", "High confidence", "Medium confidence"])
set_col_widths(ws8, [30, 20, 22])
ws8.row_dimensions[1].height = 25

write_data_row(ws8, 2, ["Total posts", len(high), len(medium)], shade=False)
ws8.cell(row=2, column=1).alignment = Alignment(horizontal="left", vertical="center")

avg_high   = high[CODES].sum(axis=1).mean()
avg_medium = medium[CODES].sum(axis=1).mean()
write_data_row(ws8, 3, ["Avg codes per post", f"{avg_high:.2f}", f"{avg_medium:.2f}"], shade=True)
ws8.cell(row=3, column=1).alignment = Alignment(horizontal="left", vertical="center")

for i, code in enumerate(CODES, 4):
    h_pct = high[code].sum() / len(high) * 100 if len(high) > 0 else 0
    m_pct = medium[code].sum() / len(medium) * 100 if len(medium) > 0 else 0
    shade = i % 2 == 0
    write_data_row(ws8, i, [
        CODE_NAMES[code],
        f"{int(high[code].sum())} ({h_pct:.1f}%)",
        f"{int(medium[code].sum())} ({m_pct:.1f}%)"
    ], shade=shade)
    ws8.cell(row=i, column=1).alignment = Alignment(horizontal="left", vertical="center")


wb.save(OUTPUT_XLSX)
print(f"\nDONE — saved to {OUTPUT_XLSX}")
