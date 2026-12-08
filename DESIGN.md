# Waypoint design

The design contract for the app. Built from four agent-oriented guideline sets:
Vercel's Web Interface Guidelines, Anthropic's frontend-design skill,
eaprelsky/webdesign-discipline-skill and the ui-ux-pro-max pre-delivery checklist.

## Journey brief

- **Primary actor:** one reader, mostly on a phone, a few minutes each morning.
- **Entry:** the push notification or the home-screen icon.
- **Goal:** get through today's edition (news, a project, a few lessons) and keep what matters.
- **Top questions:** What's in today's edition? How long will it take? Where am I?
- **Primary action:** read (or listen to) the next card.
- **Success state:** the edition is finished and the streak goes up; you know when the next one arrives.
- **Variants:** first run, loading, offline, feed missing, sync off, sync error, token rejected, empty saved list, old editions, reduced motion, dark mode, screen reader, keyboard.

## Taste dial

Standard variance, moderate motion, comfortable density (a consumer mobile reading app).

## Direction

Primary: **Editorial Classic**. The card is a page you read, not a SaaS tile, so there's no
floating card and no nested boxes. Accent move: **cartography**. The edition is a route and each
card is a stop on it, with map-legend symbols marking the kind of stop. The route strip is the one
bold element. Everything else stays quiet.

## Tokens

| Role | Light | Dark (night map, retuned rather than inverted) |
|---|---|---|
| paper (background) | `#fbfbf2` | `#0f1a20` |
| ink (text) | `#13242e` | `#e8ece4` |
| ink-2 (secondary text, ≥4.5:1) | `#4a5960` | `#a9b6b8` |
| water (route field) | `#c4e4ee` | `#16303c` |
| contour (open source, lines) | `#a8551b` | `#d79466` |
| route (primary accent, current/read) | `#c8106f` | `#ff6fb3` |
| forest (outdoors, success) | `#3a6a2c` | `#8fc77a` |
| rule (hairlines) | `#dedfd2` | `#26404b` |

Accent colour goes on actions, progress and the route, never on plain surfaces.

### Type

- **Overpass** (descended from the Highway Gothic road-sign face): wayfinding. Used for the UI,
  labels, card titles and navigation.
- **Literata** (made for long-form reading on screens): reading. Used for body text and takeaways.
- Scale: 13 / 15 / 18 / 23 / 30 px. Body is 18/1.65 Literata with a measure of 62ch or less. Titles are
  Overpass 800 at line-height 1.1 with balanced wrapping. Sentence case throughout and no all-caps
  labels. Numbers use tabular figures.

### Legend (shape + colour, never colour alone)

| Stop | Symbol | Colour |
|---|---|---|
| News, robotics | circle | route |
| Open source | square | contour |
| Lessons (theory, concept, language) | triangle | ink |
| Outdoors, useful skills | diamond | forest |
| Recall quiz | flag | route |

## Rules applied

- Native `<dialog>` for the interests and sync sheets: focus is trapped, Escape closes them, focus returns to the opener, and `overscroll-behavior: contain` stops background scrolling.
- Saving: a bookmark icon at the top and at the end of each stop saves the card. A small bookmark after each paragraph (and the takeaway) saves just that paragraph. Saved paragraphs show as quotes in the library and link back to the spot, which briefly highlights.
- Settings (interests, sync) open from the gear icon in the header.
- Toasts live in an `aria-live="polite"` region, and reversible actions get Undo (unsave, remove interest, disconnect).
- Every gesture has a button and a key alternative (swipe, the ← → keys, Back / Next stop).
- `touch-action: manipulation`, a deliberate tap highlight, 44 px targets, and visible `:focus-visible` rings.
- Animate only `transform` and `opacity`, never `transition: all`, and keep a static path under reduced motion.
- The URL reflects state: `#2026-12-07-3` opens that card and `#library` opens the library.
- Typography: curly quotes and `…` at render time, `text-wrap: balance` on titles, `pretty` on body text.
- Loading, empty, error and offline states are designed. The end of the route is a real success state, not a dead end.
- Copy uses the second person and plain verbs. Buttons say what they do ("Next stop", "Save", "Connect").

## Content: links and images

- Inline links in `dek`, `body` and `key` use `[text](https://…)`. Only https links are rendered.
- A card can have a lead `image`, and `body` can include `{"image": {...}}` entries between paragraphs.
- Image fields: `src` (an https URL or a repo path under `feed/img/`), `alt` (required: what the image shows),
  `width`, `height`, optional `caption`, `credit`, `creditUrl`, `license`, and `kind: "diagram"` (drawn on white).
- Allowed sources: original SVG diagrams committed under `feed/img/YYYY-MM-DD/`, freely licensed Wikimedia Commons
  files credited with author and licence, and a project's own README or social images for the open-source pick. No news
  photos, no images of real people, nothing without a clear licence.
- An image that fails to load removes its figure, so text never sits next to a broken image.

## Recommended reads

- Each stop can end with up to three **Recommended reads**: related stops from other editions, shown above Sources with the
  stop's legend symbol, label and date (and "read" once you've read it). They open with `#<date>-saved-<card-id>`.
- Links live in `feed/related.json` (`links` keyed by `<date>|<card-id>`, plus `rejected` pairs that must never come back),
  kept by `tools/related.py`: the morning run links each new stop to older ones (`auto`), and a Sunday pass prunes dead links,
  refreshes titles and fills missing links in both directions (`weekly`). Both runs review the suggestions and `drop` weak ones.
- Similarity is TF-IDF over title, dek, label, body, takeaway and image text, with a small bonus for the same category and label.

## Search

- The magnifier in the header (or `/`, or Ctrl/Cmd+K) opens a search sheet that drops from the top, so the phone keyboard
  never covers the field.
- It searches every edition in the archive: edition titles, stop titles, labels, deks, paragraphs, takeaways, quiz questions
  and answers, source names, and image alt text, captions and credits. Accents and case don't matter (`ojala` finds Ojalá).
- Every word must match the start of a word somewhere in the stop. Results rank by where they matched (title above label,
  dek, takeaway and images, then paragraphs and quizzes), then by date. Each result shows the best matching passage with
  the words highlighted, and image matches show a thumbnail.
- A result opens the exact paragraph (`#<date>-saved-<id>~<n>`) or figure (`~f<n>`, `~f0` for the lead image), which
  briefly highlights. Editions are read from the device cache first, so search works offline for saved editions and says
  how many it couldn't reach.

## Audio

- Each edition is recorded by `tools/publish_audio.sh` with the open-source Kokoro voice (`af_heart`, Apache-2.0 model).
- Recordings live on the `audio` branch as `audio/<date>/<card-id>.mp3`, plus `manifest.json` holding paragraph timestamps.
  The branch is rebuilt as one commit each day and keeps 14 days, so the repo doesn't grow.
- The app streams them from raw.githubusercontent.com: play/pause, seek, speed, next stop, auto-advance, the paragraph
  being read highlighted (tap a paragraph to jump to it), and lock-screen controls through the Media Session API.
- An edition without audio, or a file that fails to load, falls back to the device's built-in voice.

## Offline

- `sw.js` precaches the app and serves editions, images, fonts and audio from the device when there's no connection.
- On each open (unless turned off in Settings → Offline, or Data Saver is on) the app saves the newest 30 editions with their
  images, and the audio for the newest 7. Older audio is pruned. Saved audio is served with byte ranges so seeking works offline.
- The app asks the browser for persistent storage. Progress is kept locally and syncs when the connection returns.

## Motion

- Same-document View Transitions: cards slide in the direction of travel (the old card leaves first, the new one follows),
  Today and Library glide sideways, the dock slides away in the Library. Panels rise in and sink out with their backdrop.
- Small state changes ease: bookmarks fill, quiz answers, interest switches, the player bar.
- Browsers without View Transitions keep the simple card slide. Reduced motion turns all of it off.
