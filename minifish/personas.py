"""Persona generation (MiroFish's profile + agent-config step, minus the knowledge graph).

One fixed population is generated from the audience brief and reused for both image sets,
so the image sets are the only thing that differs between A and B.
"""
from __future__ import annotations

import json
import math
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STANCES = ["supportive", "opposing", "neutral", "observer"]

AGE_BANDS = ["18-24", "25-34", "35-44", "45-54", "55-70"]
ENGAGEMENT = ["heavy, posts often", "casual, mostly scrolls", "sceptical, rarely engages",
              "enthusiast, early adopter", "pragmatic, cares about value"]


def _persona_schema(n: int) -> dict:
    item = {
        "type": "object", "additionalProperties": False,
        "required": ["name", "age", "gender", "occupation", "location", "segment", "bio", "persona",
                     "mbti", "stance", "activity_level", "sentiment_bias", "influence_weight"],
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "integer", "minimum": 16, "maximum": 90},
            "gender": {"type": "string", "description": "copy the slot's gender exactly"},
            "occupation": {"type": "string"},
            "location": {"type": "string"},
            "segment": {"type": "string", "description": "copy the slot's segment name exactly"},
            "bio": {"type": "string", "description": "one-line social profile bio"},
            "persona": {"type": "string", "description": "3-4 sentences: values, habits, taste, what annoys them"},
            "mbti": {"type": "string"},
            "stance": {"type": "string", "enum": STANCES},
            "activity_level": {"type": "number", "minimum": 0.05, "maximum": 1.0},
            "sentiment_bias": {"type": "number", "minimum": -1.0, "maximum": 1.0},
            "influence_weight": {"type": "number", "minimum": 0.3, "maximum": 3.0},
        },
    }
    return {"type": "object", "additionalProperties": False, "required": ["personas"],
            "properties": {"personas": {"type": "array", "minItems": n, "maxItems": n, "items": item}}}


SEGMENT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["segments"],
    "properties": {"segments": {"type": "array", "minItems": 4, "maxItems": 6, "items": {
        "type": "object", "additionalProperties": False, "required": ["name", "description", "share"],
        "properties": {"name": {"type": "string", "description": "1-3 words, Title Case, unique"},
                       "description": {"type": "string"},
                       "share": {"type": "number", "minimum": 0.05, "maximum": 0.6}}}}}}


def plan_segments(llm, brief: str) -> list[dict]:
    """One call: split the audience into 4-6 fixed segments, so every persona gets one of these labels."""
    prompt = ("Split this audience into 4-6 distinct, realistic segments that would react differently to "
              "visual content. Include at least one sceptical or disengaged segment. Give each a short name, "
              "a one-sentence description and its approximate share of the audience (shares sum to about 1).\n\n"
              f"AUDIENCE BRIEF:\n{brief}\n\nReturn JSON only.")
    segs = llm.call(prompt, SEGMENT_SCHEMA, tag="segments")["segments"]
    seen, out = set(), []
    for sg in segs:
        name = sg["name"].strip().title()
        if name.lower() not in seen:
            seen.add(name.lower())
            out.append({**sg, "name": name})
    return out


def _allocate(segments: list[dict], total: int) -> list[str]:
    """Largest-remainder split of `total` people across segments by share."""
    sh = [max(0.01, s["share"]) for s in segments]
    tot = sum(sh)
    raw = [total * x / tot for x in sh]
    counts = [int(r) for r in raw]
    for i in sorted(range(len(raw)), key=lambda i: -(raw[i] - counts[i]))[: total - sum(counts)]:
        counts[i] += 1
    return [s["name"] for s, c in zip(segments, counts) for _ in range(c)]


def parse_gender_mix(text: str) -> dict[str, float]:
    """'female:70,male:30' -> {'female': 70.0, 'male': 30.0}. Percentages; they are normalised if they don't sum to 100."""
    mix = {}
    for part in text.split(","):
        if part.strip():
            k, v = part.split(":")
            mix[k.strip().lower()] = float(v)
    if not mix or sum(mix.values()) <= 0:
        raise ValueError(f"bad --gender-mix {text!r}; use e.g. female:70,male:30")
    return mix


def _allocate_mix(mix: dict[str, float], total: int) -> list[str]:
    """Largest-remainder split of `total` people by percentage, e.g. 57 at female:70 -> 40 female, 17 male."""
    return _allocate([{"name": k, "share": v} for k, v in mix.items()], total)


def _slices(total: int, batch: int, rng: random.Random, segments: list[dict],
            gender_mix: dict[str, float]) -> list[list[tuple[str, str, str]]]:
    """Each persona slot is fixed in code: segment, gender, plus an age/engagement hint so batches don't clone.

    Segment and gender are dealt out by exact counts (largest remainder), then shuffled together,
    so the population always matches the requested mix instead of whatever the model feels like.
    """
    combos = [(a, e) for a in AGE_BANDS for e in ENGAGEMENT]
    rng.shuffle(combos)
    segs = _allocate(segments, total)
    rng.shuffle(segs)
    genders = _allocate_mix(gender_mix, total)
    rng.shuffle(genders)
    slots = [(segs[i], genders[i], f"age {combos[i % len(combos)][0]}, {combos[i % len(combos)][1]}")
             for i in range(total)]
    return [slots[i:i + batch] for i in range(0, total, batch)]


def generate_personas(llm, brief: str, total: int, batch: int, workers: int, seed: int,
                      segments: list[dict], gender_mix: dict[str, float]) -> list[dict]:
    rng = random.Random(seed)
    slices = _slices(total, batch, rng, segments, gender_mix)
    seg_text = "\n".join(f"- {s['name']}: {s['description']}" for s in segments)

    def run(idx_slots):
        idx, slots = idx_slots
        n = len(slots)
        hints = [f"segment '{sg}', {g} - {h}" for sg, g, h in slots]
        prompt = (
            "You are building a realistic, diverse simulated audience for a social-media style study.\n"
            f"AUDIENCE BRIEF:\n{brief}\n\n"
            f"AUDIENCE SEGMENTS:\n{seg_text}\n\n"
            f"Create exactly {n} distinct people who belong to this audience. Batch {idx + 1}.\n"
            "Each person must feel like a real individual, not a marketing archetype. Include sceptics and "
            "people who would ignore the content, not only fans.\n"
            "Slot hints (one per person, in order):\n" + "\n".join(f"{i + 1}. {h}" for i, h in enumerate(hints)) +
            "\n\nField guide: stance = default attitude to this kind of content; activity_level = how likely "
            "they act in any given hour (0.05-1); sentiment_bias = general negativity(-1)..positivity(+1); "
            "influence_weight = reach/influence among peers (0.3 small .. 3 large). Use names that fit the "
            "audience's location. Return JSON only."
        )
        got = llm.call(prompt, _persona_schema(n), tag=f"personas_b{idx + 1}")["personas"]
        for p, (sg, g, _) in zip(got, slots):
            p["segment"] = sg  # the label is fixed by the slot, never free text
            p["gender"] = g    # gender comes from --gender-mix, never from the model
        return got

    with ThreadPoolExecutor(max_workers=workers) as ex:
        batches = list(ex.map(run, enumerate(slices)))

    people = []
    for b in batches:
        people.extend(b)
    people = people[:total]
    for i, p in enumerate(people):
        p["id"] = i
        p["follower_count"] = int(50 * p["influence_weight"] ** 2 + rng.randint(0, 40))
    return people


def build_follow_graph(people: list[dict], seed: int, min_follow: int = 4, max_follow: int = 8) -> dict[int, list[int]]:
    """Each agent follows a few others; influential and same-segment people are more likely to be followed."""
    rng = random.Random(seed + 1)
    follows: dict[int, list[int]] = {}
    for p in people:
        k = min(len(people) - 1, rng.randint(min_follow, max_follow))
        others = [q for q in people if q["id"] != p["id"]]
        weights = [q["influence_weight"] * (2.0 if q["segment"].lower() == p["segment"].lower() else 1.0)
                   for q in others]
        chosen: set[int] = set()
        while len(chosen) < k:
            chosen.add(rng.choices(others, weights=weights, k=1)[0]["id"])
        follows[p["id"]] = sorted(chosen)
    return follows


def save(path: Path, people: list[dict], follows: dict[int, list[int]], segments: list[dict]) -> None:
    path.write_text(json.dumps({"segments": segments, "personas": people,
                                "follows": {str(k): v for k, v in follows.items()}},
                               indent=2, ensure_ascii=False))


def load(path: Path) -> tuple[list[dict], dict[int, list[int]], list[dict]]:
    d = json.loads(path.read_text())
    return d["personas"], {int(k): v for k, v in d["follows"].items()}, d.get("segments", [])


def batches(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)] if items else []


def n_batches(total: int, size: int) -> int:
    return math.ceil(total / size)
