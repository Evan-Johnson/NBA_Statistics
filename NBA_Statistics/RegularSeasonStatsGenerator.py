
#HEADER

#Regular season stats, scraped one box score at a time. Works the same way as
#PlayoffStatsGenerator (and reuses its box score parser), but each season's
#rows go to that season's own folder.

import csv
import json
import os
import time
from datetime import date, timedelta

import Scraper_Master
from PlayoffStatsGenerator import columns, parse_box_score, save_last_scraped_date, LAST_SCRAPE_FILE

# basketball-reference names a season by the year it ends in: 2026-27 is 2027
SEASON_YEAR = 2027

# First day of the regular season
SEASON_START = date(2026, 10, 20)

OUTPUT_DIR = f'NBA_Statistics/{SEASON_YEAR}_player_data'


def get_last_scraped_date():
    """Return the last date that was successfully scraped, or the day before
    SEASON_START if no record exists."""
    try:
        with open(LAST_SCRAPE_FILE, 'r') as f:
            return date.fromisoformat(f.read().strip())
    except (FileNotFoundError, ValueError):
        return SEASON_START - timedelta(days=1)


def get_game_urls(start_date):
    """Return the box score URLs for every game from start_date through
    yesterday. Raises if a day's listing can't be read, so that day is retried
    on the next run instead of being recorded as having no games."""
    urls = []
    yesterday = date.today() - timedelta(days=1)
    current = max(start_date, SEASON_START)

    while current <= yesterday:
        listing_url = (
            f"https://www.basketball-reference.com/boxscores/"
            f"?month={current.month}&day={current.day}&year={current.year}"
        )
        print(f"Fetching game list for {current}...")
        soup = Scraper_Master.Scrape_From_Source(listing_url)

        # A blocked or rate-limited request comes back as a page with no game
        # links, which looks just like an off day unless the title is checked
        if soup == -1 or soup.title is None or "NBA Games Played" not in soup.title.text:
            raise RuntimeError(f"Could not read the game listing for {current}")

        for gamelink_td in soup.find_all("td", class_="gamelink"):
            a = gamelink_td.find("a")
            if a and a.get("href"):
                urls.append("https://www.basketball-reference.com" + a["href"])

        current += timedelta(days=1)
        time.sleep(5)

    print(f"Found {len(urls)} new regular season game(s): {urls}")
    return urls


def Update_Player_Statistics():
    last_scraped = get_last_scraped_date()
    start_date = last_scraped + timedelta(days=1)
    yesterday = date.today() - timedelta(days=1)

    if start_date > yesterday:
        print("Regular season stats already up to date.")
        return

    print(f"Scraping regular season stats from {start_date} to {yesterday}...")

    with open('NBA_Statistics/DailyPlayerReference.json', 'r', encoding='utf8') as f:
        player_reference = json.load(f)

    # Reverse lookup: url path -> player name
    ref_by_path = {v: k for k, v in player_reference.items()}

    all_player_stats = {}

    game_urls = get_game_urls(start_date)

    print("Beginning regular season box score scraping...")
    for url in game_urls:
        print(f"Scraping {url}...")
        game_data = parse_box_score(url, ref_by_path)

        # Nothing is written until every game has been read, so stopping here
        # leaves the files untouched and the whole range is retried next run
        if not game_data:
            raise RuntimeError(f"No player rows read from {url}")

        for player_name, row in game_data.items():
            if player_name not in all_player_stats:
                all_player_stats[player_name] = []
            all_player_stats[player_name].append(row)
        time.sleep(12)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for player_name, rows in all_player_stats.items():
        write_csv(player_name, rows)
        print(f"{player_name} Complete")

    save_last_scraped_date(yesterday)
    print(f"Regular season scraping complete. {len(all_player_stats)} players written.")


def write_csv(name, rows):
    filepath = f'{OUTPUT_DIR}/{name}.csv'
    file_exists = os.path.exists(filepath)
    with open(filepath, 'a', newline='') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=columns)
        if not file_exists:
            writer.writeheader()
        for row in rows:
            writer.writerow(row)


if __name__ == "__main__":
    Update_Player_Statistics()
