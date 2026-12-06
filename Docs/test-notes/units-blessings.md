# Test notes: units-blessings

Area: Blessing assignments (`src/Units/Blessings.wowlua` and
`src/Units/Blessings/`), its probe (`src/Diagnostics/BlessingsProbe`), and
what Core gained for it (another prefix's addon messages in `Core/Comm`,
markers in `UI/UnitFrame`). Written on wowlua 0.13.17, 2026-12-06.

## Test files

| Source | Test file | What it covers |
|---|---|---|
| Blessings | `Units/Blessings.test.wowlua` | a warrior alone, a paladin alone (auto-assign, a marker), a party paladin heard over the protocol and by SuuUI's hello, rights (leader, member, your Free assignment), a note, combat holding what arrives, your edits sent, REQ answered by whisper, auto-assign with two, quiet, off and on |
| Blessings/Data, Wire, Store, Auto | `Units/Blessings/*.test.wowlua` | the numbers, every message both ways and what is refused, the store, rights and words, auto-assign for 1, 2, 3, 4-7 paladins |
| Blessings/Roster, Sync, Need | same path | names, classes, roles and who leads; MASSIGN, PASSIGN, NASSIGN, CLEAR, PPLEADER, malformed, the outbox; per class counts, times, the class buttons' spells and units, Auto buff's next, exceptions, range |
| Blessings/Window (+ Window/Parts) | same path | states (lead, member, combat, quiet, party, solo), folding, menus, the foot |
| Blessings/Bar (+ Bar/Face, Bar/List) | same path | buttons per class, counts, tones, attributes, the hover list, Auto buff, combat, Show, quiet, the preview, the Auto key |
| Blessings/Markers, Notify, Keys, KeyField, Settings | same path | markers per blessing and their look, the note's words, bindings and suggested keys, the key field, the settings' rows and preview |
| Diagnostics/BlessingsProbe | `Diagnostics/BlessingsProbe.test.wowlua` | the prefix, messages (shapes only), symbols, spells, samples in and out of combat |

## What the emulator can't show

- Whether the other blessing addon's messages arrive in combat, and how
  Forever names their sender on this prefix ("First Last" is assumed, as
  for SuuUI's own prefix): `/suu probe blessings` records both.
- Auras in combat: the emulator lets addon code read them; the game
  doesn't ("Auras cannot be accessed when secret while tainted"). The
  module never reads them in combat, so the tests can't tell the
  difference; the bar's in-combat timers come from engine aura containers,
  unverified in game under a protected parent.
- `C_Spell.IsSpellInRange` for group members: the emulator answers by
  distance; the game may answer secret (then "not known", taken as in
  range).
- The game's default bindings (as the emulator has them) give Shift-B to
  Open all bags and Shift-F to an action bar's button, so Auto buff's
  suggested key stays unbound on a fresh character (the window has none).
- A wrapped OnLeave runs only after a wrapped OnEnter on the same frame
  (`_wrapentered`, Blizzard's SecureHandlers.lua): the bar wraps both on
  every frame of a class's hover list.
