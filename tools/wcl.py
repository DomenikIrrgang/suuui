#!/usr/bin/env python3
"""Ask Warcraft Logs (API v2, GraphQL) about WoW Forever's raids: the zones
and their encounters, public kills of an encounter, and the debuffs a boss
puts on players. Standard library only.

    python3 -I tools/wcl.py zones [--match hyjal]       zones, encounters (TSV)
    python3 -I tools/wcl.py reports --encounter ID [--limit N] [--wipes]
                                                        public kills (TSV)
    python3 -I tools/wcl.py debuffs --encounter ID [--reports N] [--out F]
                                                        debuffs on players (TSV)
    python3 -I tools/wcl.py rate                        the API's points budget
    python3 -I tools/wcl.py query '{ worldData { zone(id: 3002) { name } } }'
                                                        any query, its JSON
    python3 -I tools/wcl.py --selftest                  the offline checks

The API client (free): on forever.warcraftlogs.com, signed in, your
profile's API clients page, "Create client" (any name, redirect URL
http://localhost, not public). Its ID and secret go into the environment
(WCL_CLIENT_ID, WCL_CLIENT_SECRET) or into ~/.config/warcraftlogs/credentials,
outside the repository, readable only by you:

    WCL_CLIENT_ID=...
    WCL_CLIENT_SECRET=...

    chmod 600 ~/.config/warcraftlogs/credentials

The tool refuses a credentials file others can read. The secret and the
access token are never printed, logged or written: the token lives in
memory for one run. Nothing in the repository holds either.

The sign-in is OAuth client credentials (POST <host>/oauth/token, basic auth
id:secret, grant_type=client_credentials), the queries go to
<host>/api/v2/client; the host is forever.warcraftlogs.com (--host changes
it). Only the token is asked of www.warcraftlogs.com when the host has no
token address: www's API serves retail's data, so the queries always go to
the host. A 401 before the opt-in says "the API key must be opted into the
new API rate limits": do that on forever.warcraftlogs.com/profile.
Forever's zones are asked for by ID as well (3000 dungeons, 3001 Onyxia,
3002 Hyjal Summit, 3003 Barrow Deeps; 3004 to 3006 repeat the raids without
rankings, 3500 up are the complete raids), since the site's zone list may
leave them out. Forever's raid encounter IDs are the game's (ENCOUNTER_START):
Hyjal Summit 3337 to 3349, Barrow Deeps 3483 to 3491.

Every query costs points from an hourly budget (Forever: about 1,000 per
hour, shared by all of an account's clients). The tool reads the budget
(rateLimitData, and the x-ratelimit headers where sent) and stops politely
when fewer than --reserve points are left or the API answers 429; debuffs
then writes what the finished fights gave. Kills come from the rankings
(a few points); a raid without rankings (Barrow Deeps, December 2026) needs
the zone's recent reports read, about 25 points a page of 25 (--scan-pages,
default 4). One fight's events cost a few points.

debuffs: for N public kills of the encounter (one per report), the fight's
debuff events on friendlies (dataType Debuffs, hostilityType Friendlies),
the damage friendlies took (DamageTaken) and their deaths (Deaths), every
page (nextPageTimestamp), and the report's abilities and actors. Per debuff:
who puts it on (NPC name and ID; players are only ever "player"), the fights
it was seen in, applications per fight, players hit per fight, the duration
(median and longest, from the last apply or refresh to the removal), the
most stacks, the damage players took from the same spell ID and from any
spell of the same name, how many player deaths came while it was on (or
within --death-window seconds of its removal), and the killing blows it
dealt. A boss nobody has killed yet: --wipes reads wipes as well (a
report's kill first, else its longest wipe). Debuffs that only players put
on (Weakened Soul, Forbearance ...) are left out unless
--include-player-sources. The table carries no player names. A summary
goes to stderr.
"""

import argparse
import base64
import contextlib
import json
import os
import stat
import statistics
import sys
import tempfile
import urllib.error
import urllib.request
from collections import defaultdict

HOST = "forever.warcraftlogs.com"
FALLBACK_HOST = "www.warcraftlogs.com"
CREDENTIALS = os.path.expanduser("~/.config/warcraftlogs/credentials")
USER_AGENT = "wcl-data-tool/1.0 (python-urllib)"
FOREVER_ZONES = list(range(3000, 3011)) + list(range(3500, 3504))
EVENTS_PAGE = 10000                   # the API's largest page


def warn(msg):
    print("wcl.py: " + msg, file=sys.stderr, flush=True)


class Stop(Exception):
    """Ends the run with a message (no credentials, a refused request)."""


class OutOfPoints(Stop):
    """The hour's points are (nearly) spent."""


class QueryError(Exception):
    """A GraphQL error for one query (an archived or private report): skip it."""


# --- credentials ----------------------------------------------------------------

def read_credentials(path=CREDENTIALS, env=os.environ):
    """(client id, secret) from the environment, else from the file (KEY=VALUE
    lines). Refuses a file that its group or others can read."""
    cid, secret = env.get("WCL_CLIENT_ID"), env.get("WCL_CLIENT_SECRET")
    if cid and secret:
        return cid, secret
    if not os.path.exists(path):
        raise Stop("no API client: set WCL_CLIENT_ID and WCL_CLIENT_SECRET, or put them in "
                   "%s (see the top of tools/wcl.py)" % path)
    if os.stat(path).st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise Stop("%s can be read by others: run `chmod 600 %s` first" % (path, path))
    values = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip().strip("'\"")
    cid = cid or values.get("WCL_CLIENT_ID")
    secret = secret or values.get("WCL_CLIENT_SECRET")
    if not (cid and secret):
        raise Stop("%s needs both WCL_CLIENT_ID=... and WCL_CLIENT_SECRET=... lines" % path)
    return cid, secret


# --- the API ----------------------------------------------------------------------

def api_message(raw):
    """': <message>' from an error answer's JSON (error, message or errors),
    or '' when there is none. A short line, never the request."""
    try:
        body = json.loads(raw)
    except (ValueError, TypeError):
        return ""
    if not isinstance(body, dict):
        return ""
    msg = body.get("error") or body.get("message") or "; ".join(
        e.get("message", "") for e in body.get("errors") or [] if isinstance(e, dict))
    return ": " + str(msg)[:300] if msg else ""


class Client:
    """One run's connection: the token (in memory only), the chosen API
    address and what is known of the points budget."""

    def __init__(self, host=HOST, reserve=50, credentials=read_credentials):
        self.credentials = credentials
        # The token may come from www as well; the queries go to the host only
        # (www's API is retail's: no Forever zones).
        self.hosts = [host] + ([FALLBACK_HOST] if host != FALLBACK_HOST else [])
        self.reserve = reserve
        self._token = None
        self.api = host
        self.requests = 0
        self.remaining = None          # points left this hour, when known
        self.spent_at_start = None
        self.limit = None

    # The one place that talks to the network; the self-test replaces it.
    def _http(self, url, data, headers):
        req = urllib.request.Request(url, data=data, method="POST")
        for k, v in headers.items():
            req.add_header(k, v)
        req.add_header("User-Agent", USER_AGENT)
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {}), e.read()

    def token(self):
        if self._token:
            return self._token
        cid, secret = self.credentials()
        basic = base64.b64encode(("%s:%s" % (cid, secret)).encode()).decode()
        del cid, secret
        for host in self.hosts:
            url = "https://%s/oauth/token" % host
            try:
                status, _, body = self._http(url, b"grant_type=client_credentials", {
                    "Authorization": "Basic " + basic,
                    "Content-Type": "application/x-www-form-urlencoded"})
            except urllib.error.URLError as e:
                warn("%s: %s" % (url, e.reason))
                continue
            if status == 404:
                warn("%s: 404, asking %s for the token" % (url, FALLBACK_HOST))
                continue
            if status != 200:
                # Only the error code is shown: never the request, never the body.
                try:
                    reason = json.loads(body).get("error", "")
                except ValueError:
                    reason = ""
                raise Stop("the token request to %s was refused (%d %s): check the client ID "
                           "and secret" % (url, status, reason))
            self._token = json.loads(body)["access_token"]
            return self._token
        raise Stop("no token address answered (%s)" % ", ".join(self.hosts))

    def post(self, query, variables=None):
        """The query's data. Raises QueryError on a GraphQL error, OutOfPoints
        on 429, Stop on anything else the API refuses."""
        body = json.dumps({"query": query, "variables": variables or {}}).encode()
        url = "https://%s/api/v2/client" % self.api
        headers = {"Authorization": "Bearer " + self.token(),
                   "Content-Type": "application/json", "Accept": "application/json"}
        try:
            status, rh, raw = self._http(url, body, headers)
        except urllib.error.URLError as e:
            raise Stop("%s: %s" % (url, e.reason))
        self.requests += 1
        rh = {k.lower(): v for k, v in rh.items()}
        if rh.get("x-ratelimit-remaining") is not None:
            try:
                self.remaining = float(rh["x-ratelimit-remaining"])
            except ValueError:
                pass
        if status == 429:
            wait = rh.get("retry-after")
            raise OutOfPoints("the API answered 429: this hour's points are spent"
                              + (" (again in %s s)" % wait if wait else ""))
        if status != 200:
            # The API's own words (the 401 before the opt-in says what to do).
            raise Stop("the API answered %d at %s%s" % (status, url, api_message(raw)))
        out = json.loads(raw)
        if out.get("errors"):
            raise QueryError("; ".join(sorted({e.get("message", "?") for e in out["errors"]})))
        return out.get("data") or {}

    def budget(self):
        """Reads rateLimitData: (limit per hour, spent this hour, reset in s)."""
        r = self.post("{ rateLimitData { limitPerHour pointsSpentThisHour pointsResetIn } }")["rateLimitData"]
        self.limit = r["limitPerHour"]
        self.remaining = r["limitPerHour"] - r["pointsSpentThisHour"]
        if self.spent_at_start is None:
            self.spent_at_start = r["pointsSpentThisHour"]
        return r["limitPerHour"], r["pointsSpentThisHour"], r["pointsResetIn"]

    def ask(self, query, variables=None):
        """A query that costs points: first make sure enough are left."""
        if self.remaining is None or self.requests % 10 == 9:
            self.budget()
        if self.remaining is not None and self.remaining < self.reserve:
            raise OutOfPoints("%.0f points left this hour (keeping %d): stopped" % (self.remaining, self.reserve))
        return self.post(query, variables)

    def spent(self):
        """Points this run spent, as far as the API says."""
        if self.spent_at_start is None:
            return None
        try:
            _, spent, _ = self.budget()
        except (Stop, QueryError):
            return None
        return spent - self.spent_at_start


# --- zones --------------------------------------------------------------------------

ZONE_FIELDS = "id name frozen encounters { id name }"


def zones(client):
    """Every zone the site lists, and Forever's asked for by ID."""
    byid = " ".join("z%d: zone(id: %d) { %s }" % (i, i, ZONE_FIELDS) for i in FOREVER_ZONES)
    data = client.ask("{ worldData { zones { %s } %s } }" % (ZONE_FIELDS, byid))["worldData"]
    found = {}
    for z in (data.get("zones") or []) + [data.get("z%d" % i) for i in FOREVER_ZONES]:
        if z and z["id"] not in found:
            found[z["id"]] = z
    return [found[k] for k in sorted(found)]


def zone_rows(zone_list, match=None):
    rows = []
    for z in zone_list:
        for e in z.get("encounters") or [{"id": "", "name": ""}]:
            row = [z["id"], z["name"], e["id"], e["name"]]
            if match and match.lower() not in ("%s %s" % (z["name"], e["name"])).lower():
                continue
            rows.append(row)
    return rows


# --- finding kills ---------------------------------------------------------------------

def kills(client, encounter, want, difficulty=None, one_per_report=False, wipes=False, scan_pages=4):
    """Public fights of an encounter: dicts with code, fight, kill, duration
    (ms), deaths, start (ms, Unix), how (where they were found). Kills from
    the fight rankings, then the character rankings; then the zone's recent
    reports, at most scan_pages pages of 25 (each page costs about 25 points;
    Barrow Deeps has no rankings yet, so it always comes to this). With
    wipes, the reports' wipes count too (a report's kill first, else its
    longest wipe): for a boss nobody has killed yet."""
    found, seen = [], set()

    def add(code, fight, how, kill=True, duration=None, deaths=None, start=None):
        key = code if one_per_report else (code, fight)
        if code and fight is not None and key not in seen:
            seen.add(key)
            found.append({"code": code, "fight": int(fight), "kill": kill, "duration": duration,
                          "deaths": deaths, "start": start, "how": how})

    diff = ", difficulty: %d" % difficulty if difficulty is not None else ""
    for field in ("fightRankings", "characterRankings"):
        page = 1
        while len(found) < want:
            q = "{ worldData { encounter(id: %d) { name %s(page: %d%s) } } }" % (encounter, field, page, diff)
            try:
                enc = client.ask(q)["worldData"]["encounter"]
            except QueryError as e:
                warn("%s: %s" % (field, e))
                break
            if not enc:
                raise Stop("the site has no encounter %d (see `zones`)" % encounter)
            ranks = enc.get(field) or {}
            before = len(found)
            for r in ranks.get("rankings") or []:
                rep = r.get("report") or {}
                add(rep.get("code"), rep.get("fightID"), field, True, r.get("duration"), r.get("deaths"),
                    rep.get("startTime"))
            if not ranks.get("hasMorePages") or len(found) == before:
                break
            page += 1
        if len(found) >= want:
            return found[:want]

    zone = client.ask("{ worldData { encounter(id: %d) { zone { id } } } }" % encounter)
    zone_id = (((zone.get("worldData") or {}).get("encounter") or {}).get("zone") or {}).get("id")
    kill_type = "Encounters" if wipes else "Kills"
    for page in range(1, scan_pages + 1):
        if not zone_id or len(found) >= want:
            break
        q = ("{ reportData { reports(zoneID: %d, limit: 25, page: %d) { has_more_pages data { code startTime "
             "fights(encounterID: %d, killType: %s) { id kill startTime endTime } } } } }"
             % (zone_id, page, encounter, kill_type))
        reps = client.ask(q)["reportData"]["reports"]
        for rep in reps.get("data") or []:
            fights = sorted(rep.get("fights") or [],
                            key=lambda f: (not f.get("kill"), f["startTime"] - f["endTime"]))
            for f in fights:
                add(rep["code"], f["id"], "reports", bool(f.get("kill")), f["endTime"] - f["startTime"],
                    None, rep.get("startTime"))
        if not reps.get("has_more_pages"):
            break
    else:
        if zone_id and len(found) < want:
            warn("%d of %d found in the %d most recent reports of zone %d (--scan-pages reads further)"
                 % (len(found), want, 25 * scan_pages, zone_id))
    return found[:want]


# --- one fight's events -------------------------------------------------------------------

STREAMS = {"debuffs": "Debuffs", "damage": "DamageTaken", "deaths": "Deaths"}

FIGHT_QUERY = """query($code: String!, $fight: Int!) { reportData { report(code: $code) {
  fights(fightIDs: [$fight]) { id encounterID kill startTime endTime enemyNPCs { id gameID } enemyPets { id gameID } }
  masterData { abilities { gameID name type } actors { id gameID name type subType petOwner } } } } }"""


def fetch_fight(client, code, fight_id):
    """A fight's actors, abilities and its three event streams, every page."""
    rep = client.ask(FIGHT_QUERY, {"code": code, "fight": fight_id})["reportData"]["report"]
    if not rep or not rep.get("fights"):
        raise QueryError("report %s has no fight %d" % (code, fight_id))
    fight = rep["fights"][0]
    events = {name: [] for name in STREAMS}
    next_start = {name: fight["startTime"] for name in STREAMS}
    while next_start:
        parts = " ".join(
            '%s: events(fightIDs: [$fight], startTime: %r, endTime: %r, dataType: %s, '
            'hostilityType: Friendlies, limit: %d) { data nextPageTimestamp }'
            % (name, float(start), float(fight["endTime"]), STREAMS[name], EVENTS_PAGE)
            for name, start in next_start.items())
        q = "query($code: String!, $fight: Int!) { reportData { report(code: $code) { %s } } }" % parts
        got = client.ask(q, {"code": code, "fight": fight_id})["reportData"]["report"]
        following = {}
        for name in next_start:
            page = got.get(name) or {}
            events[name].extend(page.get("data") or [])
            nxt = page.get("nextPageTimestamp")
            if nxt and nxt > next_start[name]:
                following[name] = nxt
        next_start = following
    master = rep.get("masterData") or {}
    return {"code": code, "fight": fight, "abilities": master.get("abilities") or [],
            "actors": master.get("actors") or [], "events": events}


# --- the aggregation (pure: the self-test runs it on a fixture) -----------------------------

def source_of(actor_id, actors):
    """(kind, label) of an event's source: kind npc, player or environment.
    A player's name is never kept."""
    a = actors.get(actor_id)
    if a is None or actor_id is None or actor_id < 0:
        return "environment", "environment"
    owner = actors.get(a.get("petOwner")) if a.get("petOwner") else None
    if a.get("type") == "Player" or (owner and owner.get("type") == "Player"):
        return "player", "player"
    return "npc", "%s (%s)" % (a.get("name") or "?", int(a.get("gameID") or 0))


def fight_debuffs(record, death_window_ms):
    """Per debuff spell ID, what one fight shows."""
    fight = record["fight"]
    actors = {a["id"]: a for a in record["actors"]}
    names = {int(a["gameID"]): a for a in record["abilities"] if a.get("gameID") is not None}
    start, end = fight["startTime"], fight["endTime"]
    out = {}
    open_ = {}                     # (spell, target) -> {"first", "last"}
    spans = defaultdict(list)      # (spell, target) -> [(on, off)]

    def entry(spell):
        if spell not in out:
            ab = names.get(spell, {})
            out[spell] = {"name": ab.get("name") or "?", "school": ab.get("type") or "",
                          "applications": 0, "targets": set(), "durations": [], "stacks": 0,
                          "sources": defaultdict(int), "kinds": set(), "damage": 0, "hits": 0,
                          "deaths": 0, "killing_blows": 0}
        return out[spell]

    for ev in sorted(record["events"]["debuffs"], key=lambda e: e.get("timestamp", 0)):
        spell, target, t = ev.get("abilityGameID"), ev.get("targetID"), ev.get("timestamp", start)
        if spell is None:
            continue
        kind = ev.get("type")
        e = entry(spell)
        key = (spell, target)
        if kind in ("applydebuff", "applydebuffstack", "refreshdebuff"):
            k, label = source_of(ev.get("sourceID"), actors)
            e["kinds"].add(k)
            if kind == "applydebuff":
                e["applications"] += 1
                e["sources"][label] += 1
                e["targets"].add(target)
                e["stacks"] = max(e["stacks"], 1)
                open_[key] = {"first": t, "last": t}
            elif kind == "applydebuffstack":
                e["stacks"] = max(e["stacks"], int(ev.get("stack") or 0))
            elif key in open_:
                open_[key]["last"] = t
        elif kind == "removedebuff":
            on = open_.pop(key, None)
            if on is None:               # on before the fight began
                e["targets"].add(target)
                on = {"first": start, "last": None}
            if on["last"] is not None:
                e["durations"].append(t - on["last"])
            spans[key].append((on["first"], t))
    for key, on in open_.items():        # still on when the fight ended
        spans[key].append((on["first"], end + death_window_ms))

    by_name = defaultdict(lambda: [0, 0])  # name -> [damage, hits]
    for ev in record["events"]["damage"]:
        if ev.get("type") != "damage" or ev.get("abilityGameID") is None:
            continue
        amount = int(ev.get("amount") or 0) + int(ev.get("absorbed") or 0)
        spell = ev["abilityGameID"]
        name = (names.get(spell) or {}).get("name")
        if spell in out:
            out[spell]["damage"] += amount
            out[spell]["hits"] += 1
        if name:
            by_name[name][0] += amount
            by_name[name][1] += 1
    for e in out.values():
        e["damage_by_name"] = by_name.get(e["name"], [0, 0])[0]

    deaths = 0
    for ev in record["events"]["deaths"]:
        target = ev.get("targetID")
        if ev.get("type") != "death" or (actors.get(target) or {}).get("type") != "Player":
            continue
        deaths += 1
        t = ev.get("timestamp", 0)
        killer = ev.get("killingAbilityGameID")
        if killer in out:
            out[killer]["killing_blows"] += 1
        for (spell, who), runs in spans.items():
            if who == target and any(on <= t <= off + death_window_ms for on, off in runs):
                out[spell]["deaths"] += 1
    return out, deaths


COLUMNS = ["spell_id", "spell", "school", "sources", "source_kind", "fights_seen", "fights_total",
           "applications", "apps_per_fight", "targets_per_fight", "duration_median_s", "duration_max_s",
           "max_stacks", "damage_same_id", "hits_same_id", "damage_same_name", "deaths_while_on",
           "killing_blows"]


def aggregate(records, death_window_ms=3000, include_player_sources=False):
    """Rows (dicts with COLUMNS) over every fight, and the player deaths."""
    total = len(records)
    acc, deaths = {}, 0
    for rec in records:
        per_fight, d = fight_debuffs(rec, death_window_ms)
        deaths += d
        for spell, e in per_fight.items():
            a = acc.setdefault(spell, {"name": e["name"], "school": e["school"], "fights": 0,
                                       "applications": 0, "targets": [], "durations": [], "stacks": 0,
                                       "sources": defaultdict(int), "kinds": set(), "damage": 0,
                                       "hits": 0, "damage_by_name": 0, "deaths": 0, "killing_blows": 0})
            if a["name"] == "?":
                a["name"] = e["name"]
            a["fights"] += 1
            a["applications"] += e["applications"]
            a["targets"].append(len(e["targets"]))
            a["durations"].extend(e["durations"])
            a["stacks"] = max(a["stacks"], e["stacks"])
            for label, n in e["sources"].items():
                a["sources"][label] += n
            a["kinds"] |= e["kinds"]
            for k in ("damage", "hits", "damage_by_name", "deaths", "killing_blows"):
                a[k] += e[k]
    rows = []
    for spell, a in acc.items():
        if a["kinds"] == {"player"} and not include_player_sources:
            continue
        kinds = a["kinds"] - {"environment"} or a["kinds"] or {"unknown"}
        sources = sorted(a["sources"].items(), key=lambda kv: (-kv[1], kv[0]))
        rows.append({
            "spell_id": spell, "spell": a["name"], "school": a["school"],
            "sources": "; ".join(label for label, _ in sources),
            "source_kind": "mixed" if len(kinds) > 1 else next(iter(kinds)),
            "fights_seen": a["fights"], "fights_total": total,
            "applications": a["applications"],
            "apps_per_fight": round(a["applications"] / a["fights"], 1),
            "targets_per_fight": round(sum(a["targets"]) / a["fights"], 1),
            "duration_median_s": round(statistics.median(a["durations"]) / 1000, 1) if a["durations"] else "",
            "duration_max_s": round(max(a["durations"]) / 1000, 1) if a["durations"] else "",
            "max_stacks": a["stacks"], "damage_same_id": a["damage"], "hits_same_id": a["hits"],
            "damage_same_name": a["damage_by_name"], "deaths_while_on": a["deaths"],
            "killing_blows": a["killing_blows"]})
    rows.sort(key=lambda r: (-r["fights_seen"], -r["applications"], r["spell_id"]))
    return rows, deaths


def write_tsv(rows, columns, out):
    out.write("\t".join(columns) + "\n")
    for r in rows:
        vals = r if isinstance(r, list) else [r[c] for c in columns]
        out.write("\t".join(str(v).replace("\t", " ").replace("\n", " ") for v in vals) + "\n")


# --- commands ------------------------------------------------------------------------------

def open_out(path):
    return open(path, "w", encoding="utf-8", newline="") if path else contextlib.nullcontext(sys.stdout)


def cmd_zones(client, args):
    rows = zone_rows(zones(client), args.match)
    with open_out(args.out) as out:
        write_tsv(rows, ["zone_id", "zone", "encounter_id", "encounter"], out)


def cmd_reports(client, args):
    found = kills(client, args.encounter, args.limit, args.difficulty, wipes=args.wipes,
                  scan_pages=args.scan_pages)
    rows = [[k["code"], k["fight"], "kill" if k["kill"] else "wipe",
             round(k["duration"] / 1000) if k["duration"] else "",
             "" if k["deaths"] is None else k["deaths"], k["how"],
             "https://%s/reports/%s#fight=%d" % (args.host, k["code"], k["fight"])] for k in found]
    with open_out(args.out) as out:
        write_tsv(rows, ["report", "fight", "result", "duration_s", "deaths", "found_in", "url"], out)
    warn("%d fights of encounter %d" % (len(found), args.encounter))


def cmd_debuffs(client, args):
    candidates = kills(client, args.encounter, args.reports * 2, args.difficulty, one_per_report=True,
                       wipes=args.wipes, scan_pages=args.scan_pages)
    records, skipped, stopped = [], [], None
    for k in candidates:
        if len(records) >= args.reports:
            break
        try:
            rec = fetch_fight(client, k["code"], k["fight"])
        except QueryError as e:            # archived, private, gone: take the next
            skipped.append("%s#%d (%s)" % (k["code"], k["fight"], e))
            continue
        except OutOfPoints as e:
            stopped = str(e)
            break
        if (not rec["fight"].get("kill") and not args.wipes) or rec["fight"].get("encounterID") != args.encounter:
            skipped.append("%s#%d (not a kill of %d)" % (k["code"], k["fight"], args.encounter))
            continue
        records.append(rec)
        warn("fight %d/%d: %s#%d (%s), %d debuff, %d damage, %d death events" % (
            len(records), args.reports, k["code"], k["fight"], "kill" if rec["fight"].get("kill") else "wipe",
            len(rec["events"]["debuffs"]),
            len(rec["events"]["damage"]), len(rec["events"]["deaths"])))
    rows, deaths = aggregate(records, int(args.death_window * 1000), args.include_player_sources)
    with open_out(args.out) as out:
        write_tsv(rows, COLUMNS, out)
    summary(rows, records, deaths, skipped, stopped, client)


def summary(rows, records, deaths, skipped, stopped, client):
    warn("%d fights (%d kills), %d player deaths, %d debuffs" % (
        len(records), sum(1 for r in records if r["fight"].get("kill")), deaths, len(rows)))
    for r in rows[:15]:
        warn("  %6d %-32s %2d/%d fights, %5.1f a fight, %s s, from %s" % (
            r["spell_id"], r["spell"][:32], r["fights_seen"], r["fights_total"], r["apps_per_fight"],
            r["duration_median_s"] or "?", r["sources"][:60] or "?"))
    for s in skipped:
        warn("skipped " + s)
    if stopped:
        warn(stopped + " (the table holds the fights finished before)")
    spent = client.spent() if client else None
    if spent is not None:
        warn("points spent: %.1f, %.0f left this hour" % (spent, client.remaining or 0))


def cmd_rate(client, args):
    limit, spent, reset = client.budget()
    print("%s: %.1f of %d points spent this hour, reset in %d s" % (client.api, spent, limit, reset))


def cmd_query(client, args):
    print(json.dumps(client.ask(args.graphql), indent=2))


# --- self-test ------------------------------------------------------------------------------

FIXTURE = {
    "fight": {"id": 7, "encounterID": 3340, "kill": True, "startTime": 1000, "endTime": 61000},
    "abilities": [{"gameID": 900, "name": "Doom Bolt", "type": "32"},
                  {"gameID": 901, "name": "Doom Bolt", "type": "32"},
                  {"gameID": 902, "name": "Crushing Grip", "type": "1"},
                  {"gameID": 25218, "name": "Power Word: Shield", "type": "2"},
                  {"gameID": 6788, "name": "Weakened Soul", "type": "2"}],
    "actors": [{"id": 1, "gameID": 0, "name": "Placeholder", "type": "Player", "subType": "Priest"},
               {"id": 2, "gameID": 0, "name": "Otherplayer", "type": "Player", "subType": "Warrior"},
               {"id": 3, "gameID": 17808, "name": "Test Boss", "type": "NPC", "subType": "Boss"},
               {"id": 4, "gameID": 17818, "name": "Test Add", "type": "Pet", "subType": "Pet", "petOwner": 3}],
    "events": {
        "debuffs": [
            {"timestamp": 5000, "type": "applydebuff", "sourceID": 3, "targetID": 1, "abilityGameID": 900},
            {"timestamp": 9000, "type": "refreshdebuff", "sourceID": 3, "targetID": 1, "abilityGameID": 900},
            {"timestamp": 19000, "type": "removedebuff", "sourceID": 3, "targetID": 1, "abilityGameID": 900},
            {"timestamp": 6000, "type": "applydebuff", "sourceID": 4, "targetID": 2, "abilityGameID": 900},
            {"timestamp": 16000, "type": "removedebuff", "sourceID": 4, "targetID": 2, "abilityGameID": 900},
            {"timestamp": 20000, "type": "applydebuff", "sourceID": 3, "targetID": 2, "abilityGameID": 902},
            {"timestamp": 21000, "type": "applydebuffstack", "sourceID": 3, "targetID": 2,
             "abilityGameID": 902, "stack": 2},
            {"timestamp": 22000, "type": "applydebuffstack", "sourceID": 3, "targetID": 2,
             "abilityGameID": 902, "stack": 3},
            {"timestamp": 30000, "type": "applydebuff", "sourceID": 1, "targetID": 2, "abilityGameID": 6788},
            {"timestamp": 45000, "type": "removedebuff", "sourceID": 1, "targetID": 2, "abilityGameID": 6788}],
        "damage": [
            {"timestamp": 7000, "type": "damage", "sourceID": 3, "targetID": 1, "abilityGameID": 900,
             "amount": 1000, "absorbed": 200},
            {"timestamp": 8000, "type": "damage", "sourceID": 3, "targetID": 1, "abilityGameID": 901,
             "amount": 500},
            {"timestamp": 8000, "type": "damage", "sourceID": 3, "targetID": 2, "abilityGameID": 902,
             "amount": 3000}],
        "deaths": [
            {"timestamp": 18000, "type": "death", "sourceID": 3, "targetID": 2, "abilityGameID": 1,
             "killingAbilityGameID": 900},
            {"timestamp": 25000, "type": "death", "sourceID": 3, "targetID": 2, "abilityGameID": 902,
             "killingAbilityGameID": 902}]}}


class FakeClient(Client):
    """Answers from a script of (status, headers, body) per request, and
    checks what is sent."""

    def __init__(self, answers, **kw):
        super().__init__(credentials=lambda: ("selftest-id", "selftest-secret"), **kw)
        self.answers = list(answers)
        self.sent = []

    def _http(self, url, data, headers):
        self.sent.append((url, data, headers))
        status, h, body = self.answers.pop(0)
        return status, h, json.dumps(body).encode()


def selftest():
    def check(cond, what):
        if not cond:
            raise AssertionError(what)

    # The aggregation.
    rows, deaths = aggregate([FIXTURE], death_window_ms=3000)
    by = {r["spell_id"]: r for r in rows}
    check(deaths == 2, "two player deaths")
    check(6788 not in by, "a debuff only players put on is left out")
    check(6788 in {r["spell_id"] for r in aggregate([FIXTURE], 3000, True)[0]}, "--include-player-sources")
    doom = by[900]
    check(doom["applications"] == 2 and doom["targets_per_fight"] == 2, "two applications on two players")
    check(doom["duration_median_s"] == 10.0, "durations from the last apply or refresh: 10 s and 10 s")
    check(doom["sources"] == "Test Add (17818); Test Boss (17808)", "the sources, an NPC's pet as an NPC")
    check(doom["source_kind"] == "npc", "npc")
    check(doom["damage_same_id"] == 1200 and doom["hits_same_id"] == 1, "damage by ID, absorbs counted")
    check(doom["damage_same_name"] == 1700, "damage by name takes in the other Doom Bolt")
    check(doom["deaths_while_on"] == 1 and doom["killing_blows"] == 1, "a death while it was on")
    grip = by[902]
    check(grip["max_stacks"] == 3 and grip["duration_median_s"] == "", "stacks; on until the end")
    check(grip["deaths_while_on"] == 1, "a death while a debuff from before stays on")
    check("Placeholder" not in json.dumps(rows), "no player names")

    # Two fights: fights_seen and the mean per fight.
    other = json.loads(json.dumps(FIXTURE))
    other["events"]["debuffs"] = other["events"]["debuffs"][:3]
    rows2, _ = aggregate([FIXTURE, other])
    by2 = {r["spell_id"]: r for r in rows2}
    check(by2[900]["fights_seen"] == 2 and by2[900]["apps_per_fight"] == 1.5, "two fights")
    check(by2[902]["fights_seen"] == 1 and by2[902]["fights_total"] == 2, "seen in one of two")

    # Credentials: the environment first, the file only when private.
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "credentials")
        with open(path, "w") as f:
            f.write("# a comment\nWCL_CLIENT_ID=abc\nWCL_CLIENT_SECRET = 'xyz'\n")
        os.chmod(path, 0o644)
        try:
            read_credentials(path, {})
            check(False, "a readable file is refused")
        except Stop as e:
            check("chmod 600" in str(e) and "xyz" not in str(e), "the refusal names chmod, not the secret")
        os.chmod(path, 0o600)
        check(read_credentials(path, {}) == ("abc", "xyz"), "the file is read")
        check(read_credentials(path, {"WCL_CLIENT_ID": "e", "WCL_CLIENT_SECRET": "s"}) == ("e", "s"),
              "the environment wins")

    # The client: token, events pages, the points budget; nothing leaks.
    secret = "selftest-secret"
    fight = dict(FIXTURE["fight"], enemyNPCs=[], enemyPets=[])
    rate = {"data": {"rateLimitData": {"limitPerHour": 1000, "pointsSpentThisHour": 10, "pointsResetIn": 900}}}
    d1, d2 = FIXTURE["events"]["debuffs"][:4], FIXTURE["events"]["debuffs"][4:]
    fake = FakeClient([
        (200, {}, {"access_token": "tok", "expires_in": 3600}),
        (200, {}, rate),
        (200, {}, {"data": {"reportData": {"report": {"fights": [fight], "masterData": {
            "abilities": FIXTURE["abilities"], "actors": FIXTURE["actors"]}}}}}),
        (200, {"X-RateLimit-Remaining": "900"}, {"data": {"reportData": {"report": {
            "debuffs": {"data": d1, "nextPageTimestamp": 16000},
            "damage": {"data": FIXTURE["events"]["damage"], "nextPageTimestamp": None},
            "deaths": {"data": FIXTURE["events"]["deaths"], "nextPageTimestamp": None}}}}}),
        (200, {}, {"data": {"reportData": {"report": {
            "debuffs": {"data": d2, "nextPageTimestamp": None}}}}}),
    ])
    rec = fetch_fight(fake, "AbCdEf123", 7)
    check(len(rec["events"]["debuffs"]) == len(FIXTURE["events"]["debuffs"]), "both debuff pages")
    check(fake.sent[0][0] == "https://%s/oauth/token" % HOST, "the token from the host")
    check(fake.sent[1][0] == "https://%s/api/v2/client" % HOST, "the API on the host")
    last = json.loads(fake.sent[-1][1])
    check("startTime: 16000.0" in last["query"] and "damage:" not in last["query"],
          "the second page asks only for the unfinished stream, from nextPageTimestamp")
    check(fake.remaining == 900, "x-ratelimit-remaining read")
    for url, data, headers in fake.sent[1:]:
        check(secret not in (data or b"").decode() and "Basic" not in headers.get("Authorization", ""),
              "the secret goes only to the token address")

    # Out of points: a polite stop before the query.
    poor = FakeClient([(200, {}, {"access_token": "tok"}),
                       (200, {}, {"data": {"rateLimitData": {"limitPerHour": 1000,
                                                             "pointsSpentThisHour": 980,
                                                             "pointsResetIn": 60}}})])
    try:
        poor.ask("{ x }")
        check(False, "stops when the budget is nearly spent")
    except OutOfPoints:
        pass
    busy = FakeClient([(200, {}, {"access_token": "tok"}), (429, {"Retry-After": "120"}, {})])
    try:
        busy.post("{ x }")
        check(False, "429 stops")
    except OutOfPoints as e:
        check("120" in str(e), "429 says when")

    # A host without the addresses: the fallback.
    moved = FakeClient([(404, {}, {}), (200, {}, {"access_token": "tok"}), (200, {}, {"data": {}})])
    moved.post("{ x }")
    check(moved.sent[1][0] == "https://%s/oauth/token" % FALLBACK_HOST, "the token falls back to www")
    check(moved.sent[2][0] == "https://%s/api/v2/client" % HOST, "the queries never do")
    optin = FakeClient([(200, {}, {"access_token": "tok"}),
                        (401, {}, {"error": "To use the WoW Forever API, the API key must be opted into the new API rate limits."})])
    try:
        optin.post("{ x }")
        check(False, "401 stops")
    except Stop as e:
        check("opted into" in str(e) and "tok" not in str(e), "401 shows the API's message")

    # Rankings JSON to kills.
    ranked = FakeClient([
        (200, {}, {"access_token": "tok"}), (200, {}, rate),
        (200, {}, {"data": {"worldData": {"encounter": {"name": "Test", "fightRankings": {
            "hasMorePages": False, "rankings": [
                {"duration": 90000, "deaths": 1, "report": {"code": "AAA", "fightID": 3, "startTime": 1}},
                {"duration": 95000, "deaths": 0, "report": {"code": "AAA", "fightID": 9, "startTime": 1}},
                {"duration": 99000, "deaths": 2, "report": {"code": "BBB", "fightID": 4, "startTime": 2}}]}}}}})])
    got = kills(ranked, 3340, 2, one_per_report=True)
    check([(k["code"], k["fight"]) for k in got] == [("AAA", 3), ("BBB", 4)], "one kill per report")

    # No rankings: the zone's reports, a kill first, else the longest wipe, and no
    # further than scan_pages.
    empty = {"data": {"worldData": {"encounter": {"name": "T", "fightRankings": {"hasMorePages": False,
                                                                                  "rankings": []}}}}}
    empty2 = {"data": {"worldData": {"encounter": {"name": "T", "characterRankings": {"rankings": []}}}}}
    page = {"data": {"reportData": {"reports": {"has_more_pages": True, "data": [
        {"code": "CCC", "startTime": 1, "fights": [{"id": 2, "kill": False, "startTime": 0, "endTime": 50},
                                                  {"id": 5, "kill": False, "startTime": 100, "endTime": 300}]},
        {"code": "DDD", "startTime": 2, "fights": [{"id": 8, "kill": False, "startTime": 0, "endTime": 900},
                                                  {"id": 9, "kill": True, "startTime": 1000, "endTime": 1100}]}]}}}}
    scan = FakeClient([(200, {}, {"access_token": "tok"}), (200, {}, rate), (200, {}, empty), (200, {}, empty2),
                       (200, {}, {"data": {"worldData": {"encounter": {"zone": {"id": 3003}}}}}), (200, {}, page)])
    got = kills(scan, 3485, 5, one_per_report=True, wipes=True, scan_pages=1)
    check([(k["code"], k["fight"], k["kill"]) for k in got] == [("CCC", 5, False), ("DDD", 9, True)],
          "per report the kill, else the longest wipe")
    check("killType: Encounters" in json.loads(scan.sent[-1][1])["query"] and not scan.answers,
          "wipes asked for; one page only")

    # Zones: the list and Forever's by ID, once each.
    zf = FakeClient([(200, {}, {"access_token": "tok"}), (200, {}, rate), (200, {}, {"data": {"worldData": {
        "zones": [{"id": 1, "name": "Elsewhere", "encounters": []}],
        "z3002": {"id": 3002, "name": "Hyjal Summit", "encounters": [{"id": 3340, "name": "Test Boss"}]}}}})])
    rows = zone_rows(zones(zf), "hyjal")
    check(rows == [[3002, "Hyjal Summit", 3340, "Test Boss"]], "zones by ID, filtered")
    print("wcl.py self-test: ok")


# --- main ----------------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description="Warcraft Logs (API v2) for WoW Forever's raids; see the top of the file.")
    p.add_argument("--host", default=HOST, help="the site (default %(default)s; only its token may come from www)")
    p.add_argument("--reserve", type=int, default=50, help="points to leave unspent this hour (default %(default)s)")
    p.add_argument("--selftest", action="store_true", help="run the offline checks")
    sub = p.add_subparsers(dest="cmd")
    z = sub.add_parser("zones", help="zones and their encounters")
    z.add_argument("--match", help="only zones or encounters whose name holds this")
    r = sub.add_parser("reports", help="public kills of an encounter")
    d = sub.add_parser("debuffs", help="debuffs an encounter puts on players")
    for s in (r, d):
        s.add_argument("--encounter", type=int, required=True, help="Warcraft Logs' encounter ID (see `zones`)")
        s.add_argument("--difficulty", type=int, help="a difficulty (default: the site's)")
        s.add_argument("--wipes", action="store_true",
                       help="wipes count too where kills run short (a boss nobody has killed)")
        s.add_argument("--scan-pages", type=int, default=4,
                       help="pages of 25 recent reports to look through when the rankings run "
                            "short, about 25 points each (default %(default)s)")
    r.add_argument("--limit", type=int, default=20)
    d.add_argument("--reports", type=int, default=10, help="kills to read, one per report (default %(default)s)")
    d.add_argument("--death-window", type=float, default=3.0,
                   help="a death this many seconds after a debuff's removal still counts (default %(default)s)")
    d.add_argument("--include-player-sources", action="store_true",
                   help="keep debuffs that only players put on")
    for s in (z, r, d):
        s.add_argument("--out", help="write the TSV here (default: stdout)")
    sub.add_parser("rate", help="the points budget")
    q = sub.add_parser("query", help="run any GraphQL query, print its JSON")
    q.add_argument("graphql")
    args = p.parse_args(argv)

    if args.selftest:
        selftest()
        return 0
    if not args.cmd:
        p.print_help()
        return 2
    client = Client(args.host, args.reserve)
    try:
        {"zones": cmd_zones, "reports": cmd_reports, "debuffs": cmd_debuffs,
         "rate": cmd_rate, "query": cmd_query}[args.cmd](client, args)
    except (Stop, QueryError) as e:
        warn(str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
