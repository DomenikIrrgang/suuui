# tools/gen_consumables.py
# Writes src/Data/Consumables.wowlua: what the Consumes bar needs to know of
# Forever's consumables, per item ID, from Forever's client tables (DB2) on
# wago.tools (the research of 2026-12-13: Docs/plans/consumes-stacking.md):
#   * kind: flask, elixir, food, zanza, scroll, buff (jujus, Blasted Lands,
#     alcohol, holiday treats, other buffs), weapon (stones, oils, poisons,
#     staff imbue scrolls), potion, protection (a school's absorb potion),
#     healthstone, managem, rune, bandage
#   * the buff spells it applies (by spell ID: names are not unique, e.g. the
#     Flask of Natural Swiftness's spell is named "Flask of Natural
#     Accuracy"), and its stats: aura type and misc value as a stat key
#     (STAT below), with the amount; food's amount comes with its trigger
#     (aura 227 hands the value to the Well Fed spell, which says 1)
#   * group: one at a time, whatever the stats (flask: the tooltip's "only
#     have the effect of one flask"; wellfed: SpellLabel 4697, Forever's mark
#     on every Well Fed spell; zanza: "one Zanza potion"; blasted: the Blasted
#     Lands buffs' shared 1-hour cooldown, category 103; alcohol: by hand,
#     tools/data/consumables_rules.tsv); a weapon's hand is
#     the bar's own (one temporary enchant per hand)
#   * cd: a shared cooldown (potion: category 4, 2 min; stone: 1153,
#     healthstones, runes and the mana gems, 2 min; bandage: 150; blasted)
#   * chain: items of one family (the same kind and stat keys, or the same
#     effects for potions without a buff; stones and oils by their enchant's
#     main stat and the weapons they fit), best first, for falling back to a
#     lower rank in the bags
#   * buffs[spellID]: the stats of every buff above and of the class buffs
#     that count as cover (tools/data/consumables_cover.tsv, by name: every
#     rank a player class casts); variable[spellID]: a Well Fed spell whose
#     amount comes from the food (buffs holds the least of its foods)
#   * source[spellID]: where a buff comes from when that decides what it
#     stacks with (Core/Consumables has the rule): food, alcohol, scroll,
#     class (a class buff); none for elixirs and every other consumable
#   * warn: when the bar warns, by kind (WARN below)
# Durations are not kept: the hotfix of 2026-12-11 made the 30-minute
# elixirs 1 hour without a client change, so the bar reads the live aura.
# Names are not kept either: the game gives them at run time.
# Left out: items without a name, deprecated, test and placeholder items,
# and the IDs 180000-239999 (Season of Discovery's and other versions'
# items still in the client) unless a recipe of Forever's own professions
# makes them (tools/data/forever_recipes.tsv, not "SEASON OF DISCOVERY").
#   sh tools/update_consumables.sh
#   (or: python3 -I tools/gen_consumables.py <dir with the CSVs> <build> src/Data/Consumables.wowlua;
#   CONSUMABLES_LIST=1 prints every item with its name, kind, stats and chain, and the chains by name)
import csv, sys, os, re, collections

DIR, BUILD, OUT = sys.argv[1:4]
HERE = os.path.dirname(os.path.abspath(__file__))
def rows(t): return csv.DictReader(open(os.path.join(DIR, t + '.csv'), encoding='utf-8'))
def tsv(path): return csv.DictReader((l for l in open(path, encoding='utf-8') if not l.startswith('#')), delimiter='\t')

# When the bar warns that a buff runs out (seconds left), by kind: long
# buffs early enough to finish a pull, food before the next meal break.
# Kinds without a lasting buff (potions, stones, bandages) don't warn.
WARN = {
    'flask': 600,      # 10 min: a 2-hour flask, renewed between pulls
    'zanza': 600,      # 10 min: 2 hours as well
    'elixir': 300,     # 5 min
    'scroll': 300,
    'buff': 300,
    'weapon': 300,     # stones, oils, poisons: 30 or 60 min on the weapon
    'food': 120,       # 2 min: eating takes 10-30 s out of combat
    'potion': 0, 'protection': 0, 'healthstone': 0, 'managem': 0, 'rune': 0, 'bandage': 0,
}

# A shared cooldown's category -> the group the data names it by
COOLDOWN = {'4': 'potion', '1153': 'stone', '150': 'bandage', '103': 'blasted'}
ELIXIR_CATEGORY = '2593'          # elixirs, flasks, Endless items: 3 s
WELL_FED_LABEL = '4697'
CLASS_SET = {'Mage': '3', 'Warrior': '4', 'Warlock': '5', 'Priest': '6', 'Druid': '7',
             'Rogue': '8', 'Hunter': '9', 'Paladin': '10', 'Shaman': '11'}
STAT_NAMES = {0: 'str', 1: 'agi', 2: 'sta', 3: 'int', 4: 'spi'}
SCHOOLS = [(1, 'physical'), (2, 'holy'), (4, 'fire'), (8, 'nature'), (16, 'frost'), (32, 'shadow'), (64, 'arcane')]
ONE_HAND = (1 << 0) | (1 << 4) | (1 << 7) | (1 << 13) | (1 << 15)   # axe, mace, sword, fist, dagger
OFF_HAND_SLOTS = (1 << 13) | (1 << 22)                              # INVTYPE_WEAPON, INVTYPE_WEAPONOFFHAND
FISHING_POLE = 1 << 20
JUNK = re.compile(r'^None$|Deprecated|\[PH\]|\[DEP\]|UNUSED|DNT|\bTest\b|\bOLD\b|Testing', re.I)
OTHER_VERSIONS = range(180000, 240000)

def schools(mask):
    return [n for b, n in SCHOOLS if mask & b]

# An aura's effect as stat keys: (key, amount), several for a mask. Keys a
# buff of another spell can share; the auras that are one spell's own
# (dummies, procs, triggers) key by the spell, so they never cover another.
OWN = {'0', '2', '4', '6', '7', '8', '12', '18', '19', '23', '39', '42', '56', '60', '77', '201', '226', '227', '243'}
def stats_of(aura, misc, amount, spell):
    a, m = int(aura), int(misc)
    if aura in OWN:
        return [('spell:%s' % spell, amount)]
    if a == 29 or a == 80 or a == 137:
        pre = {29: '', 80: 'pct.', 137: 'tpct.'}[a]
        names = list(STAT_NAMES.values()) if m == -1 else [STAT_NAMES.get(m, 'stat%d' % m)]
        return [(pre + n, amount) for n in names]
    if a == 22:
        out = [('armor', amount)] if m & 1 else []
        return out + [('res.' + n, amount) for n in schools(m & ~1)]
    if a == 13:
        if m in (126, 127): return [('sp', amount)]
        return [('sp.' + n, amount) for n in schools(m)]
    if a == 69:
        if m in (126, 127): return [('absorb', amount)]
        return [('absorb.' + n, amount) for n in schools(m)]
    if a == 30:
        return [('defense' if m == 95 else 'skill.%d' % m, amount)]
    if a == 79:
        return [('dmgpct' if m in (126, 127) else 'dmgpct.%d' % m, amount)]
    if a in (102, 131, 180):
        return [({102: 'ap.vs', 131: 'rap.vs', 180: 'sp.vs'}[a] + str(m), amount)]
    simple = {34: 'health', 418: 'mana', 135: 'heal', 85: 'mp5', 161: 'hp5', 99: 'ap', 124: 'rap',
              290: 'crit', 57: 'spellcrit', 54: 'hit', 55: 'spellhit', 49: 'dodge', 47: 'parry',
              193: 'haste', 65: 'spellhaste', 240: 'expertise', 31: 'speed', 58: 'swimspeed',
              61: 'scale', 200: 'xp', 24: 'manaregen'}
    if a == 674 and m == 1: return [('armor', amount)]
    if a in simple: return [(simple[a], amount)]
    return [('a%d:%d' % (a, m), amount)]
# keys that make an item worth a place on the bar as a "buff" (stats a
# player keeps up); anything else (a dummy, a speed boost) leaves it out
def known(key):
    return not key.startswith('spell:') and not re.fullmatch(r'a\d+:-?\d+', key)

# --- the tables ---------------------------------------------------------
spellName = {r['ID']: r['Name_lang'] for r in rows('SpellName')}
spellText = {r['ID']: r['Description_lang'] for r in rows('Spell')}
items = {r['ID']: r for r in rows('Item')}
itemName = {}
itemLevel = {}
for r in rows('ItemSparse'):
    itemName[r['ID']] = r['Display_lang']
    itemLevel[r['ID']] = int(r.get('ItemLevel') or 0)
effects = collections.defaultdict(list)
madeBy = collections.defaultdict(set)          # item -> spells that create it
for r in rows('SpellEffect'):
    effects[r['SpellID']].append(r)
    if r['Effect'] == '24' and r['EffectItemType'] != '0':
        madeBy[r['EffectItemType']].add(r['SpellID'])
for s in effects: effects[s].sort(key=lambda e: int(e['EffectIndex']))
duration = {r['ID']: int(r['Duration']) for r in rows('SpellDuration')}
spellDuration = {r['SpellID']: duration.get(r['DurationIndex'], 0) for r in rows('SpellMisc') if r['DifficultyID'] == '0'}
spellCategory = {r['SpellID']: r['Category'] for r in rows('SpellCategories') if r['DifficultyID'] == '0'}
classSet = {r['SpellID']: r['SpellClassSet'] for r in rows('SpellClassOptions')}
auraOptions = {r['SpellID']: r['CumulativeAura'] for r in rows('SpellAuraOptions') if r['DifficultyID'] == '0'}
labels = collections.defaultdict(set)
for r in rows('SpellLabel'): labels[r['SpellID']].add(r['LabelID'])
equipped = {r['SpellID']: r for r in rows('SpellEquippedItems')}
enchants = {r['ID']: r for r in rows('SpellItemEnchantment')}
effectItems = collections.defaultdict(set)
for r in rows('ItemXItemEffect'): effectItems[r['ItemEffectID']].add(r['ItemID'])
uses = collections.defaultdict(list)           # item -> its on-use effects
for r in rows('ItemEffect'):
    if r['TriggerType'] == '0':
        for item in effectItems.get(r['ID'], ()):
            uses[item].append(r)

forever, sod = set(), set()
for r in tsv(os.path.join(HERE, 'data', 'forever_recipes.tsv')):
    (sod if r['listed'] == 'SEASON OF DISCOVERY' else forever).add(r['productID'])

# --- one item --------------------------------------------------------------
def walk(spell, value=None, depth=0, seen=None):
    """The spells an item's use reaches: (spell, value handed down by aura
    227 or None). Follows triggered spells (effect 64) and periodic or valued
    triggers (auras 23, 227), not procs (42: they hit someone else)."""
    seen = seen if seen is not None else set()
    if spell in seen or depth > 3 or spell == '0': return []
    seen.add(spell)
    out = [(spell, value)]
    for e in effects.get(spell, []):
        t = e['EffectTriggerSpell']
        if t == '0': continue
        if e['Effect'] == '64' or (e['Effect'] == '6' and e['EffectAura'] in ('23', '227')):
            v = int(float(e['EffectBasePointsF'])) if e['EffectAura'] == '227' else None
            out += walk(t, v, depth + 1, seen)
    return out

def aura_stats(spell, value):
    st = {}
    for e in effects.get(spell, []):
        if e['Effect'] not in ('6', '35', '65'): continue
        amount = int(float(e['EffectBasePointsF']))
        if value is not None: amount = value
        if amount <= 0 and e['EffectAura'] not in OWN: continue    # a malus or a placeholder (zone-only parts)
        for k, v in stats_of(e['EffectAura'], e['EffectMiscValue_0'], amount, spell):
            st[k] = max(st.get(k, 0), v)
    return st

def buff_spells(use_spell, lasting):
    """(spell, stats) of the auras an item leaves: those lasting `lasting` ms
    or longer (or forever), eating and drinking aside."""
    out = []
    for s, v in walk(use_spell):
        d = spellDuration.get(s, 0)
        if not (d == -1 or d >= lasting): continue
        es = effects.get(s, [])
        if not any(e['Effect'] in ('6', '35', '65') and e['EffectAura'] not in ('84',) for e in es): continue
        if any(e['EffectAura'] == '84' for e in es): continue   # eating
        st = aura_stats(s, v)
        if st: out.append((s, st))
    return out

def category(use):
    c = use['SpellCategoryID']
    if c == '0': c = spellCategory.get(use['SpellID'], '0')
    return c

def weapon_use(use_spell):
    for s, _ in walk(use_spell):
        for e in effects.get(s, []):
            if e['Effect'] in ('54', '360') and e['EffectMiscValue_0'] != '0':
                eq = equipped.get(s)
                if eq and eq['EquippedItemClass'] != '2': return None
                sub = int(eq['EquippedItemSubclass']) if eq else 0
                inv = int(eq['EquippedItemInvTypes']) if eq else 0
                if sub == FISHING_POLE: return None
                both = (sub == 0 and (inv == 0 or inv & OFF_HAND_SLOTS)) or bool(sub & ONE_HAND)
                return {'enchant': int(e['EffectMiscValue_0']), 'hands': 'both' if both else 'main', 'mask': sub}
    return None

def enchant_strength(enchant):
    """An enchant's main stat and amount, for its family and rank: a
    damage bonus (type 2), a stat (5), or what its equip spell gives (3)."""
    r = enchants.get(str(enchant))
    if not r: return ('?', 0)
    t, pts, arg = r['Effect_0'], int(r['EffectPointsMin_0']), r['EffectArg_0']
    if t == '2': return ('damage', pts)
    if t == '5': return ('stat%s' % arg, pts)
    if t == '3':
        st = aura_stats(arg, None)
        if st:
            k = next(iter(st))
            return (k, st[k])
    if t == '1':   # a poison's proc: by its enchant's name without the rank ("Deadly Poison III")
        return ('proc:' + re.sub(r' [IVX]+$', '', r['Name_lang']), pts)
    return ('type%s' % t, pts)

def effect_signature(use_spell):
    """A potion without a buff, by what it does: (kinds, strength)."""
    kinds, total = [], 0
    for s, _ in walk(use_spell):
        for e in effects.get(s, []):
            bp = int(float(e['EffectBasePointsF']))
            k = {'10': 'heal', '136': 'heal%', '137': 'mana%'}.get(e['Effect'])
            if e['Effect'] == '30': k = {'0': 'mana', '1': 'rage'}.get(e['EffectMiscValue_0'], 'power')
            if e['Effect'] == '6' and e['EffectAura'] == '8':
                k = 'hot'; bp = bp * max(1, spellDuration.get(s, 0) // 1000)
            if e['Effect'] == '38': k = 'dispel'
            if e['Effect'] == '3': k = 'dummy'
            if k:
                kinds.append(k); total += max(bp, 0)
    return tuple(sorted(set(kinds))), total

def text(spell): return spellText.get(spell, '')

rules = {}
for r in tsv(os.path.join(HERE, 'data', 'consumables_rules.tsv')):
    if itemName.get(r['item']) != r['name']: sys.exit('gen_consumables: item %s is %r, not %r' % (r['item'], itemName.get(r['item']), r['name']))
    rules[int(r['item'])] = r['rule']

entries = {}
skipped = collections.Counter()
for item, us in uses.items():
    it = items.get(item)
    name = itemName.get(item, '')
    if not it or not name or JUNK.search(name): continue
    n = int(item)
    if n in OTHER_VERSIONS and item not in forever: skipped['other versions'] += 1; continue
    cls, sub = it['ClassID'], it['SubclassID']
    use = us[0]
    spell = use['SpellID']
    cat = category(use)
    if cls not in ('0', '12') and cat not in ('1153', '4'): continue
    quest = cls == '12'    # quest items: only the jujus and the like (a lasting buff), no quest potions

    e = {}
    wp = weapon_use(spell)
    reach = walk(spell)
    sig = None
    if wp:
        kind = 'weapon'
        e['weapon'] = wp
        k, v = enchant_strength(wp['enchant'])
        sig, strength = ('weapon', k, wp['mask'], wp['hands']), v
    else:
        lasting = 1 if (cat == '4' or (cls == '0' and sub == '1')) else 60000
        bs = buff_spells(spell, lasting)
        if any(e2['EffectAura'] == '69' for s, _ in reach for e2 in effects.get(s, []) if e2['Effect'] == '6') and bs:
            kind = 'protection'
        elif cls == '0' and sub == '3':
            kind = 'flask'
        elif cls == '0' and sub == '7' or (cat == '150' and any(e2['EffectAura'] == '8' for s, _ in reach for e2 in effects.get(s, []))):
            kind = 'bandage'
        elif cat == '1153':
            made = {classSet.get(s) for s in madeBy.get(item, ())}
            heals = any(e2['Effect'] == '10' for s, _ in reach for e2 in effects.get(s, []))
            mana = any(e2['Effect'] == '30' and e2['EffectMiscValue_0'] == '0' for s, _ in reach for e2 in effects.get(s, []))
            if '5' in made: kind = 'healthstone'
            elif '3' in made: kind = 'managem'
            elif mana and not heals: kind = 'rune'
            else: kind = 'potion'
        elif any('Zanza potion' in text(s) for s, _ in reach):
            kind = 'zanza'
        elif cat == '4' or (cls == '0' and sub == '1'):
            kind = 'potion'
        elif cat == '103':
            kind = 'buff'
        elif cls == '0' and sub == '5':
            kind = 'food' if any(WELL_FED_LABEL in labels.get(s, ()) for s, _ in bs) else 'buff'
        elif cat == ELIXIR_CATEGORY and sub == '4':
            kind = 'scroll'       # the Endless scrolls share the elixirs' cooldown
        elif cat == ELIXIR_CATEGORY:
            kind = 'elixir'
        elif cls == '0' and sub == '4':
            kind = 'scroll'
        else:
            kind = 'buff'
        if kind in ('potion', 'healthstone', 'managem', 'rune', 'bandage') and not bs:
            kinds, total = effect_signature(spell)
            if not kinds or kinds == ('dummy',): skipped['no effect'] += 1; continue
            if quest: skipped['quest item'] += 1; continue
            sig, strength = (kind, 'effects', kinds, COOLDOWN.get(cat)), total
        else:
            if not bs: skipped['no buff (%s)' % kind] += 1; continue
            if kind in ('buff', 'scroll') and rules.get(n) != 'proc' and not any(known(k) for _, st in bs for k in st):
                skipped['no stat (%s)' % kind] += 1; continue
            if quest and kind != 'buff': skipped['quest item'] += 1; continue
            e['buffs'] = [int(s) for s, _ in bs]
            st = {}
            for _, s2 in bs:
                for k, v in s2.items(): st[k] = max(st.get(k, 0), v)
            e['stats'] = st
            stacks = max(int(auraOptions.get(s, '0') or 0) for s, _ in bs)
            if stacks > 1: e['stacks'] = stacks     # the Endless items: "stacks up to N times"
            sig = (kind, 'stats', tuple(sorted(st)), COOLDOWN.get(cat), stacks)
            strength = max(st.values())
        if kind == 'protection':
            sch = sorted({k.split('.', 1)[1] if '.' in k else 'all' for k in e['stats'] if k.startswith('absorb')})
            e['school'] = sch[0] if len(sch) == 1 else 'all'
        if kind == 'flask' or any('effect of one flask' in text(s) for s in map(str, e.get('buffs', []))):
            e['group'] = 'flask'
        elif kind == 'food':
            e['group'] = 'wellfed'
        elif kind == 'zanza':
            e['group'] = 'zanza'
        elif cat == '103':
            e['group'] = 'blasted'
        elif rules.get(n) == 'alcohol':
            e['group'] = 'alcohol'
    e['kind'] = kind
    if COOLDOWN.get(cat): e['cd'] = COOLDOWN[cat]
    e['_sig'] = sig
    e['_strength'] = (strength, itemLevel.get(item, 0))
    e['_name'] = name
    entries[n] = e

# --- families: rank chains, best first --------------------------------------
families = collections.defaultdict(list)
for n, e in entries.items():
    families[e['_sig']].append(n)
# Ranks of one thing: potions, stones, bandages, protection potions,
# weapon enchants, elixirs, scrolls and foods of the same stats. Not the
# flasks, Zanza and other buffs: different items, not ranks of one.
RANKED = {'potion', 'protection', 'healthstone', 'managem', 'rune', 'bandage', 'weapon', 'elixir', 'scroll', 'food'}
chains = []
for sig, members in sorted(families.items(), key=lambda kv: min(kv[1])):
    if len(members) < 2 or sig[0] not in RANKED: continue
    members.sort(key=lambda n: (-entries[n]['_strength'][0], -entries[n]['_strength'][1], n))
    chains.append(members)
    # rank: 1 the best; copies of one strength (the same item under two IDs,
    # a battleground's bandage) share theirs. A family whose ranks all give
    # the same (poisons: the same proc chance) goes by item level instead.
    by_level = len({entries[n]['_strength'][0] for n in members}) == 1
    tier, last = 0, None
    for n in members:
        key = entries[n]['_strength'] if by_level else entries[n]['_strength'][0]
        if key != last: tier += 1; last = key
        entries[n]['chain'] = len(chains)
        entries[n]['rank'] = tier

# --- buffs: every item's, and the class buffs that cover ---------------------
buffs, variable = {}, set()
for n, e in entries.items():
    for s in e.get('buffs', []):
        st = aura_stats(str(s), None)
        valued = [v for sp, v in walk(next(u['SpellID'] for u in uses[str(n)])) if sp == str(s) and v is not None]
        if valued:
            variable.add(s)
            st = dict(e['stats']) if len(e['buffs']) == 1 else st
            old = buffs.get(s)
            buffs[s] = {k: min(v, old.get(k, v)) for k, v in st.items()} if old else st
        else:
            buffs[s] = st
# the Well Fed spells' own entries hold the least a food of theirs gives;
# the other Well Fed spells (label 4697) join the group
groups = {}
for n, e in entries.items():
    if e.get('group'):
        for s in e.get('buffs', []): groups[s] = e['group']
for s, ls in labels.items():
    if WELL_FED_LABEL in ls: groups.setdefault(int(s), 'wellfed')

# Where a buff comes from, when that decides what it stacks with.
source = {s: {'wellfed': 'food', 'alcohol': 'alcohol'}[g] for s, g in groups.items() if g in ('wellfed', 'alcohol')}
for n, e in entries.items():
    if e['kind'] == 'scroll':
        for s in e.get('buffs', []): source.setdefault(s, 'scroll')
for n, e in entries.items():
    for s in e.get('buffs', []):
        if source.get(s) == 'scroll' and e['kind'] != 'scroll': sys.exit('gen_consumables: buff %d is a scroll\'s and item %d\'s (%s)' % (s, n, e['_name']))
item_buffs = set(buffs)

cover = 0
for r in tsv(os.path.join(HERE, 'data', 'consumables_cover.tsv')):
    want = CLASS_SET[r['class']]
    found = 0
    for s, nm in spellName.items():
        if nm != r['name'] or classSet.get(s) != want: continue
        st = aura_stats(s, None)
        st = {k: v for k, v in st.items() if not k.startswith('spell:')}
        if not st: continue
        buffs.setdefault(int(s), st); found += 1
        if int(s) not in item_buffs: source[int(s)] = 'class'
    if not found: sys.exit('gen_consumables: no spell for the cover buff %r' % r['name'])
    cover += found

# --- the file -----------------------------------------------------------------
def lua_str(s): return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'
def lua_key(k): return k if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', k) else '[' + lua_str(k) + ']'
def lua_stats(st): return '{ ' + ', '.join('%s = %d' % (lua_key(k), v) for k, v in sorted(st.items())) + ' }'
def lua_entry(e):
    parts = ['kind = %s' % lua_str(e['kind'])]
    if 'buffs' in e: parts.append('buffs = { %s }' % ', '.join(map(str, e['buffs'])))
    if 'stats' in e: parts.append('stats = %s' % lua_stats(e['stats']))
    if 'group' in e: parts.append('group = %s' % lua_str(e['group']))
    if 'cd' in e: parts.append('cd = %s' % lua_str(e['cd']))
    if 'chain' in e: parts.append('chain = %d, rank = %d' % (e['chain'], e['rank']))
    if 'stacks' in e: parts.append('stacks = %d' % e['stacks'])
    if 'school' in e: parts.append('school = %s' % lua_str(e['school']))
    if 'weapon' in e:
        w = e['weapon']
        parts.append('weapon = { enchant = %d, hands = %s, mask = %d }' % (w['enchant'], lua_str(w['hands']), w['mask']))
    return '{ ' + ', '.join(parts) + ' }'

out = []
w = out.append
w('-- Data/Consumables.wowlua (generated by tools/gen_consumables.py: do not edit)')
w("-- Forever's consumables for the Consumes bar: kind, buff spells and their stats, exclusive groups,")
w('-- shared cooldowns, rank chains; the stats of the class buffs that count as cover.')
w("--   Forever's client tables (DB2), build %s (wago.tools); class buffs: tools/data/consumables_cover.tsv" % BUILD)
w('--   rebuild: sh tools/update_consumables.sh')
w('--   items[itemID] = { kind, buffs = { spellID }, stats = { [stat] = amount }, group, cd, chain, rank (1 best;')
w('--     copies share one), stacks (an aura that stacks up to N times), school (protection potions),')
w('--     weapon = { enchant (GetWeaponEnchantInfo\'s ID), hands ("both" or "main"), mask (weapon subclasses; 0 any) } }')
w('--   buffs[spellID] = { [stat] = amount }; variable[spellID]: its amount is the food\'s (buffs: the least)')
w('--   source[spellID] = food, alcohol, scroll or class: what the buff stacks with goes by it (others: none)')
w('--   groups[spellID] = group of the buff; chains[n] = { itemID, ... } best first; warn[kind] = seconds')
w('--   stats: str agi sta int spi (29), pct.* (80), tpct.* (137), health, mana, armor, res.<school>, sp,')
w('--   sp.<school>, heal, mp5, hp5, ap, rap, crit, spellcrit, hit, spellhit, defense, absorb.<school>, ...;')
w('--   a<aura>:<misc> for the others, spell:<id> for a spell\'s own dummy or proc (covers nothing else)')
w('')
w('export type ConsumableStats = { [string]: number }')
w('export type ConsumableWeapon = { enchant: number, hands: string, mask: number }')
w('export type ConsumableItem = {')
w('    kind: string,')
w('    buffs?: number[],')
w('    stats?: ConsumableStats,')
w('    group?: string,')
w('    cd?: string,')
w('    chain?: number,')
w('    rank?: number,')
w('    stacks?: number,')
w('    school?: string,')
w('    weapon?: ConsumableWeapon,')
w('}')
w('export type ConsumablesData = {')
w('    items: { [number]: ConsumableItem },')
w('    buffs: { [number]: ConsumableStats },')
w('    variable: { [number]: boolean },')
w('    groups: { [number]: string },')
w('    source: { [number]: string },')
w('    chains: number[][],')
w('    warn: { [string]: number },')
w('}')
w('')
w('export local consumables: ConsumablesData = {')
w('    items = {')
for n in sorted(entries):
    w('        [%d] = %s,' % (n, lua_entry(entries[n])))
w('    },')
w('    buffs = {')
for s in sorted(buffs):
    w('        [%d] = %s,' % (s, lua_stats(buffs[s])))
w('    },')
w('    variable = {')
for s in sorted(variable): w('        [%d] = true,' % s)
w('    },')
w('    groups = {')
for s in sorted(groups): w('        [%d] = %s,' % (s, lua_str(groups[s])))
w('    },')
w('    source = {')
for s in sorted(source): w('        [%d] = %s,' % (s, lua_str(source[s])))
w('    },')
w('    chains = {')
for c in chains: w('        { %s },' % ', '.join(map(str, c)))
w('    },')
w('    warn = { %s },' % ', '.join('%s = %d' % (k, v) for k, v in WARN.items()))
w('}')
open(OUT, 'w', encoding='utf-8').write('\n'.join(out) + '\n')

kinds = collections.Counter(e['kind'] for e in entries.values())
print('wrote %s: %d items %s; %d buffs (%d class buffs as cover), %d variable, %d chains; left out %s'
      % (OUT, len(entries), dict(sorted(kinds.items())), len(buffs), cover, len(variable), len(chains), dict(skipped)))
if os.environ.get('CONSUMABLES_LIST'):
    for n in sorted(entries, key=lambda n: (entries[n]['kind'], n)):
        e = entries[n]
        print('%-11s %6d %-40s %s %s %s %s/%s' % (e['kind'], n, e['_name'][:40], e.get('stats', ''), e.get('group', ''), e.get('cd', ''), e.get('chain', ''), e.get('rank', '')))
    for c in chains: print('chain', [entries[n]['_name'] for n in c])
