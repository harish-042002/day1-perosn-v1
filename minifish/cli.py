"""minifish: a small MiroFish-style swarm test for comparing two image sets.

Usage:
  python3 -m minifish run --a images/setA --b images/setB --brief brief.md
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from . import personas as P
from . import report as R
from . import stages as S
from . import html_report as H
from .llm import make_backend

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
DEFAULT_BRIEF = ("Audience: adults in the UK aged 18-65 who use a health and habit-tracking phone app.\n"
                 "Question: which of the two image sets would make them more likely to engage (tap, try, act)?")


def list_images(d: str, max_images: int) -> list[Path]:
    p = Path(d)
    if not p.is_dir():
        sys.exit(f"not a folder: {d}")
    imgs = sorted(x for x in p.iterdir() if x.suffix.lower() in IMAGE_EXT)
    if not imgs:
        sys.exit(f"no images (.png/.jpg/.jpeg/.webp/.gif) in {d}")
    if len(imgs) > max_images:
        sys.exit(f"{d} has {len(imgs)} images; the limit is {max_images} (use --max-images to change)")
    return imgs


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def cmd_run(a) -> None:
    t0 = time.time()
    sets = {"A": list_images(a.a, a.max_images), "B": list_images(a.b, a.max_images)}
    brief = Path(a.brief).read_text().strip() if a.brief else DEFAULT_BRIEF
    out = Path(a.out or f"runs/{datetime.now():%Y%m%d_%H%M%S}")
    out.mkdir(parents=True, exist_ok=True)
    llm = make_backend(a.backend, a.model, a.effort, out / "calls" if a.save_calls else None, a.seed)
    names = S.pick_codenames(a.seed)
    log(f"run folder: {out}  | set A {len(sets['A'])} images, set B {len(sets['B'])} images | "
        f"{a.agents} agents, {a.rounds} rounds, backend {a.backend} ({a.model})")

    # 1. read the images
    log("reading image sets ...")
    captions = S.read_sets(llm, sets, a.workers)
    for k in sets:
        captions[k]["image_files"] = [p.name for p in sets[k]]
    (out / "image_descriptions.json").write_text(json.dumps(captions, indent=2, ensure_ascii=False))

    # 2. personas (reuse a saved population if given, so several runs share the same people)
    if a.personas:
        people, follows, segments = P.load(Path(a.personas))
        log(f"loaded {len(people)} personas from {a.personas}")
    else:
        segments = P.plan_segments(llm, brief)
        log("segments: " + ", ".join(s["name"] for s in segments))
        log(f"generating {a.agents} personas ...")
        mix = P.parse_gender_mix(a.gender_mix)
        log("gender mix: " + ", ".join(f"{k} {v:g}%" for k, v in mix.items()))
        people = P.generate_personas(llm, brief, a.agents, a.persona_batch, a.workers, a.seed, segments, mix)
        follows = P.build_follow_graph(people, a.seed)
    P.save(out / "personas.json", people, follows, segments)
    by_id = {p["id"]: p for p in people}

    # 3. first impressions, no social influence
    log("first-impression poll (everyone sees both sets) ...")
    first_rows = S.poll(llm, people, sets, names, brief, a.poll_batch, a.workers, "poll_first",
                        seed=a.seed)
    log(f"  got {len(first_rows)} of {len(people)} answers")

    # 4. social rounds
    world = S.World(people, follows, names, a.seed)
    world.seed_from_poll(first_rows)
    rounds = []
    for rnd in range(1, a.rounds + 1):
        r = S.social_round(llm, world, rnd, captions, brief, a.round_batch, a.workers,
                           a.min_active, a.max_active, sets if a.images_in_rounds else None)
        rounds.append(r)
        log(f"round {rnd}: {r['active']} active, {r.get('switched', 0)} changed preference, "
            f"{len(world.posts)} posts so far")

    # 5. final poll with what each person's feed showed them
    log("final poll ...")
    notes = {pid: world.notes_for(pid) for pid in by_id}
    final_rows = S.poll(llm, people, sets, names, brief, a.poll_batch, a.workers, "poll_final", notes,
                        seed=a.seed)

    # 6. stats + report
    first = R.poll_stats(first_rows, by_id)
    final = R.poll_stats(final_rows, by_id)
    v1, v2 = R.verdict(first), R.verdict(final)
    sw = R.switches(first_rows, final_rows)
    final_pref = {r["persona_id"]: r["preferred"] for r in final_rows}
    social = R.social_stats(world, final_pref)
    story = None
    if not a.no_narrative:
        log("writing report ...")
        try:
            story = R.narrative(llm, brief, captions, final, v2, final_rows, social, by_id)
        except Exception as e:  # numbers still stand without the narrative
            log(f"narrative failed, report has numbers only: {e}")
    meta = {"agents": len(people), "rounds": a.rounds, "model": a.model, "backend": a.backend, "seed": a.seed,
            "n_a": len(sets["A"]), "n_b": len(sets["B"]), "codenames": names,
            "set_a": str(Path(a.a).resolve()), "set_b": str(Path(a.b).resolve()),
            "llm": llm.stats.to_dict(), "wall_seconds": round(time.time() - t0), "brief": brief,
            "config": {"min_active": a.min_active, "max_active": a.max_active, "persona_batch": a.persona_batch,
                       "poll_batch": a.poll_batch, "round_batch": a.round_batch, "workers": a.workers,
                       "effort": a.effort, "min_follow": 4, "max_follow": 8, "gender_mix": a.gender_mix}}
    (out / "results.json").write_text(json.dumps({
        "meta": meta, "verdict_first": v1, "verdict_final": v2, "first_poll": first, "final_poll": final,
        "switches": sw, "rounds": rounds, "social": social, "narrative": story,
        "first_rows": first_rows, "final_rows": final_rows}, indent=2, ensure_ascii=False))
    (out / "posts.json").write_text(json.dumps(world.posts_export(), indent=2, ensure_ascii=False))
    (out / "events.json").write_text(json.dumps(world.events, indent=2, ensure_ascii=False))
    (out / "report.md").write_text(R.markdown(meta, captions, first, final, v1, v2, sw, rounds, social, story))
    log(f"done in {meta['wall_seconds']}s, {meta['llm']['calls']} model calls. Verdict: {v2}")
    html = H.build(out)
    log(f"report: {out / 'report.md'}  and  {html}")


def cmd_check(a) -> int:
    """Pre-flight for a new machine. Prints OK/FIX lines; exit code 0 only if a real run can start."""
    import json as _json
    import shutil
    import subprocess
    bad = 0

    def line(ok: bool, msg: str, fix: str = "") -> None:
        nonlocal bad
        print(("OK   " if ok else "FIX  ") + msg + ("" if ok or not fix else f"\n     -> {fix}"))
        bad += 0 if ok else 1

    line(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]} (need 3.11+)",
         "install Python 3.11 or newer, e.g. `brew install python@3.12`, and run with python3.12")
    codex = shutil.which("codex")
    line(bool(codex), "Codex CLI installed" + (f" ({codex})" if codex else ""),
         "install it: `npm install -g @openai/codex` (needs Node 18+)")
    if codex:
        st = subprocess.run(["codex", "login", "status"], capture_output=True, text=True)
        out = (st.stdout + st.stderr).strip()
        line(st.returncode == 0 and "logged in" in out.lower(), f"Codex login: {out or 'unknown'}",
             "run `codex login` in a terminal and sign in with your ChatGPT account")
        cache = Path.home() / ".codex" / "models_cache.json"
        if cache.exists():
            try:
                slugs = [m.get("slug") for m in _json.loads(cache.read_text()).get("models", [])]
                line(a.model in slugs, f"model {a.model} available to this account",
                     f"pick one of: {', '.join(s for s in slugs if s)[:300]} and pass --model <name>")
            except Exception:
                print(f"?    could not read {cache}; the model is checked on the first call instead")
        else:
            print("?    Codex model list not cached yet; the model is checked on the first call")
    for key, d in (("A", a.a), ("B", a.b)):
        p = Path(d)
        imgs = sorted(x.name for x in p.iterdir() if x.suffix.lower() in IMAGE_EXT) if p.is_dir() else []
        line(1 <= len(imgs) <= 12, f"set {key}: {len(imgs)} image(s) in {d}" + (f" ({', '.join(imgs[:12])})" if imgs else ""),
             f"put 1-12 images (.png/.jpg/.jpeg/.webp/.gif) for set {key} in {d}")
    print("READY" if bad == 0 else f"{bad} thing(s) to fix before running")
    return 0 if bad == 0 else 1


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="minifish", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="compare image set A against image set B")
    r.add_argument("--a", default="inputs/A", help="folder with set A images (default inputs/A)")
    r.add_argument("--b", default="inputs/B", help="folder with set B images (default inputs/B)")
    r.add_argument("--brief", default="brief.md" if Path("brief.md").exists() else None,
                   help="text file: who the audience is and what you want to learn (default brief.md if present)")
    r.add_argument("--agents", type=int, default=57, help="number of simulated people (default 57)")
    r.add_argument("--gender-mix", default="female:70,male:30",
                   help="percentages, e.g. female:70,male:30 (default) or female:50,male:45,non-binary:5")
    r.add_argument("--rounds", type=int, default=3, help="social feed rounds between the two polls")
    r.add_argument("--personas", help="reuse personas.json from an earlier run (same population)")
    r.add_argument("--out", help="run folder (default runs/<timestamp>)")
    r.add_argument("--backend", default="codex", choices=["codex", "mock"])
    r.add_argument("--model", default="gpt-6-luna")
    r.add_argument("--effort", default="low", choices=["low", "medium", "high"])
    r.add_argument("--workers", type=int, default=3, help="parallel model calls")
    r.add_argument("--persona-batch", type=int, default=10)
    r.add_argument("--poll-batch", type=int, default=5, help="people per poll call (images attached)")
    r.add_argument("--round-batch", type=int, default=10, help="people per feed-round call")
    r.add_argument("--min-active", type=float, default=0.3, help="min share of agents active per round")
    r.add_argument("--max-active", type=float, default=0.6, help="max share of agents active per round")
    r.add_argument("--images-in-rounds", action="store_true", help="also attach images in feed rounds")
    r.add_argument("--max-images", type=int, default=12)
    r.add_argument("--seed", type=int, default=42)
    r.add_argument("--no-narrative", action="store_true")
    r.add_argument("--save-calls", action="store_true", help="save every prompt/response under calls/")
    c = sub.add_parser("check", help="check Python, Codex CLI login, model and input folders before a run")
    c.add_argument("--a", default="inputs/A")
    c.add_argument("--b", default="inputs/B")
    c.add_argument("--model", default="gpt-6-luna")
    h = sub.add_parser("html", help="(re)build report.html for an existing run folder")
    h.add_argument("run", help="run folder, e.g. runs/20261217_211146")
    h.add_argument("--brief", help="brief file, for runs made before the brief was stored")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        cmd_run(a)
    elif a.cmd == "check":
        sys.exit(cmd_check(a))
    elif a.cmd == "html":
        brief = Path(a.brief).read_text().strip() if a.brief else None
        print(H.build(Path(a.run), brief))


if __name__ == "__main__":
    main()
