# tools/gen_loot.py
# What drops where, for SuuUI's loot browser (the instance book, asked
# 2026-12-12, picked 2026-12-13): every dungeon and raid of WoW Forever, its
# bosses in kill order with their loot and its trash, what the professions
# make (and the materials each takes), what factions and PvP ranks sell, and
# the item sets. Into
# src/Data/LootTables.wowlua (built on first use: tools/lazy_data.py).
#
# Sources (SuuUI's own: no drop chances, no other addon's tables):
#   * Forever's client tables (DB2) from wago.tools, with the build's hotfixes
#     (`useHotfixes=1`: Forever's own items are only there): ItemSparse, Item,
#     ItemSet, Faction, Toy
#   * QuestieDB's Forever data (github.com/Questie/QuestieDB, no license
#     stated): who drops and sells each item, NPCs' zones, what its in-game
#     traces saw (tools/extract_questie.lua)
#   * tools/data/loot_instances.tsv: the instances and their bosses, kept by
#     hand (seeded from the client's DungeonEncounter table); only those in the
#     game now (its `live` column)
#   * tools/data/loot_manual_drops.tsv: loot QuestieDB doesn't have yet, placed
#     by hand (Hyjal Summit's, Barrow Deeps' and Onyxia's: from the raid
#     guides on method.gg, wowtbc.gg (and for Onyxia gamingcy.com and
#     timesaver.gg), warcraft.wiki.gg's item and boss pages and the client's
#     item tables; facts only). Every item must be in the client's ItemSparse
#     under the name the row gives (checked here). A hand-placed item is
#     placed: the rules below (notable, world drops, trash) don't take it off
#     its boss or the trash; its `confirm` goes to the boss's (the trash's:
#     the instance's). A boss with loot placed by hand lists only that, not
#     QuestieDB's drops of its creatures (Onyxia's there are the classic
#     game's: Forever's Onyxia drops other loot)
#   * tools/data/forever_recipes.json: the professions' recipes
#     (tools/gen_recipes.py)
#
#   sh tools/fetch_loot_sources.sh <dir>     (fetches and extracts all of it)
#   python3 -I tools/gen_loot.py <dir> src/Data/LootTables.wowlua
#
# Which items a boss or the trash lists ("notable"): a quest starter; a
# recipe; a mount, pet or toy; anything equippable of uncommon quality or
# better; anything else of rare quality or better that isn't a quest item;
# any epic (raid tokens are quest items); gear the client tables lack (many
# classic items: no quality there, the game tells it at run time). Quest items
# and everyday goods stay out. A world drop is no instance's: dropped by more
# than WORLD NPCs outside the instance (as tools/gen_collection_sources.py
# counts them), or, in a classic instance, the classic game's uncommon
# bind-on-equip weapons and armour (worldGreen: the random greens; QuestieDB
# records them from a boss or two, the game drops them anywhere of their level;
# the classic dungeons' own loot is rare or bind on pickup; 70 such greens sat
# on classic bosses, 18 in Wailing Caverns). Trash: the notable drops of the
# instance's other NPCs (its zones' NPCs), and what at least TRASH_MIN of them
# drop that a boss drops too (the trash's loot that QuestieDB also records
# from a boss; a boss's helpers, as Ruuzlu, count with them). Shared: what
# more than half of its bosses drop (at least SHARED_MIN of them: Forever's
# patterns and plans for a level band), listed once instead of on each boss.
#
# Season of Discovery: QuestieDB's generated Forever base
# (src/corrections/Forever/generated) lists the client's items and NPCs, and
# the client carries Season of Discovery's (items 200000-239999: plans on
# Drakkisath, Gandling, Rivendare, Onyxia, its cards, its PvP and faction
# gear), which Forever doesn't have. Forever's own items are 240000 and up, the
# classic game's below 30000. An item in SOD_ITEMS counts only as QuestieDB's
# in-game traces (src/corrections/Forever/traces) saw it: its drops only from
# the NPCs and objects they saw drop it, its vendors and other sources only if
# they saw the item at all.
import collections, csv, json, os, re, subprocess, sys

DIR, OUT = sys.argv[1:3]
HERE = os.path.dirname(os.path.abspath(__file__))
INSTANCES = os.path.join(HERE, 'data', 'loot_instances.tsv')
MANUAL = os.path.join(HERE, 'data', 'loot_manual_drops.tsv')
RECIPES = os.path.join(HERE, 'data', 'forever_recipes.json')
LEVELS = os.path.join(HERE, '..', 'src', 'Data', 'InstanceLevels.wowlua')
HOT = os.path.join(DIR, 'wago-hotfix')
SOURCES = dict(l.rstrip('\n').split('\t', 1) for l in open(os.path.join(DIR, 'SOURCES')))

WORLD = 12
# an item at least this many of an instance's other NPCs drop is the trash's,
# not its bosses' (2 would take bosses' own loot that two trash mobs also
# drop: The Vault's and The Seven's Deathdealer Breastplate and Hammer of
# Grace in Blackrock Depths; 4 would leave trash items on bosses: Excavation
# Site's Thicket Bindings, Zul'Farrak's Brainlash and Bloodletter Scalpel)
TRASH_MIN = 3
# Season of Discovery's item IDs (see above)
SOD_ITEMS = range(200000, 240000)
# an item more than half of an instance's bosses drop, at least this many:
# the instance's `shared` list
SHARED_MIN = 3
# Item classes (Item.ClassID) and subclasses
RECIPE, QUEST, MISC = 9, 12, 15
PET, MOUNT = 2, 5
QUALITY_UNCOMMON, QUALITY_RARE, QUALITY_EPIC = 2, 3, 4
WEAPON, ARMOR = 2, 4
BIND_ON_EQUIP = 2


def rows(path):
    return csv.DictReader(open(path, encoding='utf-8'))


def tsv(name):
    return csv.DictReader(open(os.path.join(DIR, name), encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE)


def ids(s):
    return [x for x in (s or '').split(',') if x]


def num(s):
    try:
        return int(s)
    except (TypeError, ValueError):
        return 0


# --- the client's items
sparse = {r['ID']: r for r in rows(os.path.join(HOT, 'ItemSparse.csv'))}
itemClass = {r['ID']: r for r in rows(os.path.join(HOT, 'Item.csv'))}
toys = {r['ItemID'] for r in rows(os.path.join(DIR, 'wago', 'Toy.csv'))}

# --- QuestieDB
qitems = {r['id']: r for r in tsv('questie_items.tsv')}
qnpcs = {r['id']: r for r in tsv('questie_npcs.tsv')}
traced = {r['id']: r for r in tsv('questie_item_traces.tsv')}
area = {r['ID']: r['AreaName_lang'] for r in rows(os.path.join(DIR, 'wago', 'AreaTable.csv'))}
ZONE_FIXES = {'1585': 'Blackrock Depths'}


def zone(z):
    if not z or z == '0':
        return ''
    if not z.isdigit():
        return z.replace('_', ' ').title()
    return area.get(z) or ZONE_FIXES.get(z) or ''


droppers = collections.defaultdict(set)  # item -> NPCs that drop it
drops = collections.defaultdict(set)  # NPC -> items it drops
objectDrops = collections.defaultdict(set)  # object -> items in it
sodLeftOut = set()  # Season of Discovery's items left out (no trace of them)


def sod(i):
    return num(i) in SOD_ITEMS


for i, r in qitems.items():
    seen = traced.get(i) or {}
    for n in ids(r['npcDrops']):
        if sod(i) and n not in ids(seen.get('npcDrops')):
            sodLeftOut.add(i)
            continue
        droppers[i].add(n)
        drops[n].add(i)
    for o in ids(r['objectDrops']):
        if sod(i) and o not in ids(seen.get('objectDrops')):
            sodLeftOut.add(i)
            continue
        objectDrops[o].add(i)


def itemName(i):
    s = sparse.get(i)
    if s and s['Display_lang']:
        return s['Display_lang']
    q = qitems.get(i)
    return q['name'] if q else ''


def quality(i):
    s = sparse.get(i)
    return num(s['OverallQualityID']) if s else None


def klass(i):
    c = itemClass.get(i)
    if c:
        return num(c['ClassID']), num(c['SubclassID'])
    q = qitems.get(i)
    if q and q['class']:
        return num(q['class']), num(q['subClass'])
    return None, None


def levels(i):
    """The item level and the level it asks: the client's, else QuestieDB's."""
    s = sparse.get(i)
    if s:
        return num(s['ItemLevel']), num(s['RequiredLevel'])
    q = qitems.get(i) or {}
    return num(q.get('itemLevel')), num(q.get('requiredLevel'))


def inventoryType(i):
    s = sparse.get(i)
    if s:
        return num(s['InventoryType'])
    c = itemClass.get(i)
    return num(c['InventoryType']) if c else 0


def worldGreen(i):
    """The classic game's uncommon bind-on-equip weapons and armour (the
    random world drops)."""
    s = sparse.get(i)
    return bool(s) and num(i) < SOD_ITEMS.start and quality(i) == QUALITY_UNCOMMON \
        and num(s['Bonding']) == BIND_ON_EQUIP and inventoryType(i) != 0 and klass(i)[0] in (WEAPON, ARMOR)


def startsQuest(i):
    s = sparse.get(i)
    return bool((s and num(s['StartQuestID'])) or (qitems.get(i) or {}).get('startQuest'))


def notable(i):
    """Whether an item belongs on a boss's or the trash's list (the header)."""
    if not itemName(i):
        return False
    q = quality(i)
    c, sub = klass(i)
    if startsQuest(i):
        return True
    if c == RECIPE or (c == MISC and sub in (PET, MOUNT)) or i in toys:
        return True
    if q is None:
        # (an item the client tables lack, as many classic items: its
        # quality comes from the game at run time; gear only)
        return inventoryType(i) != 0
    if q >= QUALITY_EPIC:
        return True
    if inventoryType(i) != 0 and q >= QUALITY_UNCOMMON:
        return True
    return q >= QUALITY_RARE and c != QUEST


# --- the instances (tools/data/loot_instances.tsv)
unknownNpcs = {}  # instance -> its bosses' NPCs QuestieDB doesn't have (no loot known)
levelNames = set(re.findall(r'^\s+\["(.+?)"\] = \{', open(LEVELS, encoding='utf-8').read(), re.M))
instances = []
notLive = set()  # instances not in the game yet (live: no): left out
for line in open(INSTANCES, encoding='utf-8'):
    if line.startswith('#') or not line.strip():
        continue
    f = line.rstrip('\n').split('\t')
    f += [''] * (9 - len(f))
    if f[0] == 'instance':
        _, key, name, kind, era, live, mp, zones, confirm = f[:9]
        if kind not in ('dungeon', 'raid') or era not in ('classic', 'forever') or live not in ('yes', 'no'):
            raise SystemExit('gen_loot: %s: kind %r, era %r, live %r' % (key, kind, era, live))
        if live == 'no':
            notLive.add(key)
            continue
        if name not in levelNames:
            print('gen_loot: %s (%s) has no levels in Data/InstanceLevels' % (key, name))
        # (era: only for the world-drop rule below; not in the data)
        instances.append({'key': key, 'name': name, 'kind': kind, 'old': era == 'classic', 'map': int(mp),
                          'zones': set(ids(zones)), 'confirm': confirm, 'bosses': []})
    elif f[0] == 'boss':
        _, key, enc, name, npcs, objects, wing, confirm = f[:8]
        if key in notLive:
            continue
        inst = instances[-1] if instances else None
        if not inst or inst['key'] != key:
            raise SystemExit('gen_loot: boss %s outside its instance %s' % (name, key))
        # (`+id`: a helper, fought with the boss outside the encounter)
        helpers = [n[1:] for n in ids(npcs) if n.startswith('+')]
        npcs = ','.join(n.lstrip('+') for n in ids(npcs))
        missing = [n for n in ids(npcs) if n not in qnpcs]
        if missing:
            unknownNpcs[key] = unknownNpcs.get(key, 0) + len(missing)
        inst['bosses'].append({'name': name, 'encounter': num(enc) or None, 'npcs': ids(npcs), 'helpers': helpers,
                               'objects': ids(objects), 'wing': wing, 'confirm': confirm})
    else:
        raise SystemExit('gen_loot: a row neither instance nor boss: %r' % line)

if notLive:
    print('gen_loot: not in the game yet, left out:', ', '.join(sorted(notLive)))
for key, n in unknownNpcs.items():
    print('gen_loot: %s: %d boss NPCs not in QuestieDB (no drops of theirs known there)' % (key, n))

# --- loot placed by hand (tools/data/loot_manual_drops.tsv)
placed = set()  # every item placed by hand
byKey = {inst['key']: inst for inst in instances}
for inst in instances:
    inst['manualTrash'] = set()
    inst['trashConfirm'] = []
    for b in inst['bosses']:
        b['manual'] = set()
        b['itemConfirm'] = []
for line in open(MANUAL, encoding='utf-8'):
    if line.startswith('#') or not line.strip():
        continue
    f = line.rstrip('\n').split('\t')
    f += [''] * (6 - len(f))
    key, boss, item, name, _sources, confirm = f[:6]
    if key in notLive:
        continue
    inst = byKey.get(key)
    if not inst:
        raise SystemExit('gen_loot: loot_manual_drops: no instance %r' % key)
    if item not in sparse or itemName(item) != name:
        raise SystemExit('gen_loot: loot_manual_drops: item %s is %r in the client, not %r' % (
            item, itemName(item) if item in sparse else None, name))
    if boss == 'trash':
        target, notes = inst['manualTrash'], inst['trashConfirm']
    else:
        found = [b for b in inst['bosses'] if b['encounter'] == num(boss)]
        if len(found) != 1:
            raise SystemExit('gen_loot: loot_manual_drops: %s has no boss with encounter %r' % (key, boss))
        target, notes = found[0]['manual'], found[0]['itemConfirm']
    if item in target:
        raise SystemExit('gen_loot: loot_manual_drops: %s %s twice on %s' % (key, item, boss))
    target.add(item)
    placed.add(item)
    if confirm:
        notes.append((confirm, name))


def withNotes(confirm, notes):
    # the hand-placed items' notes after the row's own, the items with the
    # same note together: "A, B: only wowtbc.gg lists it"
    grouped = collections.OrderedDict()
    for note, name in notes:
        grouped.setdefault(note, []).append(name)
    parts = [confirm] if confirm else []
    parts += ['%s: %s' % (', '.join(names), note) for note, names in grouped.items()]
    return '; '.join(parts)


for inst in instances:
    inst['confirm'] = withNotes(inst['confirm'], inst['trashConfirm'])
    for b in inst['bosses']:
        b['confirm'] = withNotes(b['confirm'], b['itemConfirm'])

used = set()  # every item named anywhere below
for inst in instances:
    zs = inst['zones']
    own = set()  # the instance's NPCs: its zones', its bosses'
    for n, r in qnpcs.items():
        if r['zoneID'] in zs or zs & set(ids(r['spawnZones'])):
            own.add(n)
    bossNpcs = set()
    for b in inst['bosses']:
        bossNpcs |= set(b['npcs'])
    own |= bossNpcs

    def local(i):
        # (not a world drop: few droppers outside the instance, not a random
        # green in a classic instance)
        if inst['old'] and worldGreen(i):
            return False
        return len(droppers[i] - own) <= WORLD
    others = own - bossNpcs
    # (helpers drop trash loot too: they count with the other NPCs here)
    trashTest = others | {n for b in inst['bosses'] for n in b['helpers']}

    def trashToo(i):
        # (the trash's: at least TRASH_MIN of the instance's other NPCs drop it)
        return len(droppers[i] & trashTest) >= TRASH_MIN

    def ordered(items):
        # the best first: quality, item level, then name
        return sorted(items, key=lambda i: (-(quality(i) or 0), -levels(i)[0], itemName(i), int(i)))
    onBoss = set()
    for b in inst['bosses']:
        got = set()
        # (a boss with loot placed by hand lists only that: QuestieDB's drops
        # of a reworked boss's creature are the classic game's, as Onyxia's)
        for n in [] if b['manual'] else b['npcs']:
            got |= drops.get(n, set())
        for o in [] if b['manual'] else b['objects']:
            got |= objectDrops.get(o, set())
        b['items'] = [i for i in got if notable(i) and local(i) and not trashToo(i)]
        # (and what is placed by hand, whatever the rules say)
        b['items'] += [i for i in b['manual'] if i not in b['items']]
        onBoss |= set(b['items'])
        used |= set(b['items'])
    # what most of its bosses drop (Forever's patterns and plans for the
    # level band): once, not on each
    count = collections.Counter(i for b in inst['bosses'] for i in b['items'])
    looting = sum(1 for b in inst['bosses'] if b['items'])
    shared = {i for i, c in count.items() if c >= SHARED_MIN and c * 2 > looting}
    inst['shared'] = ordered(shared)
    for b in inst['bosses']:
        b['items'] = ordered(i for i in b['items'] if i not in shared)
    trash = set()
    for n in others:
        trash |= drops.get(n, set())
    inst['trash'] = ordered({i for i in trash if i not in onBoss and notable(i) and local(i)} | inst['manualTrash'])
    used |= set(inst['trash'])

# --- crafting: what each profession's listed recipes make, and from what (tools/gen_recipes.py)
recipeData = json.load(open(RECIPES, encoding='utf-8'))
madeBy = collections.OrderedDict()
for r in recipeData['recipes']:
    if r['listed'] != 'profession' or not r.get('product'):
        continue
    item = str(r['product']['itemID'])
    if not itemName(item):
        continue
    skill = r['skill']['learn']
    # a recipe from an item: the skill the item asks (the client's), as
    # tools/gen_recipe_sources.py takes it
    for s in r['sources']:
        if s['type'] == 'item':
            rank = num((sparse.get(str(s['itemID'])) or {}).get('RequiredSkillRank'))
            if rank > skill:
                skill = rank
    p = madeBy.setdefault(r['profession'], {'skillLine': r['skillLine'], 'items': {}, 'materials': {}})
    old = p['items'].get(item)
    p['items'][item] = skill if old is None else min(old, skill)
    # its materials: the lowest-skill recipe's in this profession (an item
    # two recipes make: the first by skill, then by recipe ID)
    rank = (skill, r['recipeID'])
    best = p['materials'].get(item)
    if best is None or rank < best[0]:
        p['materials'][item] = (rank, [(str(g['itemID']), g['count']) for g in r.get('reagents') or []])


def packMaterials(mats):
    # "itemID:count,itemID:count"
    return ','.join('%s:%d' % (i, n) for i, n in mats)


crafting = []
for name in sorted(madeBy):
    p = madeBy[name]
    items = sorted(p['items'], key=lambda i: (p['items'][i], itemName(i), int(i)))
    mats = [p['materials'][i][1] for i in items]
    crafting.append({'name': name, 'skillLine': p['skillLine'], 'items': items, 'skill': [p['items'][i] for i in items],
                     'materials': [packMaterials(m) for m in mats]})
    used |= set(items)
    # (the materials' names and qualities: in the items table too)
    used |= {i for m in mats for i, _ in m}
craftedBy = {}
for p in crafting:
    for i in p['items']:
        craftedBy.setdefault(i, p['name'])

# --- factions: items that ask a standing, with a vendor or a source in QuestieDB
factionName = {r['ID']: r['Name_lang'] for r in rows(os.path.join(HOT, 'Faction.csv'))}
npcsUsed = {}


def npcRef(n):
    r = qnpcs.get(n)
    if not r or not r['name']:
        return None
    if n not in npcsUsed:
        npcsUsed[n] = '|'.join([r['name'], zone(r['zoneID']), r['friendly'] or ''])
    return int(n)


def known(i):
    if i in placed:
        return True
    if sod(i) and i not in traced:
        return False
    q = qitems.get(i)
    return bool(q and (q['vendors'] or q['npcDrops'] or q['objectDrops'] or q['questRewards'] or q['itemDrops']))


byFaction = collections.defaultdict(lambda: collections.defaultdict(list))
for i, s in sparse.items():
    f = s['MinFactionID']
    if num(f) and factionName.get(f) and known(i):
        byFaction[f][num(s['MinReputation'])].append(i)
factions = []
for f in sorted(byFaction, key=lambda f: factionName[f]):
    standings = []
    vendors = []
    for st in sorted(byFaction[f]):
        items = sorted(byFaction[f][st], key=lambda i: (-(quality(i) or 0), itemName(i), int(i)))
        standings.append({'standing': st, 'items': items})
        used |= set(items)
        for i in items:
            for v in ids(qitems[i]['vendors']):
                ref = npcRef(v)
                if ref is not None and ref not in vendors:
                    vendors.append(ref)
    factions.append({'id': int(f), 'name': factionName[f], 'standings': standings, 'vendors': sorted(vendors)})
factionOf = {}
for f in factions:
    for st in f['standings']:
        for i in st['items']:
            factionOf.setdefault(i, f['id'])

# --- PvP: items that ask a PvP rank, with a source in QuestieDB
# (the client's RequiredPVPRank: 5 is rank 1, Private or Scout, … 18 rank 14)
PVP_RANK_OFFSET = 4
byRank = collections.defaultdict(list)
for i, s in sparse.items():
    if num(s['RequiredPVPRank']) > PVP_RANK_OFFSET and known(i):
        byRank[num(s['RequiredPVPRank']) - PVP_RANK_OFFSET].append(i)
pvp = []
for rank in sorted(byRank):
    items = sorted(byRank[rank], key=lambda i: (inventoryType(i), itemName(i), int(i)))
    pvp.append({'rank': rank, 'items': items})
    used |= set(items)
pvpItems = {i for p in pvp for i in p['items']}

# --- item sets: the client's, those with a piece Forever has (a source in
# QuestieDB, or crafted), and where their pieces come from
whereFrom = collections.defaultdict(list)
for inst in instances:
    for b in inst['bosses']:
        for i in b['items']:
            whereFrom[i].append(inst['key'])
    for i in inst['shared'] + inst['trash']:
        if inst['key'] not in whereFrom[i]:
            whereFrom[i].append(inst['key'])
sets = {}
for r in rows(os.path.join(HOT, 'ItemSet.csv')):
    items = [r['ItemID_%d' % k] for k in range(17) if num(r.get('ItemID_%d' % k))]
    items = [i for i in items if itemName(i)]
    if not items or not r['Name_lang'] or not any(known(i) or i in craftedBy for i in items):
        continue
    src = []

    def add(token):
        if token not in src:
            src.append(token)
    for i in items:
        for k in whereFrom.get(i, ()):
            add(k)
        if i in craftedBy:
            add('crafting:' + craftedBy[i])
        if i in factionOf:
            add('faction:%d' % factionOf[i])
        if i in pvpItems:
            add('pvp')
    sets[int(r['ID'])] = {'name': r['Name_lang'], 'items': items, 'from': src}
    used |= set(items)


# --- the items
def itemLine(i):
    s = sparse.get(i) or {}
    c, sub = klass(i)
    classes = num(s.get('AllowableClass'))
    races = num(s.get('AllowableRace_0'))
    ilvl, req = levels(i)
    fields = [itemName(i).replace('|', '/'),
              s.get('OverallQualityID', ''),
              str(inventoryType(i) or ''),
              '' if c is None else str(c),
              '' if sub is None else str(sub),
              str(ilvl or ''),
              str(req or ''),
              '' if classes in (0, -1) else str(classes),
              '' if races in (0, -1) else str(races),
              str(num(s.get('ItemSet')) or '')]
    return '|'.join(fields)


def lua(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, str):
        return '"' + v.replace('\\', '\\\\').replace('"', '\\"') + '"'
    if isinstance(v, (list, tuple)):
        return '{ ' + ', '.join(lua(x) for x in v) + ' }'
    if isinstance(v, dict):
        return '{ ' + ', '.join(f'{k} = {lua(x)}' for k, x in v.items()) + ' }'
    return str(v)


def nums(items):
    return [int(i) for i in items]


out = []
w = out.append
w('-- Data/LootTables.wowlua (generated by tools/gen_loot.py: do not edit)')
w("-- What drops where in WoW Forever, for the loot browser: instances and their bosses, crafting,")
w('-- factions, PvP ranks, item sets. No drop chances.')
w(f"--   items, sets, factions: Forever client tables (DB2) with hotfixes, build {SOURCES['build']}, from wago.tools")
w(f"--   drops, vendors: QuestieDB Forever data, commit {SOURCES['questiedb']} (github.com/Questie/QuestieDB, no license stated)")
w('--   instances, bosses: tools/data/loot_instances.tsv (kept by hand); crafting: tools/data/forever_recipes.json')
w(f"--   fetched {SOURCES['fetched']}")
w('--   rebuild: sh tools/fetch_loot_sources.sh <dir>; python3 -I tools/gen_loot.py <dir> src/Data/LootTables.wowlua')
w('')
w('--- items[itemID]: "name|quality|inventoryType|classID|subclassID|itemLevel|requiredLevel|classMask|raceMask|setID"')
w('--- (the client\'s values; empty: unknown or none; classMask, raceMask empty: everyone). Icons come from the game.')
w('export type LootItems = { [number]: string }')
w('--- a boss in kill order: the game\'s encounter name and ID, its creatures, the wing (Data/InstanceLevels\'),')
w('--- its notable drops (the best first), and what to check in game (`confirm`); no encounter: an optional')
w('--- rare elite, after the encounters')
w('export type LootBoss = { name: string, encounter?: number, npcs: number[], wing?: string, items: number[], confirm?: string }')
w('--- an instance in the game now: key, name (Data/InstanceLevels\' entrance name), kind ("dungeon" or "raid"),')
w('--- its map ID (GetInstanceInfo), bosses, shared (what more than half of its bosses drop, listed once),')
w('--- trash (the other NPCs\' notable drops)')
w('export type LootInstance = {')
w('    key: string,')
w('    name: string,')
w('    kind: string,')
w('    map: number,')
w('    bosses: LootBoss[],')
w('    shared: number[],')
w('    trash: number[],')
w('    confirm?: string,')
w('}')
w('--- a profession: what its recipes make, by the skill they ask (skill[i] for items[i]), and what each takes')
w('--- (materials[i]: "itemID:count,itemID:count", its lowest-skill recipe\'s reagents in the profession)')
w('export type LootProfession = { name: string, skillLine: number, items: number[], skill: number[], materials?: string[] }')
w('--- a faction: its items by standing (4 Friendly … 7 Exalted), the NPCs that sell them')
w('export type LootStanding = { standing: number, items: number[] }')
w('export type LootFaction = { id: number, name: string, standings: LootStanding[], vendors: number[] }')
w('--- a PvP rank (1 Private or Scout … 14 Grand Marshal or High Warlord) and the items that ask it')
w('export type LootRank = { rank: number, items: number[] }')
w('--- an item set: its pieces and where they come from: instance keys, "crafting:<profession>",')
w('--- "faction:<factionID>", "pvp"')
w('export type LootSet = { name: string, items: number[], from: string[] }')
w('--- npc[npcID]: "Name|Zone|Faction" (the vendors; faction "A", "H", "AH" or empty)')
w('export type LootTables = {')
w('    items: LootItems,')
w('    npc: { [number]: string },')
w('    instances: LootInstance[],')
w('    crafting: LootProfession[],')
w('    factions: LootFaction[],')
w('    pvp: LootRank[],')
w('    sets: { [number]: LootSet },')
w('}')
w('')
w('export local lootTables: LootTables = {')
w('    instances = {')
for k, inst in enumerate(instances, 1):
    w(f'        [{k}] = {{')
    w(f'            key = {lua(inst["key"])}, name = {lua(inst["name"])}, kind = {lua(inst["kind"])}, '
      f'map = {inst["map"]},' + (f' confirm = {lua(inst["confirm"])},' if inst['confirm'] else ''))
    w('            bosses = {')
    for b in inst['bosses']:
        d = collections.OrderedDict()
        d['name'] = b['name']
        if b['encounter']:
            d['encounter'] = b['encounter']
        d['npcs'] = nums(b['npcs'])
        if b['wing']:
            d['wing'] = b['wing']
        d['items'] = nums(b['items'])
        if b['confirm']:
            d['confirm'] = b['confirm']
        w(f'                {lua(d)},')
    w('            },')
    w(f'            shared = {lua(nums(inst["shared"]))},')
    w(f'            trash = {lua(nums(inst["trash"]))},')
    w('        },')
w('    },')
w('    crafting = {')
for k, p in enumerate(crafting, 1):
    w(f'        [{k}] = {lua(collections.OrderedDict([("name", p["name"]), ("skillLine", p["skillLine"]), ("items", nums(p["items"])), ("skill", p["skill"]), ("materials", p["materials"])]))},')
w('    },')
w('    factions = {')
for k, f in enumerate(factions, 1):
    st = [collections.OrderedDict([('standing', s['standing']), ('items', nums(s['items']))]) for s in f['standings']]
    w(f'        [{k}] = {lua(collections.OrderedDict([("id", f["id"]), ("name", f["name"]), ("standings", st), ("vendors", f["vendors"])]))},')
w('    },')
w('    pvp = {')
for k, p in enumerate(pvp, 1):
    w(f'        [{k}] = {lua(collections.OrderedDict([("rank", p["rank"]), ("items", nums(p["items"]))]))},')
w('    },')
w('    sets = {')
for k in sorted(sets):
    s = sets[k]
    w(f'        [{k}] = {lua(collections.OrderedDict([("name", s["name"]), ("items", nums(s["items"])), ("from", s["from"])]))},')
w('    },')
w('    npc = {')
for k in sorted(npcsUsed, key=int):
    w(f'        [{k}] = {lua(npcsUsed[k])},')
w('    },')
w('    items = {')
for i in sorted(used, key=int):
    w(f'        [{i}] = {lua(itemLine(i))},')
w('    },')
w('}')
open(OUT, 'w', encoding='utf-8').write('\n'.join(out) + '\n')

# what came out
bosses = sum(len(i['bosses']) for i in instances)
withLoot = sum(1 for i in instances for b in i['bosses'] if b['items'])
print('instances', len(instances), 'bosses', bosses, 'with loot', withLoot,
      'Season of Discovery items left out (drops without a trace)', len(sodLeftOut))
for inst in instances:
    print('  %-16s %-7s %-7s bosses %2d, with loot %2d, boss items %3d, shared %2d, trash %3d' % (
        inst['key'], inst['kind'], 'classic' if inst['old'] else 'new', len(inst['bosses']),
        sum(1 for b in inst['bosses'] if b['items']), sum(len(b['items']) for b in inst['bosses']),
        len(inst['shared']), len(inst['trash'])))
print('boss items', sum(len(b['items']) for i in instances for b in i['bosses']),
      'shared', sum(len(i['shared']) for i in instances),
      'trash items', sum(len(i['trash']) for i in instances))
print('crafting', {p['name']: len(p['items']) for p in crafting})
print('factions', len(factions), 'items', sum(len(s['items']) for f in factions for s in f['standings']))
print('pvp ranks', len(pvp), 'items', len(pvpItems))
print('sets', len(sets), 'items', len(used), 'vendors', len(npcsUsed), 'lines', len(out), 'bytes', os.path.getsize(OUT))

# the table built on first use, in steps (tools/lazy_data.py)
subprocess.run([sys.executable, '-I', os.path.join(HERE, 'lazy_data.py'), OUT], check=True)
