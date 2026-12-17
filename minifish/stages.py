"""Simulation stages.

1. read_sets      - describe each image factually (MiroFish's seed extraction, without Zep)
2. poll           - every persona sees both image sets and rates them, independently (no social influence)
3. social rounds  - MiroFish/OASIS-style feed: activity-based activation, follow graph, posts/likes/reposts/comments
4. poll again     - every persona sees the images again, plus what their feed said, and votes once more

Both sets are referred to by neutral codenames during the run, and the order the sets are shown in
alternates between batches, so neither the letter "A" nor being shown first can win on its own.
"""
from __future__ import annotations

import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .personas import batches

CODENAMES = ["Harbor", "Orchid", "Granite", "Juniper", "Comet", "Willow", "Saffron", "Cobalt"]
SCORE_KEYS = ["appeal", "clarity", "trust", "intent"]
SCORE_HELP = ("appeal = how much it grabs/pleases you; clarity = how easy it is to understand; "
              "trust = how credible/trustworthy it feels; intent = how likely you would act on it "
              "(tap, try, buy, follow - whatever the content asks for). All 1-10.")


def pick_codenames(seed: int) -> dict[str, str]:
    a, b = random.Random(seed + 7).sample(CODENAMES, 2)
    return {"A": a, "B": b}


def persona_card(p: dict) -> str:
    return (f"[id {p['id']}] {p['name']}, {p['age']}, {p['gender']}, {p['occupation']}, {p['location']} | "
            f"segment: {p['segment']} | MBTI {p['mbti']} | default stance: {p['stance']} | "
            f"mood bias {p['sentiment_bias']:+.1f} | {p['persona']}")


# ---------------------------------------------------------------- 1. read sets

def read_sets(llm, sets: dict[str, list[Path]], workers: int) -> dict[str, dict]:
    def run(item):
        key, imgs = item
        n = len(imgs)
        schema = {"type": "object", "additionalProperties": False, "required": ["images", "set_summary"],
                  "properties": {
                      "images": {"type": "array", "minItems": n, "maxItems": n, "items": {
                          "type": "object", "additionalProperties": False,
                          "required": ["index", "description", "visible_text"],
                          "properties": {"index": {"type": "integer"},
                                         "description": {"type": "string"},
                                         "visible_text": {"type": "string"}}}},
                      "set_summary": {"type": "string"}}}
        prompt = (f"{n} images are attached, in order (index 1..{n}). For each image give a factual description "
                  "(layout, colours, people/objects, mood, call to action) in 2-3 sentences and copy any visible text "
                  "exactly. Do not judge quality. Then give a 2-sentence factual summary of the set as a whole. "
                  "Return JSON only.")
        return key, llm.call(prompt, schema, images=imgs, tag=f"read_set_{key}")

    with ThreadPoolExecutor(max_workers=workers) as ex:
        return dict(ex.map(run, sets.items()))


# ---------------------------------------------------------------- 2/4. polls

def _poll_schema(ids: list[int], n_first: int, n_second: int) -> dict:
    scores = {"type": "object", "additionalProperties": False, "required": SCORE_KEYS,
              "properties": {k: {"type": "integer", "minimum": 1, "maximum": 10} for k in SCORE_KEYS}}
    item = {"type": "object", "additionalProperties": False,
            "required": ["persona_id", "scores_first", "scores_second", "preferred",
                         "favourite_first", "favourite_second", "reason", "would_post", "post_text"],
            "properties": {
                "persona_id": {"type": "integer", "enum": ids},
                "scores_first": scores, "scores_second": scores,
                "preferred": {"type": "string", "enum": ["first", "second", "none"]},
                "favourite_first": {"type": "integer", "minimum": 1, "maximum": n_first},
                "favourite_second": {"type": "integer", "minimum": 1, "maximum": n_second},
                "reason": {"type": "string"},
                "would_post": {"type": "boolean"},
                "post_text": {"type": "string"}}}
    return {"type": "object", "additionalProperties": False, "required": ["responses"],
            "properties": {"responses": {"type": "array", "minItems": len(ids), "maxItems": len(ids),
                                         "items": item}}}


def poll(llm, people: list[dict], sets: dict[str, list[Path]], names: dict[str, str], brief: str,
         batch_size: int, workers: int, label: str, feed_notes: dict[int, str] | None = None,
         seed: int = 0, _retry: bool = False, offset: int = 0) -> list[dict]:
    """Every persona rates both sets. Order alternates per batch to cancel position bias."""
    groups = batches(people, batch_size)

    def run(ig):
        i, group = ig
        order = ["A", "B"] if (i + offset) % 2 == 0 else ["B", "A"]
        first, second = order
        n1, n2 = len(sets[first]), len(sets[second])
        # shuffle image order inside each set per batch, so "last image seen" can't win by position
        rng = random.Random(f"{seed}-{label}-{i}")
        perm = {k: rng.sample(range(len(sets[k])), len(sets[k])) for k in (first, second)}
        imgs = [sets[first][j] for j in perm[first]] + [sets[second][j] for j in perm[second]]
        ids = [p["id"] for p in group]
        cards = []
        for p in group:
            c = persona_card(p)
            if feed_notes and feed_notes.get(p["id"]):
                c += f"\n    What this person saw others say: {feed_notes[p['id']]}"
            cards.append(c)
        prompt = (
            "You are simulating real people reacting to content. Answer separately for EACH person below, "
            "fully in character. People differ: some love it, some dislike it, many do not care. Do not make "
            "everyone agree, and do not be nicer than the person would be.\n\n"
            f"CONTEXT:\n{brief}\n\n"
            f"ATTACHED IMAGES: images 1-{n1} are the set called '{names[first]}' (call it FIRST). "
            f"Images {n1 + 1}-{n1 + n2} are the set called '{names[second]}' (call it SECOND).\n\n"
            f"For each person: score both sets ({SCORE_HELP}); say which set they prefer overall "
            "('first', 'second' or 'none'); pick their favourite image inside each set (1-based within that set); "
            "give their honest reason in their own voice (1-2 sentences, name the set by its name); "
            "would_post = would they bother to post about it; post_text = the short post they would write "
            "(empty string if would_post is false).\n\n"
            "PEOPLE:\n" + "\n".join(cards) + "\n\nReturn JSON only."
        )
        out = llm.call(prompt, _poll_schema(ids, n1, n2), images=imgs, tag=f"{label}_b{i + 1}")
        rows = []
        by_id = {p["id"]: p for p in group}
        for r in out["responses"]:
            if r["persona_id"] not in by_id:
                continue
            pref = {"first": first, "second": second}.get(r["preferred"], "none")
            shown = {first: r["favourite_first"], second: r["favourite_second"]}
            rows.append({
                "persona_id": r["persona_id"], "order": "".join(order), "preferred": pref,
                "scores": {first: r["scores_first"], second: r["scores_second"]},
                # map the shown position back to the image's real number in its folder
                "favourite": {k: perm[k][min(max(v, 1), len(perm[k])) - 1] + 1 for k, v in shown.items()},
                "favourite_shown_position": shown,
                "image_order_shown": {k: [j + 1 for j in perm[k]] for k in perm},
                "reason": r["reason"], "would_post": r["would_post"], "post_text": r["post_text"]})
        return rows

    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(run, enumerate(groups)))
    rows = [r for rs in results for r in rs]
    # one answer per persona (a model might duplicate or skip an id)
    seen, uniq = set(), []
    for r in rows:
        if r["persona_id"] not in seen:
            seen.add(r["persona_id"])
            uniq.append(r)
    missing = [p for p in people if p["id"] not in seen]
    if missing and not _retry:
        # keep the alternating order balanced by offsetting batch numbers
        uniq += poll(llm, missing, sets, names, brief, batch_size, workers, label + "_retry",
                     feed_notes, seed=seed, _retry=True, offset=len(groups))
    return uniq


# ---------------------------------------------------------------- 3. social world

class World:
    def __init__(self, people: list[dict], follows: dict[int, list[int]], names: dict[str, str], seed: int):
        self.people = {p["id"]: p for p in people}
        self.follows = follows
        self.names = names
        self.rng = random.Random(seed + 11)
        self.posts: list[dict] = []
        self.preference: dict[int, str] = {}
        self.reasons: dict[int, str] = {}
        self.events: list[dict] = []

    def add_post(self, author: int, text: str, rnd: int, kind: str = "post", parent: int | None = None) -> int:
        pid = len(self.posts)
        self.posts.append({"id": pid, "author": author, "round": rnd, "text": text.strip(), "kind": kind,
                           "parent": parent, "likes": set(), "reposts": set(), "comments": []})
        return pid

    def seed_from_poll(self, rows: list[dict]) -> None:
        for r in rows:
            self.preference[r["persona_id"]] = r["preferred"]
            self.reasons[r["persona_id"]] = r["reason"]
            if r["would_post"] and r["post_text"].strip():
                self.add_post(r["persona_id"], r["post_text"], 0)

    def activate(self, min_frac: float, max_frac: float) -> list[int]:
        """MiroFish rule: target count drawn per round; each agent is a candidate with p = activity_level."""
        n = len(self.people)
        target = max(1, int(self.rng.uniform(min_frac, max_frac) * n))
        candidates = [pid for pid, p in self.people.items() if self.rng.random() < p["activity_level"]]
        return sorted(self.rng.sample(candidates, min(target, len(candidates))))

    def _score(self, post: dict) -> float:
        return len(post["likes"]) + 2 * len(post["reposts"]) + 1.5 * len(post["comments"])

    def feed(self, pid: int, size: int = 8) -> list[dict]:
        """Followed accounts first (newest first), then the most engaged posts overall."""
        followed = set(self.follows.get(pid, []))
        reposted = {p["id"] for p in self.posts if p["reposts"] & followed}
        own = [p for p in self.posts if p["author"] != pid and p["kind"] == "post"]
        from_follows = sorted([p for p in own if p["author"] in followed or p["id"] in reposted],
                              key=lambda p: -p["id"])
        trending = sorted(own, key=lambda p: (-self._score(p), -p["id"]))
        # always show at least one post from someone who prefers the other set (if any exists),
        # so the feed is not an echo chamber of the reader's own view
        mine = self.preference.get(pid, "none")
        other_side = [p for p in trending if self.preference.get(p["author"], "none") not in (mine, "none")]
        out, seen = [], set()
        for p in other_side[:1] + from_follows[: size // 2 + 1] + trending:
            if p["id"] not in seen:
                seen.add(p["id"])
                out.append(p)
            if len(out) >= size:
                break
        return out

    def render_post(self, p: dict) -> str:
        a = self.people[p["author"]]
        s = (f"  #{p['id']} {a['name']} ({a['segment']}, {a['follower_count']} followers): \"{p['text']}\" "
             f"[{len(p['likes'])} likes, {len(p['reposts'])} reposts]")
        for c in p["comments"][-3:]:
            s += f"\n      reply by {self.people[c['author']]['name']}: \"{c['text']}\""
        return s

    def apply(self, pid: int, action: dict, rnd: int) -> None:
        t = action["type"]
        target = action.get("post_id")
        text = (action.get("text") or "").strip()
        valid = target is not None and 0 <= target < len(self.posts)
        if t == "create_post" and text:
            self.add_post(pid, text, rnd)
        elif t == "comment" and valid and text:
            self.posts[target]["comments"].append({"author": pid, "text": text, "round": rnd})
        elif t == "like" and valid:
            self.posts[target]["likes"].add(pid)
        elif t == "repost" and valid:
            self.posts[target]["reposts"].add(pid)
        else:
            t = "do_nothing"
        self.events.append({"round": rnd, "agent": pid, "type": t, "post_id": target if valid else None,
                            "text": text})

    def notes_for(self, pid: int, max_posts: int = 4) -> str:
        items = self.feed(pid, max_posts)
        return " | ".join(f"{self.people[p['author']]['name']}: \"{p['text'][:160]}\"" for p in items)

    def posts_export(self) -> list[dict]:
        return [{**p, "likes": sorted(p["likes"]), "reposts": sorted(p["reposts"]),
                 "author_name": self.people[p["author"]]["name"]} for p in self.posts]


def _round_schema(ids: list[int], names: list[str]) -> dict:
    action = {"type": "object", "additionalProperties": False, "required": ["type", "post_id", "text"],
              "properties": {"type": {"type": "string",
                                      "enum": ["create_post", "comment", "like", "repost", "do_nothing"]},
                             "post_id": {"type": ["integer", "null"]},
                             "text": {"type": ["string", "null"]}}}
    item = {"type": "object", "additionalProperties": False,
            "required": ["persona_id", "actions", "current_preference"],
            "properties": {"persona_id": {"type": "integer", "enum": ids},
                           "actions": {"type": "array", "minItems": 1, "maxItems": 2, "items": action},
                           "current_preference": {"type": "string", "enum": names + ["none"]}}}
    return {"type": "object", "additionalProperties": False, "required": ["agents"],
            "properties": {"agents": {"type": "array", "minItems": len(ids), "maxItems": len(ids), "items": item}}}


def social_round(llm, world: World, rnd: int, captions: dict[str, dict], brief: str, batch_size: int,
                 workers: int, min_frac: float, max_frac: float, sets: dict[str, list[Path]] | None) -> dict:
    active = world.activate(min_frac, max_frac)
    if not active:
        return {"round": rnd, "active": 0}
    names = world.names
    rev = {v: k for k, v in names.items()}
    set_text = "\n".join(
        f"Set '{names[k]}': {captions[k]['set_summary']} Images: " +
        " ".join(f"({i['index']}) {i['description']}" for i in captions[k]["images"])
        for k in ["A", "B"])
    feeds = {pid: world.feed(pid) for pid in active}

    def run(ig):
        i, group = ig
        ids = group
        blocks = []
        for pid in group:
            p = world.people[pid]
            fd = "\n".join(world.render_post(x) for x in feeds[pid]) or "  (feed is empty)"
            pref = world.preference.get(pid, "none")
            pref_name = names.get(pref, "none")
            own = world.reasons.get(pid, "")
            blocks.append(f"{persona_card(p)}\n  currently prefers: {pref_name}"
                          f"{chr(10) + '  their own first reaction: ' + chr(34) + own + chr(34) if own else ''}"
                          f"\n  FEED:\n{fd}")
        imgs, img_note = [], ""
        if sets:
            imgs = sets["A"] + sets["B"]
            img_note = (f"\nAttached images: 1-{len(sets['A'])} are '{names['A']}', the rest are '{names['B']}'.\n")
        prompt = (
            "You are simulating people scrolling a social feed where two sets of visuals are being discussed. "
            "For EACH person below, decide independently what they realistically do this round (1-2 actions). "
            "Treat each person separately: do not make them echo each other. Realistic mix: many scroll past "
            "(do_nothing) or like; a minority reply; a few write their own post, especially opinionated or "
            "high-activity people with something new to say. Someone who disagrees with a post they see is more "
            "likely to reply or push back than to like it. A person can be persuaded by a good point, but only "
            "change their preference if it would genuinely move someone like them; stay consistent with their "
            "own first reaction otherwise. Keep text short and in their voice.\n\n"
            f"CONTEXT:\n{brief}\n\nTHE TWO SETS (factual descriptions):\n{set_text}\n{img_note}\n"
            "Actions: create_post(text) | comment(post_id, text) | like(post_id) | repost(post_id) | do_nothing. "
            "Use post ids exactly as shown with '#'. Use null for unused fields.\n\n"
            "PEOPLE:\n" + "\n\n".join(blocks) + "\n\nReturn JSON only."
        )
        out = llm.call(prompt, _round_schema(ids, [names["A"], names["B"]]), images=imgs,
                       tag=f"round{rnd}_b{i + 1}")
        return out["agents"]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(run, enumerate(batches(active, batch_size))))
    switched = 0
    for agents in results:
        for a in agents:
            pid = a["persona_id"]
            if pid not in world.people:
                continue
            for act in a["actions"]:
                world.apply(pid, act, rnd)
            new = rev.get(a["current_preference"], "none")
            if world.preference.get(pid, "none") != new:
                switched += 1
            world.preference[pid] = new
    return {"round": rnd, "active": len(active), "switched": switched}
