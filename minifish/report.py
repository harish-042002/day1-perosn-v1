"""Numbers are computed in code; the model only writes the narrative around them."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from .stages import SCORE_KEYS


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 3), round(c + h, 3))


def mean_ci(xs: list[float]) -> dict:
    n = len(xs)
    if n == 0:
        return {"mean": None, "lo": None, "hi": None, "n": 0}
    m = sum(xs) / n
    if n < 2:
        return {"mean": round(m, 2), "lo": None, "hi": None, "n": n}
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    h = 1.96 * sd / math.sqrt(n)
    return {"mean": round(m, 2), "lo": round(m - h, 2), "hi": round(m + h, 2), "n": n}


def poll_stats(rows: list[dict], people: dict[int, dict]) -> dict:
    prefs = Counter(r["preferred"] for r in rows)
    decided = prefs["A"] + prefs["B"]
    out = {
        "respondents": len(rows),
        "preferred": {"A": prefs["A"], "B": prefs["B"], "none": prefs["none"]},
        "B_win_rate_among_decided": round(prefs["B"] / decided, 3) if decided else None,
        "B_win_rate_95ci": wilson(prefs["B"], decided),
        "scores": {}, "paired_diff_B_minus_A": {},
    }
    for k in SCORE_KEYS:
        a = [r["scores"]["A"][k] for r in rows]
        b = [r["scores"]["B"][k] for r in rows]
        out["scores"][k] = {"A": mean_ci(a), "B": mean_ci(b)}
        out["paired_diff_B_minus_A"][k] = mean_ci([y - x for x, y in zip(a, b)])
    # position bias check: how often the set shown first won
    first_wins = sum(1 for r in rows if r["preferred"] != "none" and r["preferred"] == r["order"][0])
    out["shown_first_won"] = {"count": first_wins, "of_decided": decided,
                              "rate": round(first_wins / decided, 3) if decided else None}
    out["favourite_image"] = {s: dict(sorted(Counter(r["favourite"][s] for r in rows).items())) for s in ["A", "B"]}
    # was the favourite just the image shown last (or first) inside its set?
    pos = {"first": 0, "last": 0, "middle": 0}
    for r in rows:
        for s in ["A", "B"]:
            n = len(r.get("image_order_shown", {}).get(s, []))
            v = r.get("favourite_shown_position", {}).get(s)
            if not n or v is None or n < 2:
                continue
            pos["first" if v == 1 else "last" if v == n else "middle"] += 1
    out["favourite_shown_position"] = pos
    seg = defaultdict(Counter)
    stance = defaultdict(Counter)
    gender = defaultdict(Counter)
    for r in rows:
        p = people[r["persona_id"]]
        seg[p["segment"]][r["preferred"]] += 1
        stance[p["stance"]][r["preferred"]] += 1
        gender[p["gender"]][r["preferred"]] += 1
    out["by_gender"] = {k: dict(v) for k, v in gender.items()}
    out["by_segment"] = {k: dict(v) for k, v in sorted(seg.items(), key=lambda kv: -sum(kv[1].values()))}
    out["by_stance"] = {k: dict(v) for k, v in stance.items()}
    return out


def verdict(stats: dict) -> str:
    lo, hi = stats["B_win_rate_95ci"]
    intent = stats["paired_diff_B_minus_A"]["intent"]
    appeal = stats["paired_diff_B_minus_A"]["appeal"]
    def excl0(d):
        return d["lo"] is not None and (d["lo"] > 0 or d["hi"] < 0)
    if lo > 0.5 and (excl0(intent) or excl0(appeal)):
        return "B clearly preferred"
    if hi < 0.5 and (excl0(intent) or excl0(appeal)):
        return "A clearly preferred"
    wr = stats["B_win_rate_among_decided"]
    if wr is None:
        return "no preference expressed"
    if wr > 0.55:
        return "leans B (not conclusive)"
    if wr < 0.45:
        return "leans A (not conclusive)"
    return "no clear difference"


def switches(first: list[dict], final: list[dict]) -> dict:
    f = {r["persona_id"]: r["preferred"] for r in first}
    c = Counter()
    for r in final:
        a, b = f.get(r["persona_id"]), r["preferred"]
        if a is not None and a != b:
            c[f"{a}->{b}"] += 1
    return dict(c)


def social_stats(world, final_pref: dict[int, str]) -> dict:
    ev = Counter(e["type"] for e in world.events)
    by_side = defaultdict(lambda: {"posts": 0, "likes": 0, "reposts": 0, "comments": 0})
    for p in world.posts:
        side = final_pref.get(p["author"], "none")
        s = by_side[side]
        s["posts"] += 1
        s["likes"] += len(p["likes"])
        s["reposts"] += len(p["reposts"])
        s["comments"] += len(p["comments"])
    top = sorted(world.posts, key=lambda p: -(len(p["likes"]) + 2 * len(p["reposts"]) + 1.5 * len(p["comments"])))[:6]
    return {"actions": dict(ev), "engagement_by_author_final_preference": dict(by_side),
            "top_posts": [{"id": p["id"], "author": world.people[p["author"]]["name"],
                           "author_prefers": final_pref.get(p["author"], "none"), "text": p["text"],
                           "likes": len(p["likes"]), "reposts": len(p["reposts"]),
                           "comments": len(p["comments"])} for p in top]}


NARRATIVE_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["headline", "why_people_chose_A", "why_people_chose_B", "segment_notes",
                 "what_the_discussion_did", "suggestions"],
    "properties": {
        "headline": {"type": "string"},
        "why_people_chose_A": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "why_people_chose_B": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "segment_notes": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "what_the_discussion_did": {"type": "string"},
        "suggestions": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
    }}


def narrative(llm, brief: str, captions: dict, final_stats: dict, verdict_text: str,
              final_rows: list[dict], social: dict, people: dict) -> dict:
    def reasons(side):
        rs = [f"{people[r['persona_id']]['segment']}: {r['reason']}" for r in final_rows if r["preferred"] == side]
        return "\n".join(f"- {x}" for x in rs[:15]) or "- (none)"
    import json
    prompt = (
        "You are the analyst for a simulated audience test of two image sets, A and B. The numbers below are "
        "final and were computed in code: do not change them, do not invent new numbers, and do not overstate "
        "certainty beyond the verdict.\n\n"
        f"CONTEXT:\n{brief}\n\nSET A: {captions['A']['set_summary']}\nSET B: {captions['B']['set_summary']}\n\n"
        f"VERDICT (computed): {verdict_text}\n\nFINAL POLL STATS:\n{json.dumps(final_stats, indent=1)}\n\n"
        f"SOCIAL FEED STATS:\n{json.dumps(social, indent=1)}\n\n"
        f"REASONS GIVEN BY PEOPLE WHO PREFERRED A:\n{reasons('A')}\n\n"
        f"REASONS GIVEN BY PEOPLE WHO PREFERRED B:\n{reasons('B')}\n\n"
        "Write: a one-sentence headline; the main recurring reasons each side was chosen; notable segment "
        "differences; what the feed discussion changed (if anything); concrete design suggestions. Return JSON only."
    )
    return llm.call(prompt, NARRATIVE_SCHEMA, tag="report")


def _fmt_ci(d: dict) -> str:
    if d["mean"] is None:
        return "-"
    if d["lo"] is None:
        return f"{d['mean']}"
    return f"{d['mean']} ({d['lo']} to {d['hi']})"


def markdown(meta: dict, captions: dict, first: dict, final: dict, verdict_first: str, verdict_final: str,
             sw: dict, rounds: list[dict], social: dict, story: dict | None) -> str:
    L = []
    L.append(f"# minifish A/B result: {verdict_final}\n")
    if story:
        L.append(f"**{story['headline']}**\n")
    L.append(f"- Agents: {meta['agents']} | social rounds: {meta['rounds']} | model: {meta['model']} "
             f"({meta['backend']}) | seed: {meta['seed']}")
    L.append(f"- Set A: {meta['n_a']} images ({meta['codenames']['A']} during the run) | "
             f"Set B: {meta['n_b']} images ({meta['codenames']['B']} during the run)")
    L.append(f"- Model calls: {meta['llm']['calls']} ({meta['llm']['failures']} failed attempts) | "
             f"wall time: {meta['wall_seconds']}s\n")

    def poll_table(title, s, v):
        L.append(f"## {title}: {v}\n")
        p = s["preferred"]
        lo, hi = s["B_win_rate_95ci"]
        L.append(f"Preferred A: **{p['A']}** · Preferred B: **{p['B']}** · No preference: {p['none']}  ")
        if s["B_win_rate_among_decided"] is not None:
            L.append(f"B win rate among those who chose: {s['B_win_rate_among_decided']:.0%} "
                     f"(95% CI {lo:.0%} to {hi:.0%})\n")
        L.append("| Score (1-10) | A | B | B minus A (paired) |\n|---|---|---|---|")
        for k in SCORE_KEYS:
            L.append(f"| {k} | {_fmt_ci(s['scores'][k]['A'])} | {_fmt_ci(s['scores'][k]['B'])} | "
                     f"{_fmt_ci(s['paired_diff_B_minus_A'][k])} |")
        fw = s["shown_first_won"]
        if fw["rate"] is not None:
            L.append(f"\nPosition check: the set shown first won {fw['count']} of {fw['of_decided']} "
                     f"({fw['rate']:.0%}). Near 50% means order did not drive the result.\n")

    poll_table("First impressions (independent, before any discussion)", first, verdict_first)
    poll_table("After the social feed rounds", final, verdict_final)

    L.append("## Opinion movement\n")
    L.append("Switches between first and final poll: " + (", ".join(f"{k}: {v}" for k, v in sw.items()) or "none"))
    L.append("\n| Round | Active agents | Changed preference during round |\n|---|---|---|")
    for r in rounds:
        L.append(f"| {r['round']} | {r['active']} | {r.get('switched', 0)} |")
    L.append("")

    L.append("## Favourite image inside each set (final poll)\n")
    fp = final.get("favourite_shown_position", {})
    if sum(fp.values()):
        L.append(f"Image order was shuffled per batch. Favourite was the image shown first {fp['first']}x, "
                 f"last {fp['last']}x, in between {fp['middle']}x.  ")
    for s in ["A", "B"]:
        fav = final["favourite_image"][s]
        L.append(f"- Set {s}: " + ", ".join(f"image {k} ({captions[s]['image_files'][int(k) - 1]}): {v}"
                                          for k, v in fav.items() if 0 < int(k) <= len(captions[s]['image_files'])))
    L.append("")

    L.append("## By gender (final poll)\n\n| Gender | A | B | none |\n|---|---|---|---|")
    for g, c in final.get("by_gender", {}).items():
        L.append(f"| {g} | {c.get('A', 0)} | {c.get('B', 0)} | {c.get('none', 0)} |")
    L.append("")
    L.append("## By segment (final poll)\n\n| Segment | A | B | none |\n|---|---|---|---|")
    for seg, c in final["by_segment"].items():
        L.append(f"| {seg} | {c.get('A', 0)} | {c.get('B', 0)} | {c.get('none', 0)} |")
    L.append("")

    if story:
        L.append("## Why people chose A\n" + ("\n".join(f"- {x}" for x in story["why_people_chose_A"])
                                             or "- Nobody chose A.") + "\n")
        L.append("## Why people chose B\n" + ("\n".join(f"- {x}" for x in story["why_people_chose_B"])
                                             or "- Nobody chose B.") + "\n")
        if story["segment_notes"]:
            L.append("## Segment notes\n" + "\n".join(f"- {x}" for x in story["segment_notes"]) + "\n")
        L.append("## What the discussion did\n" + story["what_the_discussion_did"] + "\n")
        L.append("## Suggestions\n" + "\n".join(f"- {x}" for x in story["suggestions"]) + "\n")

    L.append("## Most engaged posts\n")
    for p in social["top_posts"]:
        L.append(f"- #{p['id']} {p['author']} (prefers {p['author_prefers']}): \"{p['text']}\" "
                 f"[{p['likes']} likes, {p['reposts']} reposts, {p['comments']} replies]")
    L.append("\n## Caveats\n")
    L.append("- These are simulated people played by one language model, not real users. Treat this as a fast "
             "directional check before a real test, not as a substitute for one.")
    L.append("- One run is one sample. Re-run with a different --seed (same --personas file) to see how stable it is.")
    L.append("- During the feed rounds agents read factual descriptions of the images; both polls show the real images.")
    return "\n".join(L) + "\n"
