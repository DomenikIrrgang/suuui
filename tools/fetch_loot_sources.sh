#!/bin/sh
# tools/fetch_loot_sources.sh
# Downloads and extracts what tools/gen_loot.py joins, into a folder outside
# the repo: everything tools/fetch_recipe_sources.sh fetches (the client
# tables, QuestieDB's Forever data), QuestieDB's TSV files
# (tools/extract_questie.lua), and into <dir>/wago-hotfix the client tables
# the loot browser reads with the build's hotfixes applied (wago.tools'
# useHotfixes=1: Forever's own items are only there; ItemSparse without them
# has none of Forever's dungeon loot). DungeonEncounter and Map are for
# checking tools/data/loot_instances.tsv (names, kill order, map IDs).
#   sh tools/fetch_loot_sources.sh <dir> [build]   (build: 1.60.1.71139)
#   python3 -I tools/gen_loot.py <dir> src/Data/LootTables.wowlua
set -e
cd "$(dirname "$0")/.."
DIR=${1:?usage: fetch_loot_sources.sh <dir> [build]}
BUILD=${2:-1.60.1.71139}
sh tools/fetch_recipe_sources.sh "$DIR" "$BUILD"
lua tools/extract_questie.lua "$DIR/questiedb" "$DIR"
mkdir -p "$DIR/wago-hotfix"
for t in ItemSparse Item ItemSet Faction DungeonEncounter Map; do
    curl -sfL -o "$DIR/wago-hotfix/$t.csv" "https://wago.tools/db2/$t/csv?build=$BUILD&useHotfixes=1"
done
