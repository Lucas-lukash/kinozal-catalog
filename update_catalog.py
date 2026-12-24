import json
import os
import re
import subprocess
from pathlib import Path

CHANNELS = [
    ("https://www.youtube.com/@MosfilmRuOfficial/videos", "Мосфильм"),
    ("https://www.youtube.com/@STVFilm/videos", "Кинокомпания СТВ"),
    ("https://www.youtube.com/@%D0%92%D0%BA%D0%BB%D1%8E%D1%87%D0%B0%D0%B9_%D0%9A%D0%B8%D0%BD%D0%BE/videos", "ВКЛЮЧАЙ КИНО"),
    ("https://www.youtube.com/@gorkyfilmstudio/videos", "Киностудия Горького"),
    ("https://www.youtube.com/@OdesaFilmStudio/videos", "Odesa Film Studio"),
]

STOP_WORDS = (
    "трейлер",
    "анонс",
    "тизер",
    "фрагмент",
    "интервью",
    "trailer",
    "teaser",
)

OUTPUT_PATH = Path("movies.json")


def extract_year(title: str):
    for part in re.split(r"\D+", title):
        if len(part) == 4:
            year = int(part)
            if 1910 <= year <= 2026:
                return year
    return None


def is_garbage(title: str) -> bool:
    lower = title.lower()
    return any(word in lower for word in STOP_WORDS)


def fetch_channel(url: str, name: str, limit: int | None):
    cmd = ["yt-dlp", "--flat-playlist", "--dump-json"]
    if limit is not None:
        cmd += ["--playlist-end", str(limit)]
    cmd.append(url)

    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        print(f"[collector] Ошибка для {name}: {res.stderr.strip()}")
        return []

    movies = []
    for line in res.stdout.splitlines():
        try:
            v = json.loads(line)
        except json.JSONDecodeError:
            continue

        video_id = v.get("id")
        title = v.get("title")
        if not video_id or not title:
            continue

        duration_sec = v.get("duration") or 0
        duration_min = round(duration_sec / 60.0)

        if duration_min < 60 or is_garbage(title):
            continue

        movies.append(
            {
                "id": f"yt_{video_id}",
                "title": title,
                "year": extract_year(title),
                "genre": [],
                "description": "",
                "poster_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
                "source": "youtube",
                "video_id": video_id,
                "channel_name": name,
                "duration_min": duration_min,
            }
        )
    return movies


def main():
    existing = []
    if OUTPUT_PATH.exists():
        try:
            existing = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        except Exception:
            existing = []

    seen_ids = {m["video_id"] for m in existing if "video_id" in m}
    # Первый запуск — полный сбор; дальше — только последние 50 видео с канала
    limit = None if not existing else 50

    new_movies = []
    for url, name in CHANNELS:
        found = fetch_channel(url, name, limit)
        added = 0
        for movie in found:
            if movie["video_id"] not in seen_ids:
                seen_ids.add(movie["video_id"])
                new_movies.append(movie)
                added += 1
        print(f"[collector] {name}: добавлено {added} новых фильмов")

    combined = new_movies + existing
    OUTPUT_PATH.write_text(
        json.dumps(combined, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[collector] Итого в movies.json: {len(combined)} фильмов")


if __name__ == "__main__":
    main()