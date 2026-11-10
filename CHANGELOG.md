# Changelog

All notable changes to disinfo, an LED matrix dashboard: it (dis)plays (info)rmation.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions are dates (`YYYY.MM.DD`), with the git tag from v0.4.5 on. The milestones are the days a demo GIF or screenshot was committed (📸). Each shows a frame from it, with a link to the full GIF at that commit. Hardware changes are marked 🔧.

- Repository: [prashnts/disinfo](https://github.com/prashnts/disinfo)
- Branches: [`master`](https://github.com/prashnts/disinfo/tree/master) (current), [`llm-v1`](https://github.com/prashnts/disinfo/tree/llm-v1) (merged, 2026-10-04)

## Milestones

| Date | Milestone |
|---|---|
| 2023-04-12 | First code: weather and random facts on a HUB75 panel |
| 2023-04-22 | 📸 First demo shot |
| 2023-05-27 | 📸 GIF renderer; Paris Metro and Game of Life backgrounds |
| 2023-05-30 | 🔧 Raspberry Pi 4 |
| 2023-06-19 | Renamed `disp_info` → `disinfo` |
| 2023-07-21 | Web server; pub/sub state over Redis |
| 2023-09-09 | 📸 Solar clock |
| 2023-11-05 | Card stack and web UI |
| 2024-04-13 | 📸 Appliances: dishwasher, washing machine |
| 2024-05-25 | 🔧 Panels driven by Pico W over UDP |
| 2024-06-16 | Aviator: ADS-B flights and radar map |
| 2025-09-27 | 🔧 WebSocket HUB75 client; portrait 128×192 salon panel |
| 2025-10-19 | 🔧 Remote with sensors, telemetry back to the server |
| 2026-02-21 | 📸 Portrait layout; Home Assistant over WebSocket |
| 2026-07-15 | **First use of AI**: `find_sequences`, written by local LLMs from a prompt |
| 2026-08-15 | 📸 Photo of the panel on the wall |
| 2026-09-27 | `discore` library extracted (`llm-v1`, AI-assisted) |
| 2026-10-01 | 📸 GIF renderer timed correctly |
| 2026-10-25 | 📸 v0.4.6: touch, screen layouts, aviator redone |

---

## [Unreleased]

### Added
- **Malow's feeder**: at her meals (00:30, 08:30, 12:30, 16:30, 20:30, +10 s as the food drops) the desk's buzzer chimes C E G twice, and every screen shows her card, `fed hh:mm`, 20 min (`apps/feeder.py`, `feed` sound in the client).
- **Malow, the cat**: the 22:22 moments' nyan is now Malow, grey tabby and white, in nyan's style (`assets/raster/malow.py` draws `malow.gif`), and `malow-stand.gif`, up on her hind legs for her food. Sized as nyan was; the cat's sprite cache no longer misses every frame.
- **Ink follows the room**: Sensei's lux (the desk's sensor without it) picks a band, night, room or bright; each lifts the inks, bright to white with livelier meaning colors and a higher floor over pictures. The time and its seconds get their own tokens (`hero`, `hero2`).
- **Color & type system, v1** (`discore`): `Color` (a hex string with L*, luminance, mix), `Palette` tokens (`'@fg'`, `'@ok/a3'`) resolved when drawn, per screen (scheme `dark`/`vibrant`, profile `led`/`amoled`/`lcd`, runtime overrides in `disinfo.palette`); the glare cap on token inks by the font's stem; shapes (card, inset, pill, chip, scrim, tinted); type roles (`fonts.roles`); font fallback chains (bitocra7 → fusion8 → unifont), Galmuri11 Condensed.
- **Text stays readable over pictures**: text carries its glyphs (`Ink` marks, moved along like targets); where it's placed the guard leaves it, lifts or darkens it (flat ground) or adds a dark 1 px shadow (busy: photos, the map). Frost panels dim as much as their text needs.
- **Timers, everywhere**: known timers (an icon, a duration) in Redis (`di.timers.known`), saved from the dial or the entry; the newest timer first; a long one boops its last 7 s, then rings; done, it counts on (+02:13) a while, minutes for a cake; repeat; a turn starts from the timer in front (a pref). A timers tab on the web page (`/timers`). A touch or a turn while one rings mutes it on every screen (`buzzer` `stop`). The dial: turn and the time shows (steeper steps, a pause for the exact second), the known ones round the edge, a pill lending the dial to pick or +/-; its timers kept on the device, rung there. The entry: a pill and a sheet of chips and known timers.
- **The weather at home, measured**: the card's temperature from the stations around (Météo-France's, the airports'), no longer a model's. The humidity, the wind and its gusts, the pressure and where it's going, the cloud deck and fog from them too; the barometers indoors stand in.
- **A forecast from every model**: each one corrected by how it has done here and weighed by it, then pulled to what the stations see now. The card's high and low, the rain with how likely it is; the feel, strong gusts and a falling barometer when they matter. Every forecast is checked against the stations and scored, met.no's included.
- Weather graphs: a touch on the weather card opens the temperature (seen and ahead), the rain and the air in a card of their own, sliding in, with the feel, the dew point, the cloud's base and tomorrow in turn; while the metro's up they open under the weather card.
- Close the windows: a small card under the weather card while the wind blows in from where they face, hard, or with rain now or soon. Cards can have widgets attached under them, as wide (`discore`).
- The wind in the sky view: streaks over the roofs going with it, curling on the way, more and brighter the harder it blows. The wind layer switches them off.
- A weather page on the web server (`/weather`): the last day and the next two, what each source says now, and how good every forecast has been.
- Rain and snow in the sky view: falling along the wind when it rains or snows at home (snow from the weather state or the temperature), the sky and clouds overcast with it, snow on the roofs, the city's light on the clouds at night; a drop or a flake by the map's compass. The rain layer switches it off.
- Clouds in the sky view where the satellite sees them: puffs, far ones low and small, the ones over home high up. The satellite's low clouds show (the ground's grey measured per picture).
- The sky view follows the light by the window: Sensei and the desk's colour sensor against the brightest seen with the sun there, the lamps taken off. Worked out once for all screens in the data service; greys and darkens the sky, hides the sun, low cloud the satellite misses, cirrus from the model, the sun on the facades by day. Each source can be missing: the sky falls back to the next. The sky's brightness follows the room's light from the screen's own colour sensor, which also tells the lamps from the daylight by their colour. 🔧 The desk's colour sensor ranges itself (night to direct sun).
- Sky state: one doc for the sky, the weather and the time over home, fused once a minute from every source (the model, the light by the window, the satellite, Home Assistant, the radar, the planes; others can add theirs), each value with how sure it is and who said what. The sky view draws from it.
- The planes as weather balloons: the temperature and wind they report make a profile over home (freezing level, jet, inversions); contrails behind the planes where it's cold enough, lasting and spreading when the air up there is moist.
- **The real skyline in the sky view**: the roofs all around the window, from IGN's buildings, woods and rows of trees, and HeyWhatsThat's hills, near to far; the window nudged until the places seen from it (the waypoints) are over the roofs. Paris' stone by day, many facades white, hazier the farther and with the haze outside; the trees as crowns standing on their ground, by the season; the landmarks and the towers a little lighter; the antennas, chimneys and pylons, TV antennas on the near roofs; tower cranes at work, red and white; the Eiffel tower lit and sparkling at night. At night windows light up (window-shaped up close), and the tall ones have their red lights. A new version is built on its own, the last one shown meanwhile. Drawn once while the view stays put (it moves a pixel at a time).
- **Zen**, per screen (web page, or the entrance's button): only the time, the weather and the background, the planes without labels; a card asking for focus (a print starting, a tap) still comes through. It ends after an hour.
- The bottom stacks hidden on every screen, from the web page or the entrance's button; cards asking for focus still show.

- **The M5Dial on the fridge** (🔧 esp-displays' lite client): a round screen, the time over the solar clock; the dial sets a timer, a press opens a ring of apps as M5's launcher (timer, weather, music, lights, metro, printers). Touch too; the dial's clicks and the timer's tunes on its buzzer.
- JPEG regions on `/ws2` (`fmt=jpeg`), for clients short of memory. NFC cards in the telemetry, and to Home Assistant: its tag triggers (`tag_scanned`) and the card there.

- A robot by the clock's seconds while Claude works on disinfo.
- A note at the bottom of a screen for a while (web page, `/note`, `screens/note.py`), on one or every screen; or timed steps with a countdown, to walk someone through a test.
- 🔧 The desk's ToF works out what's in front of it on the client: someone there, where and how near (a lean shows as a move toward the screen), a hand near the screen like a button. The room's distances learnt (a chair left still for long becomes the room). The grid goes to the server only while the sensors card shows it, turned to the sensor's view.
- A hand near the screen brings the sky view, in zen, and turns it as the hand moves; a few seconds after the hand's gone, back to what was there (zen off, unless it was on before). Any time, the quiet hours too.
- The hand told from the body: nearer than it, held a moment (someone passing by is quicker), let go when it stops moving for long. 🔧 The desk's ToF can record its frames for a while (`tof_record`).
- Nyan Cat redone: crisp pixels and a rainbow along its path, all on screen; a bigger show the rarer the time (22:22 most, 14:14 less), 12:34 climbs stairs, 13:31 a mirrored pair, palettes by the hour; over the roofs with fireworks in the sky view.
- **The Eiffel tower, drawn as itself**: from its real outline at any size (the arch, the floors, the antenna, the lattice up close), its iron's brown by day, gold at night; the beacon's beam turns over the city, brighter in the haze, the lamp flaring as it comes round.
- **Trips in the sky view**: zoomed in on a landmark from home, the view crosses over to one from close by (a vantage picked where it shows whole, with its own skyline), stays a while, then comes back the same way. For the tower's sparkle, now and then on the tour, or from the web page (visit). The Eiffel tower, Montparnasse, the Mercuriales, Duo.
- Planes and sky linked (`aviator/link.py`, web checkbox, on by default): one plane at a time, 8 s on the map then 45 s in the sky, zoomed, tracked smoothly in the cards' clear box (a high plane squeezes the sky over the roofs, the view stays narrow); the Eiffel show wins over the turns. Tighter sky zoom (planes 14°, the tower 5–12°). A pressed view pressed again lets go; the displays' button toggles solar.
- **Satellites in the sky view**: the stations, the bright ones and the last month's launches (Starlink trains) from CelesTrak, where they are; shapes, not to scale, sunlit after dusk and before dawn, reddening into the earth's shadow, faint in it, a glint now and then. With nothing else on, the view follows a bright pass. The planes as shapes too (jets, heavies, light planes, helicopters).

### Changed
- Widgets on the shapes and tokens: cards, pills and backdrops the same everywhere (klipper, metro, aviator, weather, date, news, timers, entry, notes); news text without outlines.
- What's shown, one way for every widget: its checkbox on the web page switches it off till checked again; its `show_` button shows it for a while (checking it again) or hides it till its schedule brings it back. Kept for all the screens by the data service.
- Plane card, smaller: its photo under the whole card, dimmed, instead of a band of its own. The planes seen from the window, one at a time rolling up, attached under it (on their own without a card), no longer a scrolling line.
- The views (map, sky, solar) take turns over the day, the checked ones; one pressed shows for an hour. The solar view never brings the radar. The entrance has no sky view (`aviator_views`).
- The sky view looks at the waypoints' piece of the skyline, closer in, widening for the planes and now and then to the whole window; idle, it turns slowly to the sights around (the landmarks, a low sun or moon, where the planes are) and back. It pans up to a followed plane and drifts up and down otherwise, the near roofs sliding over the far ones.
- The sky view's controls on the web page: where it looks up or down and from which floor (kept), turning and zooming it for a while, and a demo: once around, slowly, through the skies one may see (morning to night, haze, rain, snow, fog, wind).
- **Lightning** in the sky view, from Blitzortung's strikes and Sensei's AS3935: storm towers where the cells are, each strike flashing where it fell (its return strokes, the sky lit behind the roofs), the thunder shaking the roofs as late as it would come. Sensei flashes the whole sky as it hears one and marks the strikes and the cell it heard. A storm brings the sky view (a checkbox), and a demo.
- **Calendar** card from the phones (an iOS Shortcut posts to /calendar): work while home, care days ahead, the rest just before; a tap: details, then the week. Marks and birthdays on web/calendar.html, a cal tab. Titles bounce, color emoji.
- **Lightning, livelier**: flashes light their own cloud, not the sky; the leader steps down, the branches go first, the channel cools violet; some stay in the cloud, crawling under the anvil. Strikes keep their rhythm (a steady delay, not Blitzortung's batches). Made-up flickers inside the cells at their own rate, rain shafts, the cells drifting along their track. Far storms (100-400 km, Blitzortung's relay) glow low on the horizon. Sensei's hit glows in from the edges.
- **The web page's controls** in a sidebar (or a window of their own), in tabs: views, sky, radar, shown, dev. A screen picked (above, or under its frame) gets its own views, sky, map and zen; "all" sets every screen. The sky tab: a compass of what the window sees (landmarks, waypoints, sun, moon, planes; drag to turn, tap a plane to follow), a scene of the demo held, the sky outside; what each screen shows now.
- Sliding digits go the way the value went: higher comes in from the top, lower from the bottom. The printer, the plane cards and the timer use it; the clocks keep theirs.
- The map's land reaches 80 km around home, past the planes (it ended in a 50 km square); the old one shows until it's fetched.
- Planes' trails: 8 min by default, up to 20 (the table keeps 20, thinned past 5 min: no bigger); darker and stronger in a light sky, contrails a bit more often, longer and whiter. No plane cards in the solar view's stacks unless pressed. The sky view's horizon higher: more of the roofs.
- The side stack scrolls no further than its end: the cards before the selected one stay in view, all of them, held still, when they fit (`discore`: `StackStyle(fill=)`).

### Fixed
- Two tests that failed only on a busy machine or beside a live Redis: acts before frames, the metro's fetches.
- The screens' clients took the server's messages (buzzer, haptics, display on/off) for frames since 2026-10-27 (text frames came as bytes): they act on them again.
- 🔧 The desk's ToF sensor: its zones' status read from the wrong zones (the driver left their bytes swapped), stale distances kept; read at 15 Hz, not 3.
- The stacks scrolled each card a pixel lower than the one before it; they all stop at the same place now.
- The web page's design demo buttons did nothing (refused by the server).
- The weather card's rain was an hour late.
- The sky view's big clouds had a notch cut on their right; they're heaped cumulus now.
- The desk's daylight colour was never learnt while a lamp stayed on.
- Telemetry from a client that restarted was ignored until its clock caught up; the timer took the encoder's restart (or the renderer's) for a big turn.
- The planes' cards were never shown: they're back for the planes passing overhead, and a tapped plane always gets its card.
- The web page's show buttons toggled each renderer on its own, so screens could disagree.
- The salon's client logged a missing remote a thousand times a second (2.4 GB a day on its SD card).
- Frosted cards had square corners since the frost dim (2026-10-29): the frost fades in over their rounded edges.
- Every process leaked a list per Redis pubsub message since the redis 8 bump (2026-10-25; hiredis < 3.4.2, hiredis-py#250): the server grew ~20 MB/h on the frames and stalled the screens once in swap. hiredis 3.5.0.

### Performance
- Back to before the color system: the guard looks only at text over pictures (`Picture` marks: sky, map, moon, covers) and checks cheaper; frost's dim and the sun's times cached. Compose −1.6 to −2.3 ms on the PC (desk 9.0 → 7.5, entry 11.6 → 9.6).
- The guard costs ~1.3 ms a frame (cached on the frame and the pixels under it, per ink box).
- Renderers on the server (Pi 5, awake): the timer no longer scans Redis each frame, nor the plane cards read it; frost reuses its blur while the pixels under it are the same. Compose salon 22 → 13 ms, desk 29 → 15 ms, entry 16 → 13 ms: within 48 and 42 fps now.
- HUB75 clients draw only what changed, and nothing when nothing did, the salon's CPU 125 → 57%, the desk's 117 → 56% (on `/ws2` now). What's left is the panel's own refresh.
- Memory (the server ran out, 2026-11-01): pydantic-ai commented out, the metro's notes and the news highlights skip the llm for now. −51 MB in each process (import: renderer 187 → 136, web 126 → 77, data 179 → 128 MB on the PC). The bench logs RSS.
- One websocket to Home Assistant, in the data service: the other processes get only the entities they read, over Redis (`di.ha.states`, `di.ha.state`), and call services through it. Each was keeping and parsing all 2,739. Bench RSS 286 → 201 MB, compose p90 salon 19.5 → 12.9 ms, desk 16.3 → 12.7 ms.
- xbus (`disinfo/xbus.py`): one Redis pubsub connection and thread per process, exact channels (each process parsed all of `di.pubsub.*`: telemetry ~21/s); Shared/View for data one process owns and the others read by key, Calls to the owner. HA, `PubSubManager` and the web server's frames on it.
- The data service reads the printers' cameras (≤10 fps, while drawn), Moonraker's websocket and the planes' routes, photos and thumbnails, for all over xbus: each renderer had its own (~30% of a core each on the server).
- Timers listed from a set (`di.timers.pks`), not a scan of all of Redis: ~100 round trips a second per process, now one.
- Telemetry on a channel per node (`di.pubsub.telemetry.<node>`): each process parsed every node's, ~21 a second.
- Lazy frames (`discore.elements.Lazy`): a card draws when its stack shows it; out of view, its place from its last size, and `draw_loop`'s painter idles. The weather, moon, music and printer cards. Compose on the server about the same (−0 to 5%): off-screen cards were a small part.
- Fewer dependencies: spectra (its colour scales are `screens.colors.scale`, same colours), pandas (only suncalc picked it up) and scikit-image (unused) removed, colormath2 and networkx with them; requirements-dev.txt gone. Import: renderer 136 → 97 MB, data service 128 → 89 MB on the PC.
- A card out of view no longer keeps its camera streaming: Lazy's size checks draw while `measuring()`, the stream isn't asked for then, and `draw_loop` composes them every 5 s only. The cameras were ~3 MB/s into the server with no card showing.
- A printer in error shows its camera 15 min (as done or failed), then a line: limn2, worked on, stays in error for days and streamed ~3 MB/s.
- The tower's sparkle drawn over the cached roofs (they were redrawn 4 times a second): the sky view during it 11 → 2 ms at 800x480 on the PC. Skylines built with ~25% less memory.
- The printer's line in error is its message (it was its job's name: none, an empty line). A plane with a non-ICAO address (tar1090's `~7a8ac5`) or an unassigned one no longer crashes the renderer on its flag.

## [2026.10.25] - v0.4.6: touch, screens, aviator redone

<img src="assets/changelog/2026-10-25.png" alt="disinfo on 2026-10-25" width="256">

📸 [`assets/disinfo-export.gif`](assets/disinfo-export.gif), rendered 2026-10-25 at 00:53 (the salon, 128x192, at night): 10 s at 25 fps, after a 20 s warm-up, at real speed.

Tag [`v0.4.6`](https://github.com/prashnts/disinfo/releases/tag/v0.4.6), on `master` since v0.4.5. AI-assisted (Claude Code).

### Added
- **Touch**: frames carry touch targets placed by the layouts; clients send touches over `/ws2` and the server does the action (a Home Assistant service or a remote action). Buttons in `discore.button`, held 5 s for HA buttons ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121), [`f9d9f74`](https://github.com/prashnts/disinfo/commit/f9d9f74)).
- **`/ws2`, frames pushed to the panels**: binary, only the regions that changed, a slow client skips to the newest. The web page and the HUB75 client (`protocol: v2`) use it ([`8cb126a`](https://github.com/prashnts/disinfo/commit/8cb126a), [`f8ed055`](https://github.com/prashnts/disinfo/commit/f8ed055)).
- 🔧 **Entrance screen**, `dientry` (400x240 on the Guition): weather, moon, music, and Home Assistant scenes and lights to touch ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121), [`f9d9f74`](https://github.com/prashnts/disinfo/commit/f9d9f74)).
- 🔧 **ESP displays**: a screen for the T4-S3 (`di_pcstate`), an MJPEG stream and buttons for displays, their sensors sent to Home Assistant ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121)).
- **Aviator, redone** ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121)):
  - Planes from the tar1090 receiver; a card for the ones seen from the window or passing overhead, the others numbered on the map.
  - Three views: the radar map, the sky out of the window (roofline, landmarks, stars, moon, sunset), the solar clock.
  - The map: OpenStreetMap land, metro and RER lines, landmarks, light mode, compass; layers, zoom, angle, trail and altitude from the web page ([`7a2d49d`](https://github.com/prashnts/disinfo/commit/7a2d49d), [`280de54`](https://github.com/prashnts/disinfo/commit/280de54), [`eecb2f0`](https://github.com/prashnts/disinfo/commit/eecb2f0), [`b3c520b`](https://github.com/prashnts/disinfo/commit/b3c520b)).
  - Weather on the map and in the sky: Météo-France rain radar, EUMETSAT clouds, wind ([`555a968`](https://github.com/prashnts/disinfo/commit/555a968), [`fb4e139`](https://github.com/prashnts/disinfo/commit/fb4e139)).
- **Screen layouts** (`discore.screen`): the items move off what has to stay in sight and off the spots they've lit longest (burn-in), on all four screens. Replaces the random offsets ([`f9d9f74`](https://github.com/prashnts/disinfo/commit/f9d9f74)).
- Grid layout, `discore.layouts.grid` ([`f9d9f74`](https://github.com/prashnts/disinfo/commit/f9d9f74)). A design system demo, written up in `docs/design-system.md` ([`20d845c`](https://github.com/prashnts/disinfo/commit/20d845c)).
- Météo-France Vigilance warnings on the weather card, with the next rain and the night's low ([`555a968`](https://github.com/prashnts/disinfo/commit/555a968)).
- Cards take turns fairly, weighted by `Widget.share`; a card on top can bring its background ([`d268487`](https://github.com/prashnts/disinfo/commit/d268487), [`5bc7ec0`](https://github.com/prashnts/disinfo/commit/5bc7ec0), [`5778aee`](https://github.com/prashnts/disinfo/commit/5778aee)).
- `SlidesStyle(edge=...)` for tickers; the printer card rolls its stats over the camera ([`e201a92`](https://github.com/prashnts/disinfo/commit/e201a92)).
- Pixel fonts with French accents, and the font licenses in `assets/fonts/LICENSES` ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121)).
- Benchmark, `python -m disinfo.bench` ([`024a6f0`](https://github.com/prashnts/disinfo/commit/024a6f0)).
- Dependabot: weekly update PRs (`.github/dependabot.yml`).
- **Paris metro, redone**: a card in the bottom stack on schedule, or for a minute from the button (pressed again, it hides).
  - The next trains one can still walk to (`walk_min`), and whether each line runs at a regular interval, whatever its messages say.
  - The lines' messages summed up by the local LLM, laid over the current time; it flags data that disagrees.
  - One job in the data service, fetching only while the card is wanted: a few requests a minute, one for all the lines' messages.
  - Stops, lines and schedule in `config/screen_data.json`.

### Changed
- **The renderer publishes raw frames** (RGB + zlib) on Redis, unchanged ones skipped ([`8cb126a`](https://github.com/prashnts/disinfo/commit/8cb126a)).
- Frame hashes no longer computed from pixels, `uname` on `sys._getframe` ([`024a6f0`](https://github.com/prashnts/disinfo/commit/024a6f0)); the radar map draws 3x faster while moving ([`280de54`](https://github.com/prashnts/disinfo/commit/280de54)).
- Backgrounds fade into each other; `Resize` blends instead of fading two frames over each other ([`80ac774`](https://github.com/prashnts/disinfo/commit/80ac774), [`280de54`](https://github.com/prashnts/disinfo/commit/280de54)).
- The time and date fade across on a side swap instead of sliding through the side stack.
- The data service doesn't refetch the weather at every restart ([`fb4e139`](https://github.com/prashnts/disinfo/commit/fb4e139)).
- `pyproject.toml`: version 0.4.6; `uv run pytest` runs all the tests.

### Fixed
- Buzzer acts lost on their way to the displays, and the buzzer blocking the sensors ([`20d845c`](https://github.com/prashnts/disinfo/commit/20d845c)).
- The desk's layout swapping sides every few seconds with plane cards ([`9a799f5`](https://github.com/prashnts/disinfo/commit/9a799f5)).
- Transitions: `place_at` / `composite_at` hashes, `SlideIn` between sizes, a new value mid-transition, a stack card whose picture changed ([`20d845c`](https://github.com/prashnts/disinfo/commit/20d845c), [`e201a92`](https://github.com/prashnts/disinfo/commit/e201a92), [`80ac774`](https://github.com/prashnts/disinfo/commit/80ac774), [`d268487`](https://github.com/prashnts/disinfo/commit/d268487)).
- A renderer crash in the scroller, the pub/sub thread dying, missing glyphs in the weather warnings ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121), [`fb4e139`](https://github.com/prashnts/disinfo/commit/fb4e139)).
- One Ctrl+C stops the renderer again; `/ws` and `/ws2` small fixes ([`8cb126a`](https://github.com/prashnts/disinfo/commit/8cb126a), [`bb33f3b`](https://github.com/prashnts/disinfo/commit/bb33f3b)).
- The Home Assistant client printed its access token when connecting ([`8cb126a`](https://github.com/prashnts/disinfo/commit/8cb126a)).
- Font licenses that the font files contradict ([`3162121`](https://github.com/prashnts/disinfo/commit/3162121)).
- The metro: every screen fetching on its own, too often, and trains matched to no direction; the schedule a day off. `Scroller.set_size` before a frame.

### Performance
`di_pcstate` at 200x150 / 800x480 / 720p, compose 21 / 33 / 60 → 8 / 23 / 44 ms, transport encode 6 / 39 / 70 → 0.3 / 1.7 / 3.4 ms. The desk (Pi 4) over `/ws2`: CPU 124% → 59%, 686 → 25 KB/s.

### Security
- Dependencies updated for the open advisories: Pillow 13 (ASCII text renders the same, accents over capitals 1 px higher), starlette 1.x, aiohttp, cryptography, pyjwt and others. `typer[all]` → `typer`.

## [2026.10.05] - v0.4.5: `discore`, Docker

<img src="assets/changelog/2026-10-01.png" alt="disinfo on 2026-10-01" width="256">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/73ac5ee/assets/disinfo-export.gif) ([`73ac5ee`](https://github.com/prashnts/disinfo/commit/73ac5ee)), rendered 2026-10-01: 10 s at 25 fps, after a 20 s warm-up, at real speed.

Branch [`llm-v1`](https://github.com/prashnts/disinfo/tree/llm-v1), created 2026-09-27 from [`299bdf0`](https://github.com/prashnts/disinfo/commit/299bdf0). The work on this branch is AI-assisted (Claude Code).

Tags v0.4.2 to [`v0.4.5`](https://github.com/prashnts/disinfo/releases/tag/v0.4.5), 2026-10-05, the last merge of `llm-v1` into `master` and fixes to the images and CI.

### Added
- Music slides, with album art cached and a Spotify mark ([`6ce6bbb`](https://github.com/prashnts/disinfo/commit/6ce6bbb)). Listening sessions (`utils/sessions.py`, [`d2d38aa`](https://github.com/prashnts/disinfo/commit/d2d38aa)).
- GIF renderer: `--fps` and `--warmup` options ([`73ac5ee`](https://github.com/prashnts/disinfo/commit/73ac5ee)).
- Docker image (`Dockerfile`, [`3c93d89`](https://github.com/prashnts/disinfo/commit/3c93d89)): `app` target, and a `demo` target with Redis and the sample config in one container ([`d0297a8`](https://github.com/prashnts/disinfo/commit/d0297a8)). The demo also runs `config/fake_server.py`, a tiny stand-in for Home Assistant (websocket: presence, light, weather and forecast, sun, moon, a playing speaker) and the ADS-B feed, so it shows weather and music without a home. Kagi news stays real ([`bf22303`](https://github.com/prashnts/disinfo/commit/bf22303)). Fonts are fetched at build time, not on every container start, and Noto Color Emoji is installed from apt so `render_emoji` draws real emoji instead of a fallback box ([`bf22303`](https://github.com/prashnts/disinfo/commit/bf22303)).

### Changed
- **`discore`**: the layout, text, scroller, sprite, stack, transition and widget components moved into their own package, `libs/discore`, with tests ([`e07faf9`](https://github.com/prashnts/disinfo/commit/e07faf9)).
- **Docker images are built when a `v*` tag is pushed**, no longer on every push to `master`. A tag `vX` publishes `ghcr.io/prashnts/disinfo:X` and `:latest`, and `:X-demo` and `:demo`. The per-commit `sha` tags are gone ([`bf22303`](https://github.com/prashnts/disinfo/commit/bf22303)).
- CI is split: `test.yml` runs the `discore` tests on every push, and `docker.yml` runs the full app tests (and a render smoke test) before building ([`bf22303`](https://github.com/prashnts/disinfo/commit/bf22303)).
- The MJPEG stream is decoded in `utils/mjpeg.py`, with a lighter printer card ([`beb38c2`](https://github.com/prashnts/disinfo/commit/beb38c2)).

### Fixed
- CI tests: `apt-get update` before installing system libraries, fonts fetched once before the render smoke test, the smoke test waits for the server instead of sleeping 5 s, and stops it afterwards. A server left running held the uv cache lock and hung the job's post-step for minutes ([`bf22303`](https://github.com/prashnts/disinfo/commit/bf22303)).
- GIF renderer timing ([`73ac5ee`](https://github.com/prashnts/disinfo/commit/73ac5ee)). Each frame now lasts as long as it took on the wall clock, in milliseconds. The delays used to be passed as `durations=` (which Pillow ignores) and were computed in seconds ÷ 1000, so every GIF from 2023 to 2026 has 0–10 ms frames and plays too fast.

## [2026.08.15] - The panel on the wall

<img src="assets/changelog/2026-08-15.jpg" alt="The panel on the wall, 2026-08-15" width="256">

📸 [`output-di.gif`](https://github.com/prashnts/disinfo/blob/605e3ea/assets/output-di.gif) ([`605e3ea`](https://github.com/prashnts/disinfo/commit/605e3ea)), a recording of the real panel.

### Added
- GIF support in sprites, and Nyan Cat on 22:22 ([`dd84b90`](https://github.com/prashnts/disinfo/commit/dd84b90), [`d2e20b0`](https://github.com/prashnts/disinfo/commit/d2e20b0), [`b388aea`](https://github.com/prashnts/disinfo/commit/b388aea)).
- Printer camera stream in the card ([`a241cf7`](https://github.com/prashnts/disinfo/commit/a241cf7)).
- News highlights ([`05946bd`](https://github.com/prashnts/disinfo/commit/05946bd)) and datetime highlights ([`a63ef90`](https://github.com/prashnts/disinfo/commit/a63ef90)). Time-sequence prompt ([`ec842df`](https://github.com/prashnts/disinfo/commit/ec842df)).

> **First use of AI in disinfo** (2026-07-15, [`a63ef90`](https://github.com/prashnts/disinfo/commit/a63ef90)). The datetime highlights' `find_sequences` (`disinfo/screens/date_time.py`: is it 12:34, or 13:13:13?) was generated by local LLMs (nemotron-3-nano among others) from a prompt, which is kept as the function's docstring. The code was written from that prompt in one go, not by AI-assisted editing.
- README rewrite and runtime notes ([`fce8aa7`](https://github.com/prashnts/disinfo/commit/fce8aa7) … [`8248ce7`](https://github.com/prashnts/disinfo/commit/8248ce7)).
- Horizontal stack ([`3feb5af`](https://github.com/prashnts/disinfo/commit/3feb5af)), div sizes and layout ([`7a2872c`](https://github.com/prashnts/disinfo/commit/7a2872c)), blank frames ([`1a9759e`](https://github.com/prashnts/disinfo/commit/1a9759e)). These came after the photo.

### Changed
- Blurs and references are cached ([`ac8d48e`](https://github.com/prashnts/disinfo/commit/ac8d48e), [`97f8eaf`](https://github.com/prashnts/disinfo/commit/97f8eaf)). Perf improvements ([`84aaa64`](https://github.com/prashnts/disinfo/commit/84aaa64)). Client, timer, stack and solar clock updates (2026-05-31 – 06-07).
- Metro disabled for now ([`03e64d6`](https://github.com/prashnts/disinfo/commit/03e64d6)).

### Fixed
- Overzealous image loader ([`47646d9`](https://github.com/prashnts/disinfo/commit/47646d9)). Double timers ([`8a20fc1`](https://github.com/prashnts/disinfo/commit/8a20fc1)). Node names ([`0b990b1`](https://github.com/prashnts/disinfo/commit/0b990b1), [`4fd268c`](https://github.com/prashnts/disinfo/commit/4fd268c)). Music widget ([`299bdf0`](https://github.com/prashnts/disinfo/commit/299bdf0)).

## [2026.03.08] - Richer printer card

<img src="assets/changelog/2026-03-08.png" alt="disinfo on 2026-03-08" width="256">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/5d31841/assets/disinfo-export.gif) ([`5d31841`](https://github.com/prashnts/disinfo/commit/5d31841))

### Changed
- The Klipper printer card shows the camera, progress and temperatures ([`5d31841`](https://github.com/prashnts/disinfo/commit/5d31841) … [`fe79566`](https://github.com/prashnts/disinfo/commit/fe79566)).

## [2026.02.21] - Portrait layout, Home Assistant over WebSocket

<img src="assets/changelog/2026-02-21.png" alt="disinfo on 2026-02-21" width="256">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/5783f4a/assets/disinfo-export.gif) ([`5783f4a`](https://github.com/prashnts/disinfo/commit/5783f4a)), the first export of the 128×192 portrait panel.

### Changed
- Home Assistant over WebSocket (`utils/hass.py`). Weather comes from HA instead of Pirate Weather ([`d209b65`](https://github.com/prashnts/disinfo/commit/d209b65)).
- News: better shuffle, longer display per story, Kagi errors handled ([`e0363b4`](https://github.com/prashnts/disinfo/commit/e0363b4), [`6861753`](https://github.com/prashnts/disinfo/commit/6861753), [`bd67ce4`](https://github.com/prashnts/disinfo/commit/bd67ce4)).
- `mlx` added ([`fdcda78`](https://github.com/prashnts/disinfo/commit/fdcda78)).

## [2025.11.16] - WebSocket panels, remote, frost

No screenshot for this period.

### Added
- 🔧 **WebSocket HUB75 client** (`clients/websocket_rpi_matrix`) ([`28dfd37`](https://github.com/prashnts/disinfo/commit/28dfd37), [`a526c80`](https://github.com/prashnts/disinfo/commit/a526c80) … [`be16db6`](https://github.com/prashnts/disinfo/commit/be16db6)):
  - The panel's Pi fetches frames from the server, which can now run in a VM or container, over WSS.
  - The second salon panel, `di2_salon`, is the 128×192 portrait display.
- 🔧 **Remote with sensors** (`di_remote.py`, gestures), with telemetry sent back to the server (`web/telemetry.py`) ([`88bd3cb`](https://github.com/prashnts/disinfo/commit/88bd3cb) … [`b36c371`](https://github.com/prashnts/disinfo/commit/b36c371)).
- 🔧 Modulino support in the client (buzzer), and a timer app ([`3ef0228`](https://github.com/prashnts/disinfo/commit/3ef0228), [`ba9bb63`](https://github.com/prashnts/disinfo/commit/ba9bb63)).
- MJPEG stream widget ([`9dd58d4`](https://github.com/prashnts/disinfo/commit/9dd58d4)), with locking and timeouts for the stream ([PR #3](https://github.com/prashnts/disinfo/pull/3), [`4c3b228`](https://github.com/prashnts/disinfo/commit/4c3b228)).
- Flip clock ([`931a5f7`](https://github.com/prashnts/disinfo/commit/931a5f7) … [`fe38ad7`](https://github.com/prashnts/disinfo/commit/fe38ad7)).
- "Liquid glass" frosted cards ([`e334f13`](https://github.com/prashnts/disinfo/commit/e334f13) … [`15eb099`](https://github.com/prashnts/disinfo/commit/15eb099)).
- News app ([`e464357`](https://github.com/prashnts/disinfo/commit/e464357)). Quickstart ([`599af1f`](https://github.com/prashnts/disinfo/commit/599af1f)). Web UI ([`7d198ac`](https://github.com/prashnts/disinfo/commit/7d198ac) … [`e92cac4`](https://github.com/prashnts/disinfo/commit/e92cac4)).

### Fixed
- Lag and stability on the new panels ([`f6dad31`](https://github.com/prashnts/disinfo/commit/f6dad31) … [`7301700`](https://github.com/prashnts/disinfo/commit/7301700)).

## [2025.07.28] - Printers, motion, e-paper

No screenshot for this period.

### Added
- Bambu printers through Home Assistant ([`62293b6`](https://github.com/prashnts/disinfo/commit/62293b6) … [`2b4325f`](https://github.com/prashnts/disinfo/commit/2b4325f)).
- 🔧 E-paper test on an M5Paper (`disinfo/epd/m5paper.py`, [`8fb4ae4`](https://github.com/prashnts/disinfo/commit/8fb4ae4)).
- 🔧 Ambient light sensor curve ([`f7ec816`](https://github.com/prashnts/disinfo/commit/f7ec816)) and a new presence sensor ([`cf0f6e0`](https://github.com/prashnts/disinfo/commit/cf0f6e0)).
- Off state ([`159498b`](https://github.com/prashnts/disinfo/commit/159498b)).

### Changed
- Motion handling ([`1fbe3a4`](https://github.com/prashnts/disinfo/commit/1fbe3a4) … [`aeea7b4`](https://github.com/prashnts/disinfo/commit/aeea7b4)). A reliable sensor removes the wake-up lag ([`ce9afe4`](https://github.com/prashnts/disinfo/commit/ce9afe4)).

## [2025.02.07] - Shazam and the card stack

<img src="assets/changelog/2025-02-07.png" alt="disinfo on 2025-02-07" width="256">

📸 [`export-02.gif`](https://github.com/prashnts/disinfo/blob/8925660/assets/export-02.gif) ([`8925660`](https://github.com/prashnts/disinfo/commit/8925660))

### Added
- Shazam service: songs playing in the room are recognised, with an indicator ([`7e7df28`](https://github.com/prashnts/disinfo/commit/7e7df28) … [`90b3607`](https://github.com/prashnts/disinfo/commit/90b3607)).
- The card stack: widgets register themselves and transition in and out ([`21620e8`](https://github.com/prashnts/disinfo/commit/21620e8) … [`84942a8`](https://github.com/prashnts/disinfo/commit/84942a8)).
- New clock ([`3b095a2`](https://github.com/prashnts/disinfo/commit/3b095a2)). Real temperature ([`2c3675f`](https://github.com/prashnts/disinfo/commit/2c3675f)).

## [2024.07.30] - Pico W panels, aviator

No screenshot for this period.

### Added
- 🔧 **Panels driven by Pico W boards over UDP**: `pico-study`, `pico-3dpanel`, and `pico-salon-a`/`-b`, with the salon split into two 64×64 halves ([`3434318`](https://github.com/prashnts/disinfo/commit/3434318) … [`534c65d`](https://github.com/prashnts/disinfo/commit/534c65d)). The brightness curve was updated to match ([`bc34cac`](https://github.com/prashnts/disinfo/commit/bc34cac) … [`be5cb5c`](https://github.com/prashnts/disinfo/commit/be5cb5c)).
- Aviator: ADS-B Exchange flights overhead, with aircraft icons, flags and a radar map ([`40bc293`](https://github.com/prashnts/disinfo/commit/40bc293) … [`a9829ec`](https://github.com/prashnts/disinfo/commit/a9829ec), [`2a16cf7`](https://github.com/prashnts/disinfo/commit/2a16cf7), [`4103e2b`](https://github.com/prashnts/disinfo/commit/4103e2b) … [`fe7507a`](https://github.com/prashnts/disinfo/commit/fe7507a)).
- Klipper panel, with ETA ([`125f22f`](https://github.com/prashnts/disinfo/commit/125f22f) … [`65ef142`](https://github.com/prashnts/disinfo/commit/65ef142), [`f7495e6`](https://github.com/prashnts/disinfo/commit/f7495e6)).
- Sleep screen ([`0f53887`](https://github.com/prashnts/disinfo/commit/0f53887)). The dishwasher is detected automatically ([`aa54faf`](https://github.com/prashnts/disinfo/commit/aa54faf) … [`eb251d9`](https://github.com/prashnts/disinfo/commit/eb251d9)).

### Changed
- Less data used ([`c9a28e6`](https://github.com/prashnts/disinfo/commit/c9a28e6)).

## [2024.04.13] - Appliances

<img src="assets/changelog/2024-04-13.png" alt="disinfo on 2024-04-13" width="320">

📸 [`export-01.gif`](https://github.com/prashnts/disinfo/blob/2b01825/assets/export-01.gif) ([`2b01825`](https://github.com/prashnts/disinfo/commit/2b01825))

### Added
- Dishwasher card with a segment display ([`a24f7c9`](https://github.com/prashnts/disinfo/commit/a24f7c9) … [`9b4d369`](https://github.com/prashnts/disinfo/commit/9b4d369)).
- 🔧 A `frekvens` renderer that sends frames over MQTT ([`a24f7c9`](https://github.com/prashnts/disinfo/commit/a24f7c9)).
- 🔧 Washing machine detector, for the 3D panel ([PR #1](https://github.com/prashnts/disinfo/pull/1), [`8515c7c`](https://github.com/prashnts/disinfo/commit/8515c7c), 2024-04-21).

## [2023.11.23] - Transitions, trash schedule, card stack, web UI

No screenshot for this period.

### Added
- Transitions and easing ([`6f2c371`](https://github.com/prashnts/disinfo/commit/6f2c371) … [`20d5a2c`](https://github.com/prashnts/disinfo/commit/20d5a2c)).
- Trash collection schedule ([`cad3935`](https://github.com/prashnts/disinfo/commit/cad3935) … [`7517209`](https://github.com/prashnts/disinfo/commit/7517209)).
- First card stack ([`b494ea7`](https://github.com/prashnts/disinfo/commit/b494ea7) … [`1fe3641`](https://github.com/prashnts/disinfo/commit/1fe3641)). Web UI ([`2518778`](https://github.com/prashnts/disinfo/commit/2518778) … [`5f0eb98`](https://github.com/prashnts/disinfo/commit/5f0eb98)).
- 🔧 Panel gamma ([`a429ba5`](https://github.com/prashnts/disinfo/commit/a429ba5)).

### Changed
- Presence and lux sensors migrated to Home Assistant ([`9fb3dd8`](https://github.com/prashnts/disinfo/commit/9fb3dd8) … [`e58d8c3`](https://github.com/prashnts/disinfo/commit/e58d8c3)).

## [2023.09.13] - Spectra temperature graph

<img src="assets/changelog/2023-09-13.png" alt="disinfo on 2023-09-13" width="320">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/5410918/assets/disinfo-export.gif) ([`5410918`](https://github.com/prashnts/disinfo/commit/5410918))

### Changed
- The temperature graph uses the spectra colour scale ([`5410918`](https://github.com/prashnts/disinfo/commit/5410918)). The OctoPrint card was repositioned ([`632e109`](https://github.com/prashnts/disinfo/commit/632e109)).

## [2023.09.09] - Solar clock

<img src="assets/changelog/2023-09-09.png" alt="disinfo on 2023-09-09" width="320">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/a90b48c/assets/disinfo-export.gif) ([`a90b48c`](https://github.com/prashnts/disinfo/commit/a90b48c))

### Added
- **Solar clock**: a 24 h dial with the sun on its path, day and night sky, and a background that reacts ([`351d211`](https://github.com/prashnts/disinfo/commit/351d211) … [`ff2e281`](https://github.com/prashnts/disinfo/commit/ff2e281)).
- Moon phase and sunrise/sunset ([`3caaa57`](https://github.com/prashnts/disinfo/commit/3caaa57) … [`d56babe`](https://github.com/prashnts/disinfo/commit/d56babe)).
- 🔧 Web server, so displays can connect to it, with remote buttons in the web page ([`8a33b75`](https://github.com/prashnts/disinfo/commit/8a33b75), [`3203fa4`](https://github.com/prashnts/disinfo/commit/3203fa4)). Install script ([`7850b70`](https://github.com/prashnts/disinfo/commit/7850b70)).
- Redesigned date and time ([`b0706b7`](https://github.com/prashnts/disinfo/commit/b0706b7) … [`4902194`](https://github.com/prashnts/disinfo/commit/4902194)). New fonts and metro logic ([`76b87b5`](https://github.com/prashnts/disinfo/commit/76b87b5), [`01dcefa`](https://github.com/prashnts/disinfo/commit/01dcefa)).

### Changed
- State moves over Redis pub/sub (sensors, weather, metro), and almost all sync Redis calls are gone ([`d60476c`](https://github.com/prashnts/disinfo/commit/d60476c) … [`712810e`](https://github.com/prashnts/disinfo/commit/712810e)). Pydantic 2 ([`d6aeec9`](https://github.com/prashnts/disinfo/commit/d6aeec9)).

## [2023.06.29] - Styled text, divs, `disinfo`

<img src="assets/changelog/2023-06-29.png" alt="disinfo on 2023-06-29" width="320">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/3bcf426/assets/disinfo-export.gif) ([`3bcf426`](https://github.com/prashnts/disinfo/commit/3bcf426))

### Added
- Typed state managers ([`3726cec`](https://github.com/prashnts/disinfo/commit/3726cec)). Styled text ([`3080282`](https://github.com/prashnts/disinfo/commit/3080282)). Divs with real rounded corners ([`10c69fe`](https://github.com/prashnts/disinfo/commit/10c69fe), [`c380b31`](https://github.com/prashnts/disinfo/commit/c380b31)). A transition manager for visibility ([`eccac70`](https://github.com/prashnts/disinfo/commit/eccac70)).
- 🔧 RGB matrix emulator, for development without the panel ([`9366994`](https://github.com/prashnts/disinfo/commit/9366994)).

### Changed
- The module was renamed from `disp_info` to `disinfo` ([`4abdc13`](https://github.com/prashnts/disinfo/commit/4abdc13)), along with `hstack`/`vstack`/`mosaic` ([`8a1be79`](https://github.com/prashnts/disinfo/commit/8a1be79)).

## [2023.05.30] - Metro disruptions, Pi 4

<img src="assets/changelog/2023-05-30.png" alt="disinfo on 2023-05-30" width="320">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/0ebe7a8/assets/disinfo-export.gif) ([`0ebe7a8`](https://github.com/prashnts/disinfo/commit/0ebe7a8))

### Added
- Metro disruption messages in multiline text that scrolls when full, with a warning line ([`a5fcc97`](https://github.com/prashnts/disinfo/commit/a5fcc97) … [`c239afc`](https://github.com/prashnts/disinfo/commit/c239afc)).
- Unified state and a debug UI ([`1cbda9f`](https://github.com/prashnts/disinfo/commit/1cbda9f), [`b2a61ed`](https://github.com/prashnts/disinfo/commit/b2a61ed)).
- 🔧 **Raspberry Pi 4** ([`54e57b9`](https://github.com/prashnts/disinfo/commit/54e57b9)), with threaded drawing ([`1be49a8`](https://github.com/prashnts/disinfo/commit/1be49a8) … [`6325e79`](https://github.com/prashnts/disinfo/commit/6325e79)).

## [2023.05.27] - GIF renderer, auto brightness

<img src="assets/changelog/2023-05-27.png" alt="disinfo on 2023-05-27" width="320">

📸 [`disinfo-export.gif`](https://github.com/prashnts/disinfo/blob/766516d/assets/disinfo-export.gif) ([`766516d`](https://github.com/prashnts/disinfo/commit/766516d)). Same day: [`8c58830`](https://github.com/prashnts/disinfo/commit/8c58830), [`2af30bd`](https://github.com/prashnts/disinfo/commit/2af30bd), [`297bfa5`](https://github.com/prashnts/disinfo/commit/297bfa5), [`c9b01f7`](https://github.com/prashnts/disinfo/commit/c9b01f7); and [`85c0e79`](https://github.com/prashnts/disinfo/commit/85c0e79), [`1cbda9f`](https://github.com/prashnts/disinfo/commit/1cbda9f) the next day.

### Added
- **GIF renderer** ([`8c58830`](https://github.com/prashnts/disinfo/commit/8c58830)): the canvas, exported as these milestone GIFs.
- 🔧 Auto brightness from the light sensor ([`d4d7f29`](https://github.com/prashnts/disinfo/commit/d4d7f29)), with a scipy-interpolated curve ([`fefe758`](https://github.com/prashnts/disinfo/commit/fefe758)).
- Multicolour "resonant" Game of Life backgrounds ([`e91cc9b`](https://github.com/prashnts/disinfo/commit/e91cc9b) … [`9ec220a`](https://github.com/prashnts/disinfo/commit/9ec220a)).

### Changed
- Source reorganised into components, screens and renderers ([`4e4f7de`](https://github.com/prashnts/disinfo/commit/4e4f7de) … [`c611bd1`](https://github.com/prashnts/disinfo/commit/c611bd1)).

## [2023.05.20] - Game of Life, Paris Metro, now playing

<img src="assets/changelog/2023-05-20.png" alt="disinfo on 2023-05-20" width="320">

📸 [`demo.png`](https://github.com/prashnts/disinfo/blob/1fd7861/assets/demo.png) ([`1fd7861`](https://github.com/prashnts/disinfo/commit/1fd7861))

### Added
- 🔧 Home Assistant and MQTT services, PIR motion wake-up, and remote input ([`7a73c93`](https://github.com/prashnts/disinfo/commit/7a73c93), [`11504b8`](https://github.com/prashnts/disinfo/commit/11504b8), [`2994481`](https://github.com/prashnts/disinfo/commit/2994481), [`db1158a`](https://github.com/prashnts/disinfo/commit/db1158a)). A second remote ([`4f5ccc6`](https://github.com/prashnts/disinfo/commit/4f5ccc6)).
- Now playing, with dithered album art ([`75c8622`](https://github.com/prashnts/disinfo/commit/75c8622), [`add4c03`](https://github.com/prashnts/disinfo/commit/add4c03)).
- Temperature graph ([`491c403`](https://github.com/prashnts/disinfo/commit/491c403)). 3D printer status from OctoPrint ([`7797e75`](https://github.com/prashnts/disinfo/commit/7797e75)). Plant info ([`a2a78cf`](https://github.com/prashnts/disinfo/commit/a2a78cf)).
- Paris Metro lines and timings ([`944ba43`](https://github.com/prashnts/disinfo/commit/944ba43), [`d4d5c40`](https://github.com/prashnts/disinfo/commit/d4d5c40)).
- Game of Life background ([`d6999ea`](https://github.com/prashnts/disinfo/commit/d6999ea)).
- 🔧 FIFO renderer for several panels ([`a84c283`](https://github.com/prashnts/disinfo/commit/a84c283), [`dad163e`](https://github.com/prashnts/disinfo/commit/dad163e)). FPS limit ([`ff3eab5`](https://github.com/prashnts/disinfo/commit/ff3eab5)).

## [2023.04.22] - First demo

<img src="assets/changelog/2023-04-22.png" alt="disinfo on 2023-04-22" width="320">

📸 [`demo.png`](https://github.com/prashnts/disinfo/blob/ebd6a9f/assets/demo.png) ([`ebd6a9f`](https://github.com/prashnts/disinfo/commit/ebd6a9f))

### Added
- 🔧 First code ([`6936c3c`](https://github.com/prashnts/disinfo/commit/6936c3c), 2023-04-12): weather and scrolling random facts, drawn with Pillow onto a HUB75 panel through [rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix).
- Weather icons, hourly confetti, Scientifica font ([`812b482`](https://github.com/prashnts/disinfo/commit/812b482), [`069850c`](https://github.com/prashnts/disinfo/commit/069850c), [`cedd013`](https://github.com/prashnts/disinfo/commit/cedd013)).
- Data service run by supervisord, using a scheduler ([`3023a23`](https://github.com/prashnts/disinfo/commit/3023a23), [`a727036`](https://github.com/prashnts/disinfo/commit/a727036)).
- Sixel renderer, for development in the terminal ([`cb81597`](https://github.com/prashnts/disinfo/commit/cb81597)).

[Unreleased]: https://github.com/prashnts/disinfo/compare/v0.4.6...master
[2026.10.25]: https://github.com/prashnts/disinfo/compare/v0.4.5...v0.4.6
[2026.10.05]: https://github.com/prashnts/disinfo/compare/299bdf0...v0.4.5
[2026.08.15]: https://github.com/prashnts/disinfo/compare/5d31841...605e3ea
[2026.03.08]: https://github.com/prashnts/disinfo/compare/5783f4a...5d31841
[2026.02.21]: https://github.com/prashnts/disinfo/compare/60f0eda...5783f4a
[2025.11.16]: https://github.com/prashnts/disinfo/compare/fe583c0...60f0eda
[2025.07.28]: https://github.com/prashnts/disinfo/compare/8925660...fe583c0
[2025.02.07]: https://github.com/prashnts/disinfo/compare/fe7507a...8925660
[2024.07.30]: https://github.com/prashnts/disinfo/compare/2edbdf1...fe7507a
[2024.04.13]: https://github.com/prashnts/disinfo/compare/78a8898...2b01825
[2023.11.23]: https://github.com/prashnts/disinfo/compare/5410918...78a8898
[2023.09.13]: https://github.com/prashnts/disinfo/compare/a90b48c...5410918
[2023.09.09]: https://github.com/prashnts/disinfo/compare/3bcf426...a90b48c
[2023.06.29]: https://github.com/prashnts/disinfo/compare/0ebe7a8...3bcf426
[2023.05.30]: https://github.com/prashnts/disinfo/compare/766516d...0ebe7a8
[2023.05.27]: https://github.com/prashnts/disinfo/compare/1fd7861...766516d
[2023.05.20]: https://github.com/prashnts/disinfo/compare/ebd6a9f...1fd7861
[2023.04.22]: https://github.com/prashnts/disinfo/compare/6936c3c...ebd6a9f
