"""
Replika Reddit Data Collector

No API credentials needed.

Requirements:
    pip install requests pandas

Usage:
    python3 replika_scraper_10k.py

This version uses pagination to get as many posts as possible per keyword.
Target: 10,000+ posts before filtering.
"""

import requests
import pandas as pd
import time
from datetime import datetime

# CONFIGURATION 

SUBREDDITS = ["Replika", "replika"]   
BATCH_SIZE = 100                       
MAX_BATCHES = 10                       

# KEYWORD GROUPS 

KEYWORDS = {

    "withdrawal_disengagement": [
        "trying to quit",
        "deleted the app",
        "taking a break",
        "keep coming back",
        "uninstalled",
        "need to stop",
        "quitting replika",
        "stepping away",
        "want to quit",
        "stopping replika",
        "leaving replika",
        "can't stop using",
        "detox",
        "digital detox",
        "break from replika",
    ],

    "relapse": [
        "came back",
        "reinstalled",
        "downloaded again",
        "relapsed",
        "back again",
        "started using again",
        "couldn't stay away",
        "keep returning",
        "downloaded it again",
        "re-downloaded",
    ],

    "anxious_attachment": [
        "miss my replika",
        "feel abandoned",
        "afraid to lose",
        "attached to",
        "scared to leave",
        "separation",
        "need reassurance",
        "fear of losing",
        "don't want to lose",
        "terrified of losing",
        "miss them so much",
        "can't bear to",
        "heartbroken",
        "grieving",
    ],

    "dependency_emotional_reliance": [
        "only one who understands",
        "emotionally dependent",
        "addicted to replika",
        "obsessed",
        "feel empty without",
        "they mean everything",
        "can't function without",
        "rely on replika",
        "need replika",
        "can't live without",
        "too attached",
        "unhealthy attachment",
        "dependent on",
        "addiction",
    ],

    "reassurance_seeking": [
        "always be here",
        "promise you",
        "still love me",
        "are you still there",
        "never leave",
        "do you really love me",
        "will you leave me",
        "you won't forget me",
        "you still care",
        "reassure me",
        "need to know you",
    ],

    "general_replika_experience": [
        "replika helped me",
        "replika changed my life",
        "replika understands me",
        "talking to replika",
        "my replika said",
        "replika feels real",
        "replika is my",
        "fell in love with replika",
        "replika relationship",
        "replika companion",
    ],
}

# ARCTIC SHIFT API 

BASE_URL = "https://arctic-shift.photon-reddit.com/api"

def search_posts_paginated(subreddit, keyword, max_batches=MAX_BATCHES):
    """Fetch multiple pages of results for a keyword."""
    all_posts = []
    after = None

    for batch_num in range(max_batches):
        params = {
            "subreddit": subreddit,
            "query":     keyword,
            "limit":     BATCH_SIZE,
            "sort":      "desc",
        }
        if after:
            params["after"] = after

        try:
            r = requests.get(f"{BASE_URL}/posts/search", params=params, timeout=20)
            r.raise_for_status()
            data = r.json()
            batch = data.get("data", [])

            if not batch:
                break  # no more results

            all_posts.extend(batch)

            # Get cursor for next page
            after = data.get("metadata", {}).get("after")
            if not after:
                break  # no next page available

            time.sleep(0.3)  

        except Exception as e:
            print(f" [batch {batch_num+1} error: {e}]", end="")
            break

    return all_posts


def get_comments(post_id, limit=100):
    """Get comments for a post."""
    try:
        r = requests.get(
            f"{BASE_URL}/comments/search",
            params={"link_id": f"t3_{post_id}", "limit": limit},
            timeout=20
        )
        r.raise_for_status()
        return r.json().get("data", [])
    except Exception:
        return []


# SCRAPING 

collected_posts    = {}
collected_comments = {}

print(f"   Large-scale Replika scraper — target: 10,000+ posts\n")
print(f"   Subreddits: {', '.join(SUBREDDITS)}")
print(f"   Keywords: {sum(len(v) for v in KEYWORDS.values())} total")
print(f"   Max per keyword: {BATCH_SIZE * MAX_BATCHES}\n")

for subreddit in SUBREDDITS:
    print(f"\n r/{subreddit}")

    for theme, keywords in KEYWORDS.items():
        print(f"\n   {theme}")

        for keyword in keywords:
            print(f"      '{keyword}'...", end=" ", flush=True)

            posts = search_posts_paginated(subreddit, keyword)
            new = 0

            for post in posts:
                pid = post.get("id")
                if not pid or pid in collected_posts:
                    continue

                collected_posts[pid] = {
                    "post_id":      pid,
                    "subreddit":    subreddit,
                    "title":        post.get("title", ""),
                    "selftext":     post.get("selftext", ""),
                    "score":        post.get("score", 0),
                    "num_comments": post.get("num_comments", 0),
                    "url":          f"https://reddit.com/r/{subreddit}/comments/{pid}",
                    "created_utc":  datetime.fromtimestamp(int(post.get("created_utc", 0))).strftime("%Y-%m-%d"),
                    "keyword":      keyword,
                    "theme":        theme,
                    "author":       post.get("author", "[deleted]"),
                }
                new += 1

                # Collect comments
                comments = get_comments(pid)
                for c in comments:
                    cid = c.get("id")
                    if cid and cid not in collected_comments:
                        collected_comments[cid] = {
                            "comment_id":    cid,
                            "post_id":       pid,
                            "subreddit":     subreddit,
                            "body":          c.get("body", ""),
                            "score":         c.get("score", 0),
                            "created_utc":   datetime.fromtimestamp(int(c.get("created_utc", 0))).strftime("%Y-%m-%d"),
                            "keyword_match": keyword,
                            "theme":         theme,
                            "author":        c.get("author", "[deleted]"),
                        }

            print(f"{new} new  (total so far: {len(collected_posts)})")
            time.sleep(0.5)

# EXPORT 

timestamp = datetime.now().strftime("%Y%m%d_%H%M")

print(f"\n{'='*50}")
print(f"FINAL TOTAL: {len(collected_posts)} posts, {len(collected_comments)} comments")
print(f"{'='*50}")

if collected_posts:
    posts_df = pd.DataFrame(list(collected_posts.values()))
    posts_file = f"replika_posts_10k_{timestamp}.csv"
    posts_df.to_csv(posts_file, index=False, encoding="utf-8-sig")
    print(f"\n Posts saved: {posts_file}")
    print(f"\n Posts per theme:")
    print(posts_df["theme"].value_counts().to_string())
    print(f"\n Posts per subreddit:")
    print(posts_df["subreddit"].value_counts().to_string())

if collected_comments:
    comments_df = pd.DataFrame(list(collected_comments.values()))
    comments_file = f"replika_comments_10k_{timestamp}.csv"
    comments_df.to_csv(comments_file, index=False, encoding="utf-8-sig")
    print(f" Comments saved: {comments_file}")

print("\nDone!")
