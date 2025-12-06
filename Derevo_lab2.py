import sys
import os
from datetime import datetime, timedelta, timezone

import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# ================== НАЛАШТУВАННЯ ==================


API_KEY = ""  # 🔹 СЮДИ ВСТАВ СВІЙ КЛЮЧ YOUTUBE DATA API
MAX_RESULTS = 30               # скільки відео тягнемо за один запит

# Якщо хочеш завжди зберігати CSV в конкретну папку — впиши шлях тут:
# Наприклад: OUTPUT_DIR = r"C:\Users\livin\Desktop"
OUTPUT_DIR = None              # або None, тоді файл буде в поточній директорії
OUTPUT_FILENAME = "results.csv"


# ================== ДОПОМІЖНІ ФУНКЦІЇ ==================

def save_to_csv(df: pd.DataFrame,
                filename: str = OUTPUT_FILENAME,
                output_dir: str | None = OUTPUT_DIR) -> str:
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        path = os.path.join(output_dir, filename)
    else:
        path = os.path.join(os.getcwd(), filename)

    df.to_csv(path, index=False, encoding="utf-8-sig", sep=";")
    return path

# ================== ОСНОВНІ ФУНКЦІЇ ==================

def search_videos(query: str) -> pd.DataFrame:
    """
    Робить запит до YouTube Data API:
    1) шукає відео за ключовим словом
    2) тягне детальну інформацію по кожному відео
    Повертає DataFrame з основними полями.
    """
    print("📡 Підключаюсь до YouTube Data API...")
    youtube = build("youtube", "v3", developerKey=API_KEY)

    try:
        # 1. Пошук відео за ключовим словом```````````
        search_response = youtube.search().list(
            q=query,
            part="id",
            type="video",
            maxResults=MAX_RESULTS
        ).execute()
    except HttpError as e:
        print("❌ Помилка при виконанні пошуку в YouTube API:")
        print(e)
        return pd.DataFrame()

    items = search_response.get("items", [])
    video_ids = [item["id"]["videoId"] for item in items if "id" in item and "videoId" in item["id"]]

    if not video_ids:
        print("⚠️ За цим запитом відео не знайдено або відповідь пуста.")
        return pd.DataFrame()

    try:
        # 2. Детальна інфа по відео
        videos_response = youtube.videos().list(
            part="snippet,statistics",
            id=",".join(video_ids)
        ).execute()
    except HttpError as e:
        print("❌ Помилка при отриманні деталей відео з YouTube API:")
        print(e)
        return pd.DataFrame()

    rows = []
    for item in videos_response.get("items", []):
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})

        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0)) if "likeCount" in stats else None
        published_at = snippet.get("publishedAt")

        rows.append({
            "video_id": item.get("id"),
            "title": snippet.get("title"),
            "channel": snippet.get("channelTitle"),
            "published_at": published_at,
            "views": views,
            "likes": likes,
        })

    df = pd.DataFrame(rows)
    print(f"✅ Отримано відео: {len(df)}")
    return df


def analyze(df: pd.DataFrame):
    """
    Робить просту аналітику по отриманим відео:
    - середні перегляди
    - кількість відео за останні 30 днів
    - топ-3 за переглядами
    - збереження всіх даних у CSV (навіть якщо df порожній)
    """
    # CSV ми створюємо ВСЕ ОДНО, навіть якщо df порожній
    csv_path = save_to_csv(df)
    print(f"\n📁 CSV створено/оновлено: {csv_path}")

    if df.empty:
        print("⚠️ DataFrame порожній — немає даних для аналізу (можливо, API нічого не повернув).")
        return

    # Перетворення дати в tz-aware формат (UTC)
    df["published_at"] = pd.to_datetime(df["published_at"], errors="coerce", utc=True)

    # Поточний час теж UTC і з tz
    now = datetime.now(timezone.utc)
    month_ago = now - timedelta(days=30)

    # Базова аналітика
    avg_views = df["views"].mean()
    # Фільтр за останні 30 днів
    recent_mask = df["published_at"] >= month_ago
    recent_count = df[recent_mask].shape[0]

    top3 = df.sort_values("views", ascending=False).head(3)

    print(f"\n🔢 Знайдено відео: {len(df)}")
    print(f"📊 Середня кількість переглядів: {avg_views:,.0f}")
    print(f"🕒 Кількість відео за останні 30 днів: {recent_count}")

    print("\n🏆 Топ-3 відео за переглядами:")
    for i, (_, row) in enumerate(top3.iterrows(), start=1):
        print(
            f"{i}. {row['title']} "
            f"— {row['views']} views, канал: {row['channel']}"
        )


# ================== ТОЧКА ВХОДУ ==================

if __name__ == "__main__":
    # Перевірка API ключа
    if API_KEY == "YOUR_API_KEY_HERE":
        print("❌ Спочатку встав свій API ключ у змінну API_KEY у коді.")
        sys.exit(1)

    if len(sys.argv) < 2:
        print('Використання: python youtube_topic_explorer.py "your query"')
        print('Приклад:    python youtube_topic_explorer.py "machine learning"')
        sys.exit(1)

    print(f"📂 Поточна робоча директорія: {os.getcwd()}")

    query = " ".join(sys.argv[1:])
    print(f"\n🔎 Шукаю відео за запитом: {query!r}")

    df_videos = search_videos(query)
    analyze(df_videos)
    print("\n✅ Роботу завершено.")
