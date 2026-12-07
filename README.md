# Waypoint

A personal daily learning feed: tech & AI news, robotics, an open-source spotlight and short lessons, shown as swipeable cards.

- `index.html`: the app (static, no build step). Served by GitHub Pages.
- `feed/editions.json`: list of editions, newest first.
- `feed/YYYY-MM-DD.json`: one edition per day, written by a scheduled Claude task each morning.

Progress, saved cards and interests sync through a private repo (`waypoint-sync/state.json`) using a fine-grained token that stays in each browser. The morning task reads the interests from there.
