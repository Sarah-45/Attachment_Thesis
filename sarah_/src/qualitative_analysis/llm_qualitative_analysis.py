"""
llm_qualitative_analysis.py
Main script for qualitative coding of Replika posts using Claude API.

Usage:
    python3 llm_qualitative_analysis.py

Input:  ~/Desktop/sarah_/src/claude_relevant_posts.csv
        codebook_manual_check.xlsx (few-shot examples)
Output: llm_coded_results.csv
        llm_progress.json (resume tracker)
"""

import os
import csv
import json
import time
import requests
import pandas as pd
from pathlib import Path
from constants import MODEL, CODEBOOK_SYSTEM_PROMPT
from models import PostAnalysis

# Paths
API_KEY = os.environ.get("ANTHROPIC_API_KEY")
if not API_KEY:
    raise ValueError("ANTHROPIC_API_KEY environment variable not set.")
API_URL       = "https://api.anthropic.com/v1/messages"
INPUT_CSV = Path(__file__).parent.parent / "claude_relevant_posts.csv"
MANUAL_XLS    = Path(__file__).parent / "codebook_manual_check.xlsx"
OUTPUT_CSV    = Path(__file__).parent / "llm_coded_results.csv"
PROGRESS_FILE = Path(__file__).parent / "llm_progress.json"

# Few-Shot examples
def build_few_shot_string(manual_df, posts_df):
    """Build few-shot examples from manually coded posts."""
    col_map = {
        'C1\nSep. Distress':    'C1_separation_distress',
        'C2\nFear Abandon.':    'C2_fear_abandonment',
        'C3\nProx. Seeking':    'C3_proximity_seeking',
        'C4\nReassu. Seeking':  'C4_reassurance_seeking',
        'C7\nRom. Dependency':  'C5_romantic_dependency'
    }

    posts_lookup = {row['id']: row for _, row in posts_df.iterrows()}
    examples = []

    for _, row in manual_df.iterrows():
        post_id = str(row['Post ID'])
        if post_id not in posts_lookup:
            continue

        post  = posts_lookup[post_id]
        text  = post['reddit_post_text'][:1200]
        title = row['Title']

        codes = {v: bool(row.get(k) == 1.0) for k, v in col_map.items()}
        relevant = any(codes.values())
        quote = str(row.get('Best Quote', '')) if pd.notna(row.get('Best Quote')) else None

        output = {
            "relevant": relevant,
            "codes": codes,
            "quotes": {
                "C1": quote if codes.get('C1_separation_distress') else None,
                "C2": quote if codes.get('C2_fear_abandonment') else None,
                "C3": quote if codes.get('C3_proximity_seeking') else None,
                "C4": quote if codes.get('C4_reassurance_seeking') else None,
                "C5": quote if codes.get('C5_romantic_dependency') else None,
            },
            "trauma_context": False,
            "trauma_note": None
        }
        examples.append((title, text, output))

    # Build string from first 8 examples
    result = "\n\nFEW-SHOT EXAMPLES (how to code posts):\n"
    for i, (title, text, output) in enumerate(examples[:8], 1):
        result += f"\nEXAMPLE {i}:\nTitle: {title}\nText: {text}\nOutput: {json.dumps(output)}\n"
    return result

# API
def code_post(title, text, few_shot_str):
    user_message = f"{few_shot_str}\n\nNOW CODE THIS POST:\nTitle: {title}\nText: {text[:2000]}"

    headers = {
        "x-api-key": API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    payload = {
        "model": MODEL,
        "max_tokens": 600,
        "system": CODEBOOK_SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_message}]
    }

    for attempt in range(3):
        try:
            r = requests.post(API_URL, headers=headers, json=payload, timeout=30)
            if r.status_code == 429:
                wait = 15 * (attempt + 1)
                print(f"  Rate limit hit, waiting {wait}s...")
                time.sleep(wait)
                continue
            r.raise_for_status()
            content = r.json()["content"][0]["text"].strip()
            start = content.find("{")
            end   = content.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(content[start:end])
        except Exception as e:
            print(f"  Error: {e}")
            time.sleep(5)
    return None


def save_results(results):
    rows = [r.to_dict() for r in results]
    pd.DataFrame(rows).to_csv(OUTPUT_CSV, index=False)

def save_progress(idx):
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"last_idx": idx}, f)


def main():
    print("Loading data...")
    posts_df  = pd.read_csv(INPUT_CSV)
    manual_df = pd.read_excel(MANUAL_XLS)

    print(f"Posts to code: {len(posts_df)}")

    few_shot_str = build_few_shot_string(manual_df, posts_df)
    print("Few-shot examples built.")

    # Resume
    start_idx = 0
    results   = []

    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE) as f:
            progress  = json.load(f)
            start_idx = progress.get("last_idx", 0) + 1
        print(f"Resuming from post {start_idx}")

    if OUTPUT_CSV.exists() and OUTPUT_CSV.stat().st_size > 0:
        existing = pd.read_csv(OUTPUT_CSV)
        print(f"Loaded {len(existing)} previously coded posts")

    print(f"\nCoding {len(posts_df) - start_idx} posts...\n")

    for idx in range(start_idx, len(posts_df)):
        row     = posts_df.iloc[idx]
        post_id = str(row["id"])
        title   = str(row["title"])
        text    = str(row["reddit_post_text"])

        response = code_post(title, text, few_shot_str)

        if response:
            analysis = PostAnalysis.from_api_response(post_id, title, response)
        else:
            analysis = PostAnalysis(post_id=post_id, title=title, relevant=False, error="api_error")

        results.append(analysis)

        if analysis.relevant:
            codes_on = [k for k, v in analysis.codes.__dict__.items() if v]
            print(f"[{idx+1}/{len(posts_df)}] RELEVANT — {codes_on}")

        if (idx + 1) % 25 == 0:
            relevant_count = sum(1 for r in results if r.relevant)
            print(f"--- [{idx+1}/{len(posts_df)}] relevant so far: {relevant_count} ---")
            save_progress(idx)
            save_results(results)

        time.sleep(2)

    save_progress(len(posts_df) - 1)
    save_results(results)

    relevant_count = sum(1 for r in results if r.relevant)
    print(f"\nDONE")
    print(f"Total coded:  {len(results)}")
    print(f"Relevant:     {relevant_count}")
    print(f"Saved to:     {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
