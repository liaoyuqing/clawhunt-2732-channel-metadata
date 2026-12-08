"""Apple Podcasts public category table.

Source: Apple Podcasts categories as published for feed submission
(https://podcasters.apple.com/support/1691-apple-podcasts-categories).
The table is stored locally so the settings page can validate without any
outbound network call.
"""

from __future__ import annotations

from typing import Final

APPLE_PODCAST_CATEGORIES: Final[dict[str, tuple[str, ...]]] = {
    "Arts": (
        "Books",
        "Design",
        "Fashion & Beauty",
        "Food",
        "Performing Arts",
        "Visual Arts",
    ),
    "Business": (
        "Careers",
        "Entrepreneurship",
        "Investing",
        "Management",
        "Marketing",
        "Non-Profit",
    ),
    "Comedy": ("Comedy Interviews", "Improv", "Stand-Up"),
    "Education": ("Courses", "How To", "Language Learning", "Self-Improvement"),
    "Fiction": ("Comedy Fiction", "Drama", "Science Fiction"),
    "Government": (),
    "Health & Fitness": (
        "Alternative Health",
        "Fitness",
        "Medicine",
        "Mental Health",
        "Nutrition",
        "Sexuality",
    ),
    "History": (),
    "Kids & Family": (
        "Education for Kids",
        "Parenting",
        "Pets & Animals",
        "Stories for Kids",
    ),
    "Leisure": (
        "Animation & Manga",
        "Automotive",
        "Aviation",
        "Crafts",
        "Games",
        "Hobbies",
        "Home & Garden",
        "Video Games",
    ),
    "Music": ("Music Commentary", "Music History", "Music Interviews"),
    "News": (
        "Business News",
        "Daily News",
        "Entertainment News",
        "News Commentary",
        "Politics",
        "Sports News",
        "Tech News",
    ),
    "Religion & Spirituality": (
        "Buddhism",
        "Christianity",
        "Hinduism",
        "Islam",
        "Judaism",
        "Religion",
        "Spirituality",
    ),
    "Science": (
        "Astronomy",
        "Chemistry",
        "Earth Sciences",
        "Life Sciences",
        "Mathematics",
        "Natural Sciences",
        "Nature",
        "Physics",
        "Social Sciences",
    ),
    "Society & Culture": (
        "Documentary",
        "Personal Journals",
        "Philosophy",
        "Places & Travel",
        "Relationships",
    ),
    "Sports": (
        "Baseball",
        "Basketball",
        "Cricket",
        "Fantasy Sports",
        "Football",
        "Golf",
        "Hockey",
        "Rugby",
        "Running",
        "Soccer",
        "Swimming",
        "Tennis",
        "Volleyball",
        "Wilderness",
        "Wrestling",
    ),
    "Technology": (),
    "True Crime": (),
    "TV & Film": ("After Shows", "Film History", "Film Interviews", "Film Reviews", "TV Reviews"),
}

DEFAULT_CATEGORY: Final[str] = "Business"
DEFAULT_SUBCATEGORY: Final[str] = "Entrepreneurship"

# Distribution destinations a column may opt into by default.  The actual
# delivery adapters belong to other work orders; this list is the vocabulary
# shared with them.
DISTRIBUTION_CHANNELS: Final[tuple[str, ...]] = (
    "apple_podcasts",
    "spotify",
    "xiaoyuzhou",
    "rss_self_hosted",
)


def is_valid_category(primary: str, subcategory: str | None) -> bool:
    if primary not in APPLE_PODCAST_CATEGORIES:
        return False
    if subcategory is None or subcategory == "":
        return True
    return subcategory in APPLE_PODCAST_CATEGORIES[primary]


def category_table_payload() -> list[dict[str, object]]:
    return [
        {"primary": name, "subcategories": list(children)}
        for name, children in APPLE_PODCAST_CATEGORIES.items()
    ]
