"""
Descriptive Statistics for Thesis Dataset

This script calculates descriptive statistics for the relevant posts dataset.

Usage:
    python3 descriptive_stats.py

Input:
    claude_relevant_posts.csv
    replika_posts_10k_20260504_1505.csv
"""

import pandas as pd
import json
from pathlib import Path
from collections import Counter
from datetime import datetime

# LOAD DATA 

# Load relevant posts
df = pd.read_csv("claude_relevant_posts.csv")
print(f"Relevant posts loaded: {len(df)}")

# Load original dataset
# The author column was not included in the original Claude API filtering output.
# Rather than re-running the filter, the author data is retrieved by merging with the original dataset on post ID.
original_path = Path(__file__).parent / "replika_posts_10k_20260504_1505.csv"

if original_path.exists():
    original = pd.read_csv(original_path)
    
    df = df.merge(original[["post_id", "author"]], left_on="id", right_on="post_id", how="left")
    has_author = True
    print(f"Author data merged successfully")
else:
    has_author = False
    print("Warning: Original dataset not found. Skipping author analysis.")

# BASIC STATS 

print(f"\n{'='*60}")
print("DESCRIPTIVE STATISTICS")
print(f"{'='*60}")

print(f"\n1. DATASET OVERVIEW")
print(f"   Total relevant posts: {len(df)}")

# POST LENGTH 

df["text_length"] = df["reddit_post_text"].str.len()
df["word_count"] = df["reddit_post_text"].str.split().str.len()

print(f"\n2. POST LENGTH")
print(f"   Average characters:  {df['text_length'].mean():.0f}")
print(f"   Median characters:   {df['text_length'].median():.0f}")
print(f"   Min characters:      {df['text_length'].min()}")
print(f"   Max characters:      {df['text_length'].max()}")
print(f"   Average word count:  {df['word_count'].mean():.0f}")
print(f"   Median word count:   {df['word_count'].median():.0f}")


# Length categories
short = len(df[df["text_length"] < 500])
medium = len(df[(df["text_length"] >= 500) & (df["text_length"] < 1500)])
long = len(df[df["text_length"] >= 1500])
print(f"\n   Post length distribution:")
print(f"   Short (<500 chars):       {short} ({short/len(df)*100:.1f}%)")
print(f"   Medium (500-1500 chars):  {medium} ({medium/len(df)*100:.1f}%)")
print(f"   Long (>1500 chars):       {long} ({long/len(df)*100:.1f}%)")

# TIME PERIOD 

print(f"\n3. TIME PERIOD")
try:
    df["date"] = pd.to_datetime(df["created_utc"])
    print(f"   Earliest post: {df['date'].min().strftime('%B %Y')}")
    print(f"   Latest post:   {df['date'].max().strftime('%B %Y')}")
    print(f"   Time span:     {(df['date'].max() - df['date'].min()).days // 30} months")

    # Posts per year
    df["year"] = df["date"].dt.year
    print(f"\n   Posts per year:")
    year_counts = df["year"].value_counts().sort_index()
    for year, count in year_counts.items():
        bar = "█" * (count // 3)
        print(f"   {year}: {count:4d}  {bar}")
except Exception as e:
    print(f"   Could not parse dates: {e}")



# USER ANALYSIS 

if has_author:
    print(f"\n4. USER ANALYSIS")

    # Remove deleted/anonymous authors
    df_with_author = df[~df["author"].isin(["[deleted]", "[removed]", "AutoModerator"]) & df["author"].notna()]

    total_users = df_with_author["author"].nunique()
    total_posts_with_author = len(df_with_author)

    print(f"   Total unique users:      {total_users}")
    print(f"   Posts with known author: {total_posts_with_author}")
    print(f"   Average posts per user:  {total_posts_with_author/total_users:.2f}")

    # Posts per user distribution
    posts_per_user = df_with_author["author"].value_counts()

    one_post = (posts_per_user == 1).sum()
    two_posts = (posts_per_user == 2).sum()
    three_plus = (posts_per_user >= 3).sum()

    print(f"\n   Users with 1 post:    {one_post} ({one_post/total_users*100:.1f}%)")
    print(f"   Users with 2 posts:   {two_posts} ({two_posts/total_users*100:.1f}%)")
    print(f"   Users with 3+ posts:  {three_plus} ({three_plus/total_users*100:.1f}%)")

    # Top users
    print(f"\n   Top 10 most active users:")
    for author, count in posts_per_user.head(10).items():
        print(f"   {author}: {count} posts")

    # Check for potential spam
    heavy_users = posts_per_user[posts_per_user >= 5]
    if len(heavy_users) > 0:
        print(f"\n   Users with 5+ posts (potential over-representation):")
        for author, count in heavy_users.items():
            print(f"   {author}: {count} posts")
    else:
        print(f"\n   No users with 5+ posts — no over-representation detected")

# CONFIDENCE DISTRIBUTION 

print(f"\n5. LLM CONFIDENCE DISTRIBUTION")
if "confidence" in df.columns:
    conf_counts = df["confidence"].value_counts()
    for conf, count in conf_counts.items():
        pct = count / len(df) * 100
        print(f"   {conf}: {count} ({pct:.1f}%)")

# SAVE SUMMARY 

summary = {
    "total_posts": len(df),
    "avg_length_chars": round(df["text_length"].mean()),
    "median_length_chars": round(df["text_length"].median()),
    "avg_word_count": round(df["word_count"].mean()),
}

if has_author:
    summary["unique_users"] = int(total_users)
    summary["users_with_1_post"] = int(one_post)
    summary["users_with_2_posts"] = int(two_posts)
    summary["users_with_3plus_posts"] = int(three_plus)

try:
    summary["earliest_post"] = df["date"].min().strftime("%Y-%m")
    summary["latest_post"] = df["date"].max().strftime("%Y-%m")
except:
    pass

with open("descriptive_stats.json", "w") as f:
    json.dump(summary, f, indent=2)

print(f"\n{'='*60}")
print(f"Summary saved to descriptive_stats.json")
print(f"{'='*60}")
print(f"\nDone!")
