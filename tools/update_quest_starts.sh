#!/bin/sh
# tools/update_quest_starts.sh
# Refreshes src/Data/QuestStarts.wowlua (where quests are picked up, and the
# dungeon entrances, for the world map) and src/Data/MapPlaces.wowlua (town
# services, mailboxes, rares, treasure chests) and src/Data/Writs.wowlua (the
# quest each Craftsman's Writ starts, for item tooltips) from QuestieDB's latest Forever data:
# fetches it into a cache outside the repo, then regenerates the data file.
#   sh tools/update_quest_starts.sh
# Check the summary lines (quests, pins, maps, entrances; each faction's own) and the diff before
# committing; a new QuestieDB layout shows as errors from the generator.
set -e
cd "$(dirname "$0")/.."
# QuestieDB pull requests taken before they're merged (drop each once it is;
# none now: #135, #136 and #137's fixes are in QuestieDB's main, 2026-11-08;
# 2026-11-13: #72 no longer fits main, the other open ones change no Forever
# quest data; 2026-12-01: still none: the open Forever quest fixes (#225,
# #226, #268, #273, #278, #279) are small prerequisite, breadcrumb and
# reputation fixes still in review, they come with QuestieDB's main;
# #245-#248 change the NPC and object layout (services, events): check the
# generator once they're merged; 2026-12-12: #245-#248 closed unmerged, the
# one open Forever quest fix (#340, Magram quests for the Alliance) opened
# today)
PULLS=""
CACHE=${TMPDIR:-/tmp}/suuui-questiedb-$(date +%Y%m%d%H%M%S)
sh tools/fetch_quest_starts.sh "$CACHE" $PULLS
lua tools/gen_quest_starts.lua "$CACHE" src/Data/QuestStarts.wowlua src/Data/MapPlaces.wowlua src/Data/Writs.wowlua
