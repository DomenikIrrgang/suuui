# How consumables stack on Forever (research for the Consumes bar, 2026-12-13)

Confidence marks: **H** high (client data or official text says it), **M** medium (several independent community reports, or a player bug report with screenshots), **L** low (one secondary source, or guide sites that disagree with each other), **?** nobody has settled it, so it goes on the probe list.

Client data: Forever build 1.60.1.71346 (`wowf`, the newest on wago.tools), tables Item, ItemSparse, ItemEffect, ItemXItemEffect, Spell, SpellName, SpellEffect, SpellMisc, SpellDuration, SpellCategories, SpellCategory, SpellClassOptions, SpellAuraOptions, SpellLabel, SpellCooldowns. For comparison, SpellLabel from the TBC Anniversary build (2.5.6.71321) and Classic Era (1.15.9.71313). The scripts and dumps are in the scratchpad (`scripts/consumes.py`, `scripts/buffs.py`, `buffs.tsv`, `consumes-dump.txt`).

## Summary

1. **There are no Battle or Guardian elixirs.** (H for the client: no "Battle/Guardian Elixir" text and no label or category for it; M for the server, from player reports.) Different elixirs stack.
2. **The rule looks like "per stat, the strongest effect wins", checked effect by effect.** (M) Players report that same-stat buffs do not add up: Mongoose and Greater Agility, Intellect elixirs under Arcane Intellect. A Forever bug report (forever-bugs #663) shows how the game resolves it. A stronger armor buff (Lion Horn proc) **removed** a single-effect armor elixir outright. On the two-effect Elixir of the Phalanx it **set only the armor part to 0** and left the aura on; the armor came back when the proc ended. So a multi-stat buff is not one unit: each of its effects competes on its own (aura type + misc value).
   - **Whether a weaker drink is refused** ("A more powerful spell is already active", SPELL_FAILED_AURA_BOUNCED) or **replaces the active one** is not settled for consumables. The error exists on Forever for same-spell ranks (Rejuvenation, Renew, PW:S fixes). → probe.
3. **Fixed exclusive groups:**
   - one flask (H: tooltip "You can only have the effect of one flask at a time")
   - one Zanza potion (H: tooltip)
   - one Well Fed (M: guides agree, and Forever's own label 4697 marks every Well Fed spell; the data can't show the exclusivity itself)
   - one Blasted Lands buff (H that they share a 1-hour item cooldown, which already allows only one at a time; L/? whether they also exclude Zanza)
4. **Client data alone can't give the exclusivity groups.** On Classic and TBC they were server-side too. TBC Anniversary enforces Battle/Guardian, yet its client tables have no label, category or attribute for it. What the data does give: each buff's aura type, misc value and amount, so "same stat" can be computed. Also: which items share a spell ID, the Well Fed label, the flask and Zanza tooltip text, and the shared cooldown categories (potion, elixir/flask, healthstone/rune, Blasted Lands). Building the groups from the (aura type, misc) signature matches the user's description and the bug report. The probe has to confirm it per group.

## Consumables on Forever

Only items whose use applies a lasting aura are listed; the full list (400 rows) is `buffs.tsv`. "C" means a Forever profession recipe makes it (repo `tools/data/forever_recipes.tsv`). An item that exists in the client data may still be unobtainable: SoD-era IDs 2xxxxx without a recipe (Sigils, Arcane scrolls, Battle Hymn) are probably leftovers (L).

### Forever renamed or reworked classic items (H, client data; the classic names are from memory)
| Item ID | Classic name | Forever name / change |
|---|---|---|
| 9206 | Elixir of Giants | **Elixir of Greater Strength** (+25 Str, spell 11405) |
| 13445 | Elixir of Superior Defense | **Elixir of Greater Defense** (+450 armor) |
| 8951 | Elixir of Greater Defense | **Elixir of Defense** (+250 armor) |
| 3825 | Elixir of Fortitude | **Elixir of Lesser Fortitude** (+120 max health) |
| 3826 / 20004 / 3388 / 3382 | Troll's Blood **Potions** | Troll's Blood **Elixirs** (health regen) |
| 20007 | Mageblood Potion | **Mageblood Elixir** |
| 6373 | Elixir of Firepower | **Elixir of Fire Power** |
| 21546 | Elixir of Greater Firepower | **Elixir of Holy Power** (+40 Holy spell damage, new spell 1310077) |
| 9224 | Elixir of Demonslaying | **Potion of Demon Slaying**: 5 min, now on the 2-minute potion cooldown |
| 13452 | Elixir of the Mongoose (1 h) | 30 min in the client data (see the Dec 11 hotfix below) |

### Forever-only consumables (H: present in the client data, crafted by Forever recipes unless marked)
- **Flasks** (2 h, persist through death, one at a time): Flask of Natural Accuracy / Aggression / Precision / Swiftness (274273–274276). Each gives +30 Stamina, plus hit, crit, reduced dodge/parry or haste, but only in Mount Hyjal, Hyjal Summit and the Barrow Deeps. **Data bug:** Swiftness's spell 1293743 is *named* "Flask of Natural Accuracy", so matching auras by name would mix them up. Match by spell ID. The classic flasks Titans, Distilled Wisdom, Supreme Power, Chromatic Resistance and Petrification remain.
- **Elixirs (250328–250354, 30 min in the data):**
  - Strength / Ferocity (Str+Agi) / Grizzly (Str+crit)
  - Cunning (Agi+Int)
  - Intellect, Lesser Intellect / Owl (Int+crit)
  - Spirit ×4 ranks / Sages (Spi+crit, a new spell; not the classic "Elixir of the Sages" Int+Spi, which also exists) / Whale (Spi+crit)
  - Fortitude, Greater Fortitude (max health) / Phalanx (max health+armor)
  - Cleric's ×4 (healing) / Mageblood ×3 more ranks (mp5) / Wicked Regeneration (hp5+mp5)
  - Nature Power (nature spell damage), Lesser Arcane (spell damage)
- **"Endless" items (289082–289334, not crafted, source unknown):** Elixir of Endless Intellect / Power / Healing / Rapidity / Opportunity / Mana / Experience / Growth, Scroll of Endless Fortitude / Speed. Percent effects, 60 min, several "stack up to N times" (CumulativeAura 5). Possibly unreleased content. (Data H, availability ?)
- **Potions (all on the shared 2-minute potion cooldown, category 4):**
  - Spellblasting ×6 (spell damage), Frenzy ×6 (AP), Mender's ×6 (healing): 30-second buffs
  - Potions of Beast Slaying / Demon Slaying / Elemental Purging: 5 min
  - Caustic/Disorienting Smog, Dragonfire, Venomous Blood, Predatory Senses, Revealing Draught
  - Discolored and Perishable Healing Potions (healing potions reportedly moved to First Aid, L)
- **Food:** Forever reworked stat food. **Every food of one stat applies the same Well Fed spell**, and the food's amount comes in through the trigger (aura 227 "trigger spell with value"). So 20+ foods share one aura. Well Fed spells per stat:
  - 1248422 Strength, 1248420 Agility, 1248406 Stamina, 1248421 Intellect
  - 1249520 spell damage, 1249927 healing (teas), 1249926 Spirit (smoothies)
  - 1249519 AP/RAP, 1249523 crit, 1319310 armor (Plated Armorfish)
  - 1249521 fishing, 1249907 herbalism, 1248688/1294007 zone speed
  - 1225778–1225782 two-stat foods (Prowler Steak, Filet o' Flank, Sunrise Omelette, …)
  - Old classic Well Fed spells (19705 etc.) remain for holiday and vendor food.
  - Well Fed also gives +5% XP from kills (spell 1243969, H).
  - Dragonbreath Chili (proc, not Well Fed), the alcohols (Rumsey Rum variants, Gordok Green Grog, Kreeg's), Blessed Sunfruit / Sunfruit Juice and the holiday items (Elderberry Pie / Buttermilk Delight defense; Fire-toasted Bun / Dark Desire hit; …) are separate auras without the Well Fed label.
- **Scrolls:** classic Agility, Strength, Stamina, Intellect, Spirit and Protection I–IV (30 min). New: Scroll of Cat / Frog / Rat Familiar (Intellect, 60 min, summons a familiar). **Staff imbue scrolls:** Scroll of Imbue Precision / Greater Flame / Greater Frost / Spellbreak, 1 hour. They use a new spell effect 360, not the oils' temporary-enchant effect 54, so they may sit in a separate slot from oils (?).
- **World-drop and quest buffs:**
  - Juju Power / Might / Flurry / Ember / Chill / Guile are quest-class items (class 12), each on its own cooldown.
  - Winterfall Firewater and the new crafted **Distilled Firewater** (246948) use the **same spell 17038**.
  - Spirit / Swiftness / Sheen of Zanza; the Blasted Lands five (R.O.I.D.S., Lung Juice, Scorpok, Cerebral Cortex, Gizzard Gum), whose "Permanent" variants also exist in the data; Gift of Arthas.
- **Weapon oils and stones:** the classic sets, Blessed Wizard Oil and Consecrated Sharpening Stone, plus the staff imbue scrolls above. Rogue poisons and shaman imbues compete for the same temporary-enchant slot (classic engine behaviour, H).
- **Cooldown groups (H, data):**
  - potions: category 4, 2 min (includes protection potions, Free Action, Limited Invulnerability, rage potions)
  - healthstones + Dark Rune + Demonic Rune + Night Dragon's Breath + Whipper Root Tuber: **one shared category 1153, 2 min**. Frozen Rune: 3 min.
  - elixirs + flasks + Endless items: category 2593, 3 s
  - bandages: 150
  - Blasted Lands: category 103, 1 h, shared
  - Zanza: category 79, 3 s

### Changes since the data build (H, official)
Hotfix of 2026-12-11 (forum post by the community manager): "All stat-increase Elixirs with a 30 minute duration have had their duration increased to 1 hour". Winterfall and Distilled Firewater 20 → 30 min; many reagent cuts. The client tables still say 30 / 20 min, so **read the duration from the live aura, never from the data**. Community guides also mention an alchemy perk ("Mixology") that raises an alchemist's own elixir/flask duration and effect (L). If it exists, amounts in the data are not the player's amounts either.

## Stacking groups

"Signature" = SpellEffect aura type : misc value. For aura 29 (stat), misc 0–4 = Str/Agi/Sta/Int/Spi. For aura 13 (spell damage), misc is a school mask: 126 = all, 2 holy, 4 fire, 8 nature, 16 frost, 32 shadow. Other signatures: 34 = max health, 674:1 = armor, 85 = mp5, 161 = hp5, 135 = healing, 99 = AP, 124 = RAP, 290 = crit %, 22 = resistance, 30:95 = defense, 54 = hit.

| Group | Members (examples) | Rule | Conf. |
|---|---|---|---|
| Flask | all flasks incl. Natural ×4, Petrification | one at a time (tooltip) | H |
| Well Fed | every spell with label 4697 (all "Well Fed", old and new) | one at a time; same-stat foods share one spell ID anyway | M (same spell: H) |
| Zanza | Spirit / Swiftness / Sheen of Zanza (+Permanent) | one at a time (tooltip) | H |
| Blasted Lands | R.O.I.D.S., Lung Juice, Scorpok, Cortex, Gizzard | one at a time (shared 1-h cooldown makes it moot); with Zanza: classic said exclusive | H / ? |
| Same spell ID | Winterfall + Distilled Firewater; all foods of one Well Fed stat | can't coexist (engine) | H |
| Strength (29:0) | Greater Strength (ex-Giants), Strength, Ogre, Minor; Juju Power; R.O.I.D.S.; scrolls of Strength; Str food; Ferocity/Grizzly/Brute Force (Str part); Blessed Sunfruit | strongest Str effect counts | M (Juju Power vs Greater Strength disputed: some guides say "overwrites", others "untested") |
| Agility (29:1) | Mongoose, Greater/Agility/Lesser/Minor, Cunning & Ferocity (Agi part), Scorpok, Agi scrolls, Agi food | strongest counts | M (Mongoose vs Greater Agility reported by players and guides) |
| Stamina (29:2) | Stamina scrolls, Lung Juice, Spirit of Zanza (Sta part), Rumsey/Gordok alcohol, Sta food, the Natural flasks' +30 Sta, Mark of the Dawn | strongest counts; alcohol "one at a time" per guides | L/? |
| Intellect (29:3) | Greater Intellect, Intellect, Wisdom, Owl & Cunning (Int part), Cerebral Cortex, Int scrolls, Familiar scrolls, Int food, **Arcane Intellect/Brilliance** | strongest counts; class buff included | M (forum: Int elixir does nothing under Arcane Intellect) |
| Spirit (29:4) | Spirit ×4, Sages/Whale (Spi part), Gizzard Gum, Spirit of Zanza (Spi part), Spi scrolls, smoothies, Sunfruit Juice, Divine Spirit | strongest counts | L (by analogy) |
| Max health (34) | Lesser/Minor Fortitude, Fortitude, Greater Fortitude, Phalanx (health part), **Flask of the Titans** | strongest counts | ? (user: "health ones don't stack"; flask vs elixir untested) |
| Armor (674:1) | Defense ×4 ranks, Phalanx (armor part), Scrolls of Protection, Armorfish food, Lion Horn proc | strongest counts; single-effect loser removed, multi-effect loser's part set to 0 | M (bug #663) |
| Crit % (290) | Mongoose, Grizzly, Owl, Sages, Whale, crit food (Grilled Squid), Flask of Natural Aggression | only one +crit counts | L (guides; consistent with #663 mechanics) |
| Spell damage, all (13:126) | Greater Arcane, Arcane, Lesser Arcane, Supreme Power flask, spell-damage food, Spellblasting potions, holiday cream/sausage | strongest counts | ? |
| One school (13:2/4/8/16/32) | Holy / Fire / Nature / Frost / Shadow Power | own group per school; stacks with the all-school 13:126 (guides; matches classic) | L |
| Healing (135:126) | Cleric's ×4, healing teas, Mender's potions, Smoked Redgill | strongest counts | ? |
| mp5 (85) | Mageblood ×4, Wicked Regeneration (mp5 part) | strongest counts | ? |
| hp5 (161) | Troll's Blood ×4, Wicked Regeneration (hp5 part) | strongest counts | ? |
| AP (99/124) | Juju Might, Firewater, AP food, Frenzy potions | strongest counts (classic: Juju Might ≠ Firewater) | L |
| Defense (30:95) | Elderberry Pie, Buttermilk Delight | classic pairs exclusive | ? |
| Weapon (temp enchant, per hand) | oils, stones, poisons, shaman imbues | one per hand (engine) | H; staff imbue scroll vs oil: ? |
| Potion cooldown | all potions incl. protection, Spellblasting/Frenzy/Mender's, slaying | one per 2 min (not an aura rule) | H |
| Healthstone/rune cooldown | healthstones, Dark/Demonic Rune, Whipper Root, Night Dragon's Breath | one per 2 min, shared | H |

Design consequence: "counts as up when any buff that doesn't stack with its item is active" works for single-signature items. For a **multi-signature** item (Mongoose = Agi + crit, Phalanx = health + armor, Cunning, Ferocity, Grizzly, Owl, Sages, Whale, Brute Force, Spirit of Zanza, Wicked Regeneration), the game keeps the aura and zeroes only the covered part. So "up" should mean: its own aura is active, or **every** one of its signatures is covered by an active buff of at least equal value. If only some are covered, it is "partly covered". Same-stat class buffs (Arcane Intellect, Divine Spirit, Fortitude, Mark of the Wild's 29:-1) count as cover too. The user excluded class buffs from the bar, not from the rule.

## Confirmed in the game (2026-12-17, by the user)

These replace the guesses above and are the rule in `src/Core/Consumables.wowlua`:
- **Food** stacks with elixirs and scrolls of the same stat. Only another Well Fed replaces it.
- **Alcohol** (Rumsey Rum Black Label) stacks with Stamina food, Power Word: Fortitude and Stamina scrolls. Only another alcohol replaces it (the list: `tools/data/consumables_rules.tsv`).
- **Scroll of Stamina** doesn't stack with the priest's Power Word: Fortitude; other consumables don't affect it. The bar takes the other scrolls to work the same way with their class buffs (not confirmed for each).
- Elixirs: different ones stack, two of the same stat don't.

## What the data can derive

Can (H):
- Per item: the on-use spell (ItemEffect trigger 0, through ItemXItemEffect), following triggers (food → 10 s "Nutritious Food" → Well Fed via aura 227; Sheen → 30003).
- Per aura spell: each effect's aura type, misc value and base points → the signature list, and amounts for "stronger/weaker" ordering within one Forever build. Caveats: hotfixes, perks, and food amounts carried in the trigger's BasePoints of the eating aura, not the Well Fed spell (which says 1).
- Shared spell IDs between items (firewaters, foods).
- **SpellLabel 4697 = every Well Fed spell** (Forever-only; used by Wastewanderer Rations "Well Fed buffs metabolize slower"). Label 4519 marks the Forever alchemy rework items, potions included, so it is not an exclusivity group. Label 1299 = world buffs.
- Flask and Zanza exclusivity from the tooltip text (Spell.Description "only have the effect of one flask / one Zanza potion").
- Cooldown sharing (ItemEffect.SpellCategoryID + CategoryCoolDownMSec, SpellCategories.Category, SpellCooldowns): potions 4, elixir/flask 2593, healthstone/rune 1153, Blasted Lands 103, bandages 150.
- Item kind (Item.ClassID/SubclassID: 0/1 potion, 0/2 elixir, 0/3 flask, 0/4 scroll, 0/5 food, 0/7 bandage, 0/8 other, 12 quest/juju).

Can't:
- Which signatures the server treats as exclusive. There is no SpellSpecific, spell_group or "elixir type" in the client. TBC Anniversary enforces Battle/Guardian with no trace in SpellLabel, SpellCategory or attributes. Forever's own elixirs even dropped the old potion spell family (SpellClassOptions 13); the classic ones keep it.
- Whether a weaker drink is refused or overwrites, and whether newest or strongest wins.
- Cross-group exclusions that don't share a signature (Zanza ↔ Blasted Lands, alcohol ↔ alcohol of different stats, holiday pairs, Juju Power vs elixir).
- Live durations and amounts after hotfixes, or with an alchemist's perk.

Suggested build: a `tools/gen_consumes.py` like `gen_recipes.py` that writes `src/Data/Consumes` with item → aura spell(s) → signatures (+ base amount), the Well Fed set (label 4697) and the flask set (subclass 0/3). On top of it, a short hand-kept table of the special groups (Zanza, Blasted Lands, alcohol, holiday pairs) and of signatures the probe shows *do* stack. Runtime: match the player's auras by spell ID against that table. The memory note stands: own auras may not be readable in dungeon combat.

## Sources

- Client tables, Forever 1.60.1.71346: https://wago.tools/db2/<Table>/csv?build=1.60.1.71346 (TBC 2.5.6.71321, Era 1.15.9.71313 for comparison). H.
- Repo: `tools/data/forever_recipes.tsv` (which items Forever recipes make).
- Another addon's Forever consumables list (read only as evidence of which items exist; nothing copied). Its notes agree on "one shared Well Fed per stat" and on Zanza + Blasted Lands sharing.
- Blizzard forums, "How many alchemy buffs are allowed?" (players, 2026-10-28): "The guardian/battle elixir thing doesn't exist in wow forever … Some don't stack, like agility and mongoose elixirs … Flasks are still limited to one active only"; "Intellect elixirs don't stack with Arcane Intellect". https://us.forums.blizzard.com/en/wow/t/how-many-alchemy-buffs-are-allowed/2395152 (M)
- Blizzard forums, "Adjustments to Consumables are Now Live – December 11" (community manager, 2026-12-11): elixir durations and reagents; nothing about stacking. https://us.forums.blizzard.com/en/wow/t/adjustments-to-consumables-are-now-live-december-11/2447585 (H)
- Forever bug tracker #663 "The Lion Horn of Stormwind proc removes armor elixirs" (2026-12-01, open, with video): the strongest-wins / per-effect-suppression evidence. https://github.com/ClassicWoWCommunity/forever-bugs/issues/663 (M)
- Forever bug tracker #161, #44, #379: "A more powerful spell is already active" for lower ranks / equal PW:S; dev comment "You should get an error that there is a more powerful spell active if you have a higher rank of the spell on a target." https://github.com/ClassicWoWCommunity/forever-bugs/issues/161 (H for same-spell ranks only)
- Community guides (secondary; claims differ, some contradict the data, e.g. "Forever has no Stamina elixir"):
  - https://wowforever.be/guides/raid-consumables/ (one Well Fed + chili + one alcohol; Juju Power overwrites Greater Strength; one crit bonus; school groups separate)
  - https://bindonforever.com/articles/can-you-stack-elixirs-wow-forever (Blizzard podcast ep. 5: "stack up with a million different consumables"; same-stat rule untested)
  - Icy Veins Forever consumables pages (Mongoose does not stack with Greater Agility); Wowhead Forever "Consumables for Raiding Overview Guide" (Serenal, 2026-12-09; body not fetchable, only quoted via search) and Protection Warrior consumables (Juju Power overriding Greater Strength)
  - rankedboost.com/world-of-warcraft/forever/buffs/, epiccarry.com, warcraftmaps.com/guides/consumable-stacking (Juju Power vs Greater Strength "unconfirmed")

  All L.

## Probe list (`/suu probe consumes`)

Each step: record the auras before and after (spell ID, points per effect if readable, expiration), UI_ERROR_MESSAGE / the cast-failed reason, and whether the item was used up.

1. **Same stat, single effect, strong after weak:** Elixir of Agility, then Elixir of Greater Agility. Both stay, the first is removed, or is the second refused?
2. **Weak after strong:** Greater Agility, then Elixir of Agility. Refused with "A more powerful spell is already active" (item kept?), or does it replace?
3. **Equal strength, different items:** Elixir of the Mongoose, then Elixir of Greater Agility (both +25 Agi). Which wins, and does Mongoose keep its crit part?
4. **Multi-stat suppression:** Mongoose, then Elixir of the Grizzly (both +2% crit). Two auras with crit at 2+2, or one crit part zeroed? Also Elixir of Cunning on top of Greater Agility (is Agi zeroed while Int stays?).
5. **Health:** Elixir of Greater Fortitude with Flask of the Titans; Fortitude with Greater Fortitude; Phalanx with Greater Fortitude.
6. **Armor:** Scroll of Protection IV with Elixir of Greater Defense; Armorfish food with an armor elixir.
7. **Scroll vs elixir:** Scroll of Agility IV with Elixir of Agility; Scroll of Intellect IV with Arcane Intellect.
8. **Juju vs elixir:** Juju Power with Elixir of Greater Strength; Juju Might with Firewater; Firewater with Distilled Firewater.
9. **Spell damage:** Greater Arcane Elixir with Elixir of Shadow Power (one school + all), with Flask of Supreme Power, with spell-damage Well Fed; Arcane Elixir with Greater Arcane.
10. **Well Fed:** Agility food, then Stamina food (does the second replace the first?); a two-stat food over a one-stat food; Well Fed + Dragonbreath Chili in both orders; Well Fed + Rumsey Rum Black Label; two alcohols of the same stat (Rumsey + Gordok Green Grog).
11. **Zanza / Blasted Lands:** Spirit of Zanza with R.O.I.D.S.; Swiftness of Zanza with Spirit of Zanza (refused or replaced).
12. **Flasks:** Flask of the Titans, then Flask of Supreme Power (refused or replaced?); a Natural flask with a classic flask.
13. **Class buffs:** Arcane Intellect + Elixir of Greater Intellect, Divine Spirit + Elixir of Spirit, Fortitude + Stamina scroll. Does the elixir show at 0 or get refused?
14. **Weapon:** staff imbue scroll + Brilliant Wizard Oil on the same staff (two enchants?); oil over a poison or shaman imbue.
15. **Readability for the bar:** are the effect amounts (`points`) of own consumable auras readable, or secret? In and out of combat, in a dungeon. Does a suppressed effect read as 0?
16. **Durations after the hotfix:** the live aura duration of Mongoose and a Forever elixir (expect 1 h); Firewater (expect 30 min).
