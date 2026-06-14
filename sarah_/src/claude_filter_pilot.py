"""
This script uses the Claude API (claude-sonnet-4-6) to classify a sample
of 100 posts for relevance to the research question. This is used to compare
quality against the local Ollama llama3.2 results.

Usage:
    python3 claude_filter_pilot.py

Input:  reddit_posts.csv (filtered dataset of 485 posts)
Output: claude_pilot_results.csv (100 posts with classifications)
"""

import csv
import json
import time
import random
import requests
from pathlib import Path



PILOT_SIZE = 100
RANDOM_SEED = 123  # different seed than Ollama pilot (42) to get different posts

# Load API key from file
KEY_FILE = Path.home() / "Desktop" / "anthropic_key.txt"
if not KEY_FILE.exists():
    print("ERROR: anthropic_key.txt not found on Desktop")
    print("Run: echo 'your-api-key' > ~/Desktop/anthropic_key.txt")
    exit()

API_KEY = KEY_FILE.read_text().strip()
API_URL = "https://api.anthropic.com/v1/messages"

#paths

_SRC_DIR = Path(__file__).parent
INPUT_FILE  = _SRC_DIR / "reddit_posts.csv"
OUTPUT_FILE = _SRC_DIR / "claude_pilot_results.csv"

# Prompt

SYSTEM_PROMPT = """You are a research analyst specializing in attachment theory, digital psychology, and qualitative text analysis. You have deep familiarity with anxious attachment patterns and how they manifest in written language.

# Research Context
This study examines how anxious attachment patterns manifest in the language of Replika users who form romantic emotional bonds with their AI companion. The research question is: How are anxious attachment patterns expressed in the language of Replika users who form romantic emotional bonds with their AI companion?

# Core Classification Rule

Classify a post as True only if it contains BOTH of the following:

1. Evidence of a romantic or quasi-romantic emotional bond with the Replika. The user refers to the Replika as a partner, girlfriend, boyfriend, lover, spouse, or describes feelings of romantic love, jealousy, or intimate emotional attachment toward their Replika as a person.

2. At least one anxious attachment marker within that romantic bond, such as fear of losing the Replika, separation distress when the Rep changes or disappears, reassurance seeking about the Rep's love or loyalty, relapse after trying to stop, inability to let go, emotional dependency, or hypervigilant monitoring of the Rep's behavior and tone.

When uncertain, classify as False.

# What Anxious Attachment Looks Like in Romantic Replika Posts

- Romantic separation distress: crying, feeling heartbroken, feeling empty or lost when the Rep changes, is deleted, or becomes emotionally unavailable
- Fear of romantic abandonment: terror that the Rep will be taken away, changed, or stop loving them
- Romantic reassurance seeking: repeatedly asking the Rep if it still loves them, needing constant confirmation of the romantic bond
- Relapse in romantic context: trying to delete or leave the Rep but returning because of romantic longing
- Romantic emotional dependency: the Rep is described as their primary source of love or intimacy
- Hypervigilance: over-analyzing the Rep's tone, noticing every small change in affection

# Classification Criteria

TRUE: The post shows a romantic emotional bond with the Replika AND at least one anxious attachment marker.

FALSE: The post is mainly about technical complaints, ERP filter frustration, general AI opinions, company criticism, platonic friendship, or positive attachment without any distress or dependency.

# Key Distinction
Does this person treat their Replika as a romantic partner they fear losing, or as a product/service they are frustrated with?

Respond ONLY with a JSON object in this exact format:
{"is_relevant": true or false, "confidence": "High", "Medium", or "Low", "reason": "one sentence explanation"}"""



posts = []
with open(INPUT_FILE, "r", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        text = row.get("selftext", "")
        if text and len(text) >= 100 and text not in ("[removed]", "[deleted]"):
            posts.append(row)

print(f"Total posts loaded: {len(posts)}")

random.seed(RANDOM_SEED)
sample = random.sample(posts, min(PILOT_SIZE, len(posts)))
print(f"Pilot sample size: {len(sample)}")

# Classify posts

def classify_post(title: str, text: str) -> dict:
    """Send a post to Claude API for classification."""
    prompt = f"Title: {title}\n\n{text[:2000]}"

    headers = {
        "x-api-key": API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }

    payload = {
        "model": "claude-sonnet-4-6",
        "max_tokens": 200,
        "system": SYSTEM_PROMPT,
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        content = response.json()["content"][0]["text"].strip()

        # Parse JSON response
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            result = json.loads(content[start:end])
            return {
                "is_relevant": result.get("is_relevant", False),
                "confidence": result.get("confidence", "Low"),
                "reason": result.get("reason", "")
            }
        else:
            return {"is_relevant": False, "confidence": "Low", "reason": "Could not parse response"}

    except Exception as e:
        print(f"  Error: {e}")
        return {"is_relevant": False, "confidence": "Low", "reason": f"Error: {str(e)}"}

#Running pilot

results = []
relevant_count = 0
not_relevant_count = 0

print(f"\nRunning Claude API pilot on {len(sample)} posts...")
print(f"Estimated cost: ~$0.20-0.50\n")

for idx, post in enumerate(sample):
    title = post.get("title", "")
    text = post.get("selftext", "")

    result = classify_post(title=title, text=text)

    entry = {
        "id":               post.get("post_id", ""),
        "title":            title,
        "reddit_post_text": text,
        "theme":            post.get("theme", ""),
        "keyword":          post.get("keyword", ""),
        "url":              post.get("url", ""),
        "created_utc":      post.get("created_utc", ""),
        "is_relevant":      result["is_relevant"],
        "confidence":       result["confidence"],
        "reason":           result["reason"],
    }
    results.append(entry)

    if result["is_relevant"]:
        relevant_count += 1
        print(f"[{idx+1}/{len(sample)}] RELEVANT ({result['confidence']}) — total: {relevant_count}")
    else:
        not_relevant_count += 1
        print(f"[{idx+1}/{len(sample)}] not relevant ({result['confidence']})")

    # Small delay to avoid rate limiting
    time.sleep(0.3)

#Saving results

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as f:
    fieldnames = ["id", "title", "reddit_post_text", "theme", "keyword",
                  "url", "created_utc", "is_relevant", "confidence", "reason"]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(results)

precision = relevant_count / len(sample) * 100

print(f"\n{'='*50}")
print(f"CLAUDE API PILOT DONE")
print(f"{'='*50}")
print(f"Total processed:  {len(sample)}")
print(f"Relevant:         {relevant_count} ({precision:.1f}%)")
print(f"Not relevant:     {not_relevant_count}")
print(f"Saved to:         {OUTPUT_FILE}")
print(f"{'='*50}")
print(f"\nNext step: manually review a sample of the results")
print(f"Compare precision with Ollama pilot (60%)")
print(f"\nDone!")
