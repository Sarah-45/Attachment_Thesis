import csv
import json
import time
import random

from ollama import chat
from ollama import ChatResponse

from pathlib import Path

from constants import SYSTEM_PROMPT
from models import PostRelevance




# Set PILOT_MODE = True to run on 100 random posts first.
# Check quality manually, then set to False for the full dataset.
PILOT_MODE = False
PILOT_SIZE = 100

# Paths

_SRC_DIR = Path(__file__).parent.parent

PROGRESS_FILE   = _SRC_DIR / "progress.json"
OUTPUT_FILE     = _SRC_DIR / "relevant_posts.csv"
PILOT_FILE      = _SRC_DIR / "pilot_posts.csv"



def run_program() -> dict:

    reddit_posts = collect_reddit_posts()
    print(f"Total posts loaded: {len(reddit_posts)}")

    # Clean: remove deleted, removed, or too short posts
    cleaned_posts = []
    for rp in reddit_posts:
        text = rp.get("selftext", "")
        if not text:
            continue
        if text.strip() in ("[removed]", "[deleted]", ""):
            continue
        if len(text) < 100:
            continue
        cleaned_posts.append(rp)

    print(f"Posts after cleaning: {len(cleaned_posts)}")

    if PILOT_MODE:
        print(f"\n--- PILOT MODE: running on {PILOT_SIZE} random posts ---")
        print(f"--- After pilot, check quality manually, then set PILOT_MODE = False ---\n")

        random.seed(42)
        pilot_posts = random.sample(cleaned_posts, min(PILOT_SIZE, len(cleaned_posts)))

        relevant_posts = []
        not_relevant = 0

        for idx, rp in enumerate(pilot_posts):
            text  = rp.get("selftext", "")
            title = rp.get("title", "")

            result = classify_post(title=title, text=text)

            if result["is_relevant"]:
                entry = build_entry(rp, idx, result)
                relevant_posts.append(entry)
                print(f"[{idx+1}/{PILOT_SIZE}] RELEVANT ({result['confidence']}) — total: {len(relevant_posts)}")
            else:
                not_relevant += 1
                print(f"[{idx+1}/{PILOT_SIZE}] not relevant ({result['confidence']})")

            time.sleep(0.1)

        _save_results(relevant_posts, PILOT_FILE)

        print(f"\n{'='*50}")
        print(f"PILOT DONE")
        print(f"Processed:     {PILOT_SIZE}")
        print(f"Relevant:      {len(relevant_posts)}")
        print(f"Not relevant:  {not_relevant}")
        print(f"Precision:     {len(relevant_posts)/PILOT_SIZE*100:.1f}%")
        print(f"Saved to:      {PILOT_FILE}")
        print(f"{'='*50}")
        print(f"\nNext step: review pilot_posts.csv manually.")
        print(f"If quality is good, set PILOT_MODE = False and run again.")

        return {"status": "pilot_done", "relevant": len(relevant_posts)}


    # Resume logic
    start_idx = 0
    relevant_posts = []

    if PROGRESS_FILE.exists():
        with open(PROGRESS_FILE, "r") as f:
            progress = json.load(f)
            start_idx = progress.get("last_processed_idx", 0) + 1
            print(f"Resuming from post {start_idx}")
    else:
        print("Starting fresh run")

    if OUTPUT_FILE.exists() and OUTPUT_FILE.stat().st_size > 0:
        with open(OUTPUT_FILE, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            relevant_posts = list(reader)
        print(f"Loaded {len(relevant_posts)} previously found relevant posts")

    not_relevant = 0

    for idx in range(start_idx, len(cleaned_posts)):
        rp = cleaned_posts[idx]
        text  = rp.get("selftext", "")
        title = rp.get("title", "")

        result = classify_post(title=title, text=text)

        if result["is_relevant"]:
            entry = build_entry(rp, idx, result)
            relevant_posts.append(entry)
            print(f"[{idx}] RELEVANT ({result['confidence']}) — total: {len(relevant_posts)}")
        else:
            not_relevant += 1

        # Save progress every 25 posts
        if (idx + 1) % 25 == 0:
            total_done = idx + 1
            precision  = len(relevant_posts) / total_done * 100
            print(f"--- [{total_done}/{len(cleaned_posts)}] relevant: {len(relevant_posts)} ({precision:.1f}%) ---")
            _save_progress(idx)
            _save_results(relevant_posts, OUTPUT_FILE)

        time.sleep(0.1)

    # Final save
    _save_progress(len(cleaned_posts) - 1)
    _save_results(relevant_posts, OUTPUT_FILE)

    total_done = len(cleaned_posts) - start_idx
    print(f"\n{'='*50}")
    print(f"DONE")
    print(f"Total processed: {total_done}")
    print(f"Relevant:        {len(relevant_posts)}")
    print(f"Not relevant:    {not_relevant}")
    if total_done > 0:
        print(f"Precision:       {len(relevant_posts)/total_done*100:.1f}%")
    print(f"Saved to:        {OUTPUT_FILE}")
    print(f"{'='*50}")

    return {"status": "ok", "relevant": len(relevant_posts)}


# Helpers
def build_entry(rp: dict, idx: int, result: dict) -> dict:
    """Build a result entry from a post and classification result."""
    return {
        "id":               rp.get("post_id", idx),
        "title":            rp.get("title", ""),
        "reddit_post_text": rp.get("selftext", ""),
        "theme":            rp.get("theme", ""),
        "keyword":          rp.get("keyword", ""),
        "url":              rp.get("url", ""),
        "created_utc":      rp.get("created_utc", ""),
        "confidence":       result.get("confidence", ""),
    }


def _save_progress(idx: int):
    """Save current progress index."""
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"last_processed_idx": idx}, f)


def _save_results(relevant_posts: list[dict], output_file: Path):
    """Save current relevant posts to CSV."""
    with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
        fieldnames = [
            "id", "title", "reddit_post_text", "theme",
            "keyword", "url", "created_utc", "confidence"
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(relevant_posts)


def classify_post(title: str, text: str) -> dict:
    """Send a post to Ollama for relevance classification."""
    prompt = f"Title: {title}\n\n{text[:2000]}"

    try:
        response: ChatResponse = chat(
            model='llama3.2:latest',
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
            format=PostRelevance.model_json_schema(),
        )
        result = PostRelevance.model_validate_json(response.message.content)
        return result.model_dump()

    except Exception as e:
        print(f"Error: {e}")
        return {"is_relevant": False, "confidence": "Low"}


def collect_reddit_posts(
    csv_path: Path = _SRC_DIR / "reddit_posts.csv"
) -> list[dict]:
    """Load posts from CSV as list of dicts."""
    posts = []
    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            posts.append(dict(row))
    return posts


run_program()
