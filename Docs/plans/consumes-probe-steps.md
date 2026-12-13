# Consumes probe: in-game steps

`/suu probe consumes` records into `SuuUIProbe.consumes` (saved on `/reload`). It needs the dev build (`wowlua install`, not `--release`). The research it answers is in `consumes-stacking.md` (its probe list at the end).

**Have in the bags** (whatever you own of these; more pairs answer more):
- two elixirs of the same stat in different strengths (Lesser Agility / Agility / Greater Agility, Mongoose), and two of another stat if you can
- a flask (two different flasks are better), stat food (two kinds), a scroll of a stat you also have an elixir for
- a healing or mana potion (two ranks if you can), a protection potion (Fire Protection or similar), a healthstone or bandage
- a sharpening stone, weightstone or wizard oil (a staff imbue scroll too, on a staff)

**Steps**
1. In town, out of combat: `/suu probe consumes`. A bar appears under the screen's centre (hover a button for what it does; drag the top strip to move it).
2. Click each bar button once: U1… (each uses its item), MH (stone onto the main hand), R (the rank macro), 0 (an item you have none of), L, C.
3. Stacking, out of combat, from the bags: drink the weaker elixir, then the stronger of the same stat; then a weaker one again on top of the stronger. Mongoose then Greater Agility. A scroll on top of the same-stat elixir. A second flask. A second stat food. On a staff: imbue scroll, then an oil.
4. Drag a bag item onto a bar button, and onto the green "drop" box. Pick an item up with a click and click a bar button with it.
5. Open-world fight: pull a mob. One second in, the probe tests the L button: red "Interface action failed" lines are expected. Mid-fight: click the U buttons, R (a potion), MH (the stone), MHm (the stone by macro), drink an elixir from the bags, a protection potion if you have one. Drag an item onto a button. Take a screenshot with the bar and the buff icons above it.
6. Enter a dungeon and repeat step 5 on a pull.
7. `/reload`.

`/suu probe consumes snap` records a moment (in combat too); `/suu probe consumes bar <itemID> …` puts chosen items on the use buttons; `off` stops; `reset` forgets.
