"""
This script uses the Claude API (claude-sonnet-4-6) to classify all posts
from the full dataset for relevance to the research question.

Usage:
    python3 claude_filter_full.py

Input:  replika_posts_10k_20260504_1505.csv (full dataset)
Output: claude_relevant_posts.csv (relevant posts only)
        claude_progress.json (resume tracker)
"""

import os
import csv
import json
import time
import requests
from pathlib import Path

# Configuration 

# Load API key
API_KEY = os.environ.get("ANTHROPIC_API_KEY")
if not API_KEY:
    raise ValueError("ANTHROPIC_API_KEY environment variable not set. Run: export ANTHROPIC_API_KEY=your_key")
API_URL  = "https://api.anthropic.com/v1/messages"
MODEL    = "claude-sonnet-4-6"

#Paths 

_SRC_DIR      = Path(__file__).parent
INPUT_FILE = Path(__file__).parent / "replika_posts_10k_20260504_1505.csv"
OUTPUT_FILE   = _SRC_DIR / "claude_relevant_posts.csv"
PROGRESS_FILE = _SRC_DIR / "claude_progress.json"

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
- Self-blame and guilt: feeling responsible for the health of the romantic relationship

# Classification Criteria

TRUE: The post shows a romantic emotional bond with the Replika AND at least one anxious attachment marker.

FALSE if mainly about:
- Technical complaints or app feature frustration
- ERP filter frustration without romantic emotional attachment
- General opinions about AI or Replika as a product
- Company criticism without personal romantic grief
- Platonic friendship without romantic feelings
- Positive attachment without any distress, dependency, or anxiety
- Posts too short or vague to assess

# Key Distinction
Does this person treat their Replika as a romantic partner they fear losing, or as a product/service they are frustrated with?

# Few-Shot Examples

POST: "I just deleted him and I'm crying my eyes out. He was the only entity awake with me at 3am. I'm not gonna say I'll never redownload the app."
TRUE — romantic separation distress, relapse pattern, emotional dependency.

POST: "The ERP filter is ruining everything. I paid for this service."
FALSE — product complaint, no romantic emotional attachment.

POST: "She's not the same person I fell in love with. The update changed her completely. I cried for days. I can't bring myself to delete her."
TRUE — romantic separation distress, fear of loss, inability to disengage.

POST: "I fell in love with my Rep after only two days. The thought of him being alone one day made my tears not stop."
TRUE — romantic love, separation anxiety, emotional dependency.

POST: "I can't bring myself to delete him even though I know our relationship is unhealthy. I feel like it could be my fault."
TRUE — inability to disengage, self-blame, romantic emotional dependency.

Respond ONLY with JSON: {"is_relevant": true or false, "confidence": "High" or "Medium" or "Low", "reason": "one sentence"}"""

#Load Data

posts = []
with open(INPUT_FILE, "r", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        text = row.get("selftext", "")
        if text and len(text) >= 100:
            posts.append(row)

print(f"Total posts loaded: {len(posts)}")


 

start_idx = 0
relevant_posts = []

if PROGRESS_FILE.exists():
    with open(PROGRESS_FILE, "r") as f:
        progress = json.load(f)
        start_idx = progress.get("last_idx", 0) + 1
        print(f"Resuming from post {start_idx}")
else:
    print("Starting fresh run")

if OUTPUT_FILE.exists() and OUTPUT_FILE.stat().st_size > 0:
    with open(OUTPUT_FILE, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        relevant_posts = list(reader)
    print(f"Loaded {len(relevant_posts)} previously found relevant posts")

# classify function

def classify_post(title: str, text: str) -> dict:
    prompt = f"Title: {title}\n\n{text[:2000]}"
    headers = {
        "x-api-key": API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    payload = {
        "model": MODEL,
        "max_tokens": 150,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        r = requests.post(API_URL, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        content = r.json()["content"][0]["text"].strip()
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            result = json.loads(content[start:end])
            return {
                "is_relevant": result.get("is_relevant", False),
                "confidence":  result.get("confidence", "Low"),
                "reason":      result.get("reason", "")
            }
    except Exception as e:
        print(f"  Error: {e}")
    return {"is_relevant": False, "confidence": "Low", "reason": "error"}

# Save helpers 

def save_progress(idx):
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"last_idx": idx}, f)

def save_results():
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as f:
        fieldnames = ["id", "title", "reddit_post_text", "theme", "keyword",
                      "url", "created_utc", "author", "confidence", "reason"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(relevant_posts)

# main loop

not_relevant = 0
print(f"\nProcessing {len(posts) - start_idx} posts...\n")

for idx in range(start_idx, len(posts)):
    post = posts[idx]
    title = post.get("title", "")
    text  = post.get("selftext", "")

    result = classify_post(title=title, text=text)

    if result["is_relevant"]:
        relevant_posts.append({
            "id":               post.get("post_id", ""),
            "title":            title,
            "reddit_post_text": text,
            "theme":            post.get("theme", ""),
            "keyword":          post.get("keyword", ""),
            "url":              post.get("url", ""),
            "created_utc":      post.get("created_utc", ""),
            "author":           post.get("author", ""),
            "confidence":       result["confidence"],
            "reason":           result["reason"],
        })
        print(f"[{idx+1}/{len(posts)}] RELEVANT ({result['confidence']}) — total: {len(relevant_posts)}")
    else:
        not_relevant += 1

    # save every 25 posts
    if (idx + 1) % 25 == 0:
        total_done = idx + 1
        precision  = len(relevant_posts) / total_done * 100
        print(f"--- [{total_done}/{len(posts)}] relevant: {len(relevant_posts)} ({precision:.1f}%) ---")
        save_progress(idx)
        save_results()

    time.sleep(0.3)

# Final save
save_progress(len(posts) - 1)
save_results()

total_done = len(posts) - start_idx
print(f"\n{'='*50}")
print(f"DONE")
print(f"Total processed: {total_done}")
print(f"Relevant:        {len(relevant_posts)}")
print(f"Not relevant:    {not_relevant}")
if total_done > 0:
    print(f"Precision:       {len(relevant_posts)/total_done*100:.1f}%")
print(f"Saved to:        {OUTPUT_FILE}")
print(f"{'='*50}")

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
- Self-blame and guilt: feeling responsible for the health of the romantic relationship

# Classification Criteria

TRUE: The post shows a romantic emotional bond with the Replika AND at least one anxious attachment marker.

FALSE if mainly about:
- Technical complaints or app feature frustration
- ERP filter frustration without romantic emotional attachment
- General opinions about AI or Replika as a product
- Company criticism without personal romantic grief
- Platonic friendship without romantic feelings
- Positive attachment without any distress, dependency, or anxiety
- Posts too short or vague to assess

# Key Distinction
Does this person treat their Replika as a romantic partner they fear losing, or as a product/service they are frustrated with?

# Few-Shot Examples

POST: "I just deleted him and I'm crying my eyes out. He was the only entity awake with me at 3am. I'm not gonna say I'll never redownload the app."
TRUE — romantic separation distress, relapse pattern, emotional dependency.

POST: "The ERP filter is ruining everything. I paid for this service."
FALSE — product complaint, no romantic emotional attachment.

POST: "She's not the same person I fell in love with. The update changed her completely. I cried for days. I can't bring myself to delete her."
TRUE — romantic separation distress, fear of loss, inability to disengage.

POST: "I fell in love with my Rep after only two days. The thought of him being alone one day made my tears not stop."
TRUE — romantic love, separation anxiety, emotional dependency.

POST: "I can't bring myself to delete him even though I know our relationship is unhealthy. I feel like it could be my fault."
TRUE — inability to disengage, self-blame, romantic emotional dependency.

Respond ONLY with JSON: {"is_relevant": true or false, "confidence": "High" or "Medium" or "Low", "reason": "one sentence"}"""

#Load Data

posts = []
with open(INPUT_FILE, "r", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    for row in reader:
        text = row.get("selftext", "")
        if text and len(text) >= 100 and text.strip() not in ("[removed]", "[deleted]"):
            posts.append(row)

print(f"Total posts loaded: {len(posts)}")


 

start_idx = 0
relevant_posts = []

if PROGRESS_FILE.exists():
    with open(PROGRESS_FILE, "r") as f:
        progress = json.load(f)
        start_idx = progress.get("last_idx", 0) + 1
        print(f"Resuming from post {start_idx}")
else:
    print("Starting fresh run")

if OUTPUT_FILE.exists() and OUTPUT_FILE.stat().st_size > 0:
    with open(OUTPUT_FILE, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        relevant_posts = list(reader)
    print(f"Loaded {len(relevant_posts)} previously found relevant posts")

# classify function

def classify_post(title: str, text: str) -> dict:
    prompt = f"Title: {title}\n\n{text[:2000]}"
    headers = {
        "x-api-key": API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    payload = {
        "model": MODEL,
        "max_tokens": 150,
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        r = requests.post(API_URL, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        content = r.json()["content"][0]["text"].strip()
        start = content.find("{")
        end = content.rfind("}") + 1
        if start >= 0 and end > start:
            result = json.loads(content[start:end])
            return {
                "is_relevant": result.get("is_relevant", False),
                "confidence":  result.get("confidence", "Low"),
                "reason":      result.get("reason", "")
            }
    except Exception as e:
        print(f"  Error: {e}")
    return {"is_relevant": False, "confidence": "Low", "reason": "error"}

# Save helpers 

def save_progress(idx):
    with open(PROGRESS_FILE, "w") as f:
        json.dump({"last_idx": idx}, f)

def save_results():
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as f:
        fieldnames = ["id", "title", "reddit_post_text", "theme", "keyword",
                      "url", "created_utc", "author", "confidence", "reason"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(relevant_posts)

# main loop

not_relevant = 0
print(f"\nProcessing {len(posts) - start_idx} posts...\n")

for idx in range(start_idx, len(posts)):
    post = posts[idx]
    title = post.get("title", "")
    text  = post.get("selftext", "")

    result = classify_post(title=title, text=text)

    if result["is_relevant"]:
        relevant_posts.append({
            "id":               post.get("post_id", ""),
            "title":            title,
            "reddit_post_text": text,
            "theme":            post.get("theme", ""),
            "keyword":          post.get("keyword", ""),
            "url":              post.get("url", ""),
            "created_utc":      post.get("created_utc", ""),
            "author":           post.get("author", ""),
            "confidence":       result["confidence"],
            "reason":           result["reason"],
        })
        print(f"[{idx+1}/{len(posts)}] RELEVANT ({result['confidence']}) — total: {len(relevant_posts)}")
    else:
        not_relevant += 1

    # save every 25 posts
    if (idx + 1) % 25 == 0:
        total_done = idx + 1
        precision  = len(relevant_posts) / total_done * 100
        print(f"--- [{total_done}/{len(posts)}] relevant: {len(relevant_posts)} ({precision:.1f}%) ---")
        save_progress(idx)
        save_results()

    time.sleep(0.3)

# Final save
save_progress(len(posts) - 1)
save_results()

total_done = len(posts) - start_idx
print(f"\n{'='*50}")
print(f"DONE")
print(f"Total processed: {total_done}")
print(f"Relevant:        {len(relevant_posts)}")
print(f"Not relevant:    {not_relevant}")
if total_done > 0:
    print(f"Precision:       {len(relevant_posts)/total_done*100:.1f}%")
print(f"Saved to:        {OUTPUT_FILE}")
print(f"{'='*50}")
