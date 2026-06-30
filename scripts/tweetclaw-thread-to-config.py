#!/usr/bin/env python3
"""
Convert a TweetClaw thread export into a carousel config.json file.

Usage:
    python3 scripts/tweetclaw-thread-to-config.py tweetclaw-thread.csv workspace/demo/config.json
    python3 scripts/tweetclaw-thread-to-config.py tweetclaw-thread.json workspace/demo/config.json

The generated config can be passed directly to:
    python3 scripts/thread-to-carousel.py workspace/demo/config.json workspace/demo
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Optional


TEXT_FIELDS = ("text", "tweet_text", "full_text", "body", "content")
IMAGE_FIELDS = ("image", "image_url", "media_url", "media")
AUTHOR_FIELDS = ("author_name", "display_name", "name")
HANDLE_FIELDS = ("author_handle", "handle", "username", "screen_name")
JSON_ROW_FIELDS = ("tweets", "posts", "results")


def normalize_key(value: str) -> str:
    return value.strip().lower().replace(" ", "_").replace("-", "_")


def first_value(row: dict[str, Any], fields: tuple[str, ...]) -> str:
    for field in fields:
        value = row.get(field)
        if value is None:
            continue
        text = string_value(value)
        if text:
            return text
    return ""


def string_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        for key in ("url", "src", "href"):
            text = string_value(value.get(key))
            if text:
                return text
        return ""
    if isinstance(value, list):
        for item in value:
            text = string_value(item)
            if text:
                return text
        return ""
    return str(value).strip()


def normalize_handle(value: str) -> str:
    if not value:
        return "@tweetclaw"
    return value if value.startswith("@") else f"@{value}"


def load_csv(path: Path) -> list[dict[str, Any]]:
    with path.open(newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            raise ValueError("CSV input must include a header row")
        names = [normalize_key(name) for name in reader.fieldnames]
        return [
            {normalized: raw_row.get(original, "") for original, normalized in zip(reader.fieldnames, names)}
            for raw_row in reader
        ]


def load_json(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict):
        row_fields = [field for field in JSON_ROW_FIELDS if field in data]
        non_list_fields = [field for field in row_fields if not isinstance(data[field], list)]
        if non_list_fields:
            raise ValueError(f"JSON field must be an array: {non_list_fields[0]}")
        if len(row_fields) > 1:
            joined = ", ".join(row_fields)
            raise ValueError(f"JSON input has multiple row arrays ({joined}); keep one of tweets, posts, or results")
        if not row_fields:
            raise ValueError("JSON input must include a tweets, posts, or results array")
        rows = data[row_fields[0]]
    else:
        raise ValueError("JSON input must be a list or an object with tweets, posts, or results")
    if not isinstance(rows, list):
        raise ValueError("JSON input must be a list or an object with tweets, posts, or results")
    return [
        {normalize_key(str(key)): value for key, value in row.items()}
        for row in rows
        if isinstance(row, dict)
    ]


def load_rows(path: Path) -> list[dict[str, Any]]:
    if path.suffix.lower() == ".json":
        return load_json(path)
    return load_csv(path)


def slide_for(row: dict[str, Any]) -> Optional[dict[str, Any]]:
    text = first_value(row, TEXT_FIELDS)
    if not text:
        return None
    image = first_value(row, IMAGE_FIELDS) or None
    return {"tweets": [{"text": text, "image": image}]}


def profile_from(rows: list[dict[str, Any]], name: str | None, handle: str | None) -> dict[str, Any]:
    first = rows[0] if rows else {}
    return {
        "name": name or first_value(first, AUTHOR_FIELDS) or "TweetClaw Thread",
        "handle": normalize_handle(handle or first_value(first, HANDLE_FIELDS)),
        "verified": True,
        "headshot": None,
    }


def build_config(rows: list[dict[str, Any]], name: str | None, handle: str | None, theme: str) -> dict[str, Any]:
    slides = [slide for row in rows if (slide := slide_for(row))]
    if not slides:
        raise ValueError("No rows with tweet text were found")
    return {
        "profile": profile_from(rows, name, handle),
        "theme": theme,
        "slides": slides,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build carousel config from a TweetClaw thread export")
    parser.add_argument("input", help="TweetClaw CSV or JSON export")
    parser.add_argument("output", help="Output config.json path")
    parser.add_argument("--name", help="Display name override")
    parser.add_argument("--handle", help="Handle override, with or without @")
    parser.add_argument("--theme", choices=("light", "dark"), default="light")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_path = Path(args.input)
    output_path = Path(args.output)
    rows = load_rows(input_path)
    config = build_config(rows, args.name, args.handle, args.theme)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(config['slides'])} slides to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
