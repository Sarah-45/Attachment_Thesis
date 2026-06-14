"""
Compares manual coding with LLM coding to calculate inter-rater agreement.

Usage:
    python3 validation.py

Input:  codebook_manual_check.xlsx (manual coding)
        llm_coded_results.csv (LLM coding)
Output: validation_results.csv
"""

import pandas as pd
from pathlib import Path

MANUAL_XLS  = Path(__file__).parent / "codebook_manual_check.xlsx"
LLM_CSV     = Path(__file__).parent / "llm_coded_results.csv"
OUTPUT_CSV  = Path(__file__).parent / "validation_results.csv"


manual = pd.read_excel(MANUAL_XLS)
llm    = pd.read_csv(LLM_CSV)

# Rename manual columns to standard names
manual = manual.rename(columns={
    'Post ID':              'id',
    'Title':                'title',
    'C1\nSep. Distress':    'manual_C1',
    'C2\nFear Abandon.':    'manual_C2',
    'C3\nProx. Seeking':    'manual_C3',
    'C4\nReassu. Seeking':  'manual_C4',
    'C7\nRom. Dependency':  'manual_C5',  # originally named C7, renamed to C5
    'Best Quote':           'manual_quote',
})

# Convert manual: 1 = True, NaN = False
for c in ['manual_C1', 'manual_C2', 'manual_C3', 'manual_C4', 'manual_C5']:
    if c in manual.columns:
        manual[c] = manual[c].fillna(0).astype(int).astype(bool)
    else:
        print(f"WARNING: column {c} not found, available: {manual.columns.tolist()}")
        manual[c] = False

manual['id'] = manual['id'].astype(str)
llm['id']    = llm['id'].astype(str)

# Merge
merged = manual.merge(
    llm[['id', 'C1_separation_distress', 'C2_fear_abandonment',
         'C3_proximity_seeking', 'C4_reassurance_seeking', 'C5_romantic_dependency']],
    on='id', how='inner'
)

print(f"Posts in manual coding:   {len(manual)}")
print(f"Posts matched in LLM CSV: {len(merged)}")
print(f"Posts not found in LLM:   {len(manual) - len(merged)}")
print()

# Compare
code_map = {
    'C1': ('manual_C1', 'C1_separation_distress', 'Separation Distress'),
    'C2': ('manual_C2', 'C2_fear_abandonment',    'Fear of Abandonment'),
    'C3': ('manual_C3', 'C3_proximity_seeking',   'Proximity Seeking'),
    'C4': ('manual_C4', 'C4_reassurance_seeking', 'Reassurance Seeking'),
    'C5': ('manual_C5', 'C5_romantic_dependency', 'Romantic Dependency'),
}

rows = []

for idx, post in merged.iterrows():
    row = {
        'id':    post['id'],
        'title': post['title'],
    }
    for code, (mc, lc, name) in code_map.items():
        m_val = bool(post[mc])
        l_val = bool(post[lc])
        row[f'manual_{code}']  = int(m_val)
        row[f'llm_{code}']     = int(l_val)
        row[f'agree_{code}']   = 'YES' if m_val == l_val else 'NO'
    rows.append(row)

results_df = pd.DataFrame(rows)
results_df.to_csv(OUTPUT_CSV, index=False)


print("AGREEMENT PER CODE:")
print(f"{'Code':<30} {'Agree':>6} {'Disagree':>9} {'%':>6}")
print("-" * 55)

total_agree = 0
total_all   = 0

for code, (mc, lc, name) in code_map.items():
    agree    = (results_df[f'agree_{code}'] == 'YES').sum()
    disagree = (results_df[f'agree_{code}'] == 'NO').sum()
    total    = agree + disagree
    pct      = agree / total * 100
    total_agree += agree
    total_all   += total
    print(f"{code} {name:<25} {agree:>6} {disagree:>9} {pct:>5.1f}%")

print("-" * 55)
overall = total_agree / total_all * 100
print(f"{'OVERALL':<30} {total_agree:>6} {total_all - total_agree:>9} {overall:>5.1f}%")
print()
print(f"Saved detailed results to: {OUTPUT_CSV}")
