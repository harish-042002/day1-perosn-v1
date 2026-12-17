# minifish: a swarm A/B test for two sets of images

About **57 simulated people (70% female by default)** look at **image set A** and **image set B**. They score
both sets, discuss them in a small social feed, then vote again. You get a report showing every persona, every
answer, and the maths behind the verdict.

It runs on your **Codex CLI login** (ChatGPT plan, cheapest model `gpt-6-luna` by default), so no API key is
needed. It uses only the Python standard library (3.11+).

## Quickest way: let Claude do it

Open **Claude Code** (the desktop app's Code tab, or the `claude` CLI) and paste:

> https://github.com/harish-042002/day1-perosn-v1 — set this up and run it for me

Claude reads [`CLAUDE.md`](CLAUDE.md), clones the repo, checks your machine, and then asks for:
- your set A and set B images;
- the audience;
- what you want to learn;
- whether to keep 57 people at 70% female.

It runs the test and opens the report. The only thing you have to do yourself is `codex login`, once.

## By hand

```bash
git clone https://github.com/harish-042002/day1-perosn-v1.git && cd day1-perosn-v1
python3 -m minifish check --a samples/A --b samples/B   # Python, Codex CLI, login, model
# put 1-12 images per set in inputs/A and inputs/B, and write brief.md (copy brief.example.md)
python3 -m minifish check                               # must print READY
python3 -m minifish run                                 # ~10-12 min, ~40 model calls
open runs/<timestamp>/report.html
```

Options:

| Option | Default | Meaning |
|---|---|---|
| `--a`, `--b` | `inputs/A`, `inputs/B` | image folders (png/jpg/jpeg/webp/gif, up to 12 each) |
| `--brief` | `brief.md` | who the audience is and what you want to learn |
| `--agents` | `57` | number of simulated people |
| `--gender-mix` | `female:70,male:30` | percentages, dealt out exactly (57 → 40 female, 17 male) |
| `--rounds` | `3` | social feed rounds between the two polls |
| `--model` | `gpt-6-luna` | any Codex model your account has |
| `--personas` | – | reuse `personas.json` from an earlier run (same people) |
| `--seed` | `42` | change it to test how stable a result is |
| `--backend mock` | – | full pipeline with fake answers, no model calls |

`python3 -m minifish html runs/<timestamp>` rebuilds the HTML report for an existing run.

An example output, from 50 people on the synthetic sample images, is in [`examples/sample_run/`](examples/sample_run).
Open `report.html` in a browser.

## How a run works

1. **Read the sets.** The model describes each image factually and copies its text.
2. **Plan segments.** The brief is split into 4–6 audience segments, each with a share.
3. **Personas.** People are generated in batches of 10. Each slot's segment and gender are fixed in code by exact count.
   Fields: name, age, job, location, bio, persona, MBTI, stance, activity level, sentiment bias, influence.
   A follow graph links them, weighted towards influential and same-segment people.
4. **First-impression poll.** Everyone sees **both sets as real images**, scores each 1–10 on appeal, clarity, trust and
   intent to act, picks a preferred set and a favourite image, and gives a reason.
5. **Feed rounds.** People are activated by their activity level. They see their feed (followed posts, trending posts,
   and at least one post from the other side), then like, reply, repost, post, or do nothing. They can change their mind.
6. **Final poll.** Everyone sees the images again, together with what their feed said, and votes again.
7. **Report.** Code computes:
   - the vote split;
   - the B win rate with a Wilson 95% interval;
   - paired score differences (B − A per person) with 95% intervals;
   - the verdict rule;
   - bias checks;
   - splits by gender and segment.

   The model only writes the narrative around those numbers.

Bias controls:
- Sets use neutral codenames in every prompt.
- Set order alternates between batches.
- Image order inside a set is shuffled per batch.
- The same people judge both sets.
- One person = one vote, with no weights.

## Cost and time

Each Codex call uses about 20–25k tokens of your plan (mostly Codex's own system prompt) and takes 20–30 s. A
57-person run makes about 40 calls, 3 at a time, so roughly 10–12 minutes. Each run's real numbers are in
`results.json` under `meta.llm`.

Codex is called with:
- no desktop notification;
- no saved sessions;
- a read-only sandbox;
- an empty working folder.

## Caveats

- One model plays every person. Treat this as a fast directional check before a real test, not as user research.
- One run is one sample. Re-run with `--personas <old run>/personas.json --seed 7` to see whether it holds.
- The images and the brief go to OpenAI through your Codex login. Don't include personal or customer data.

The ideas are from [MiroFish](https://github.com/666ghj/MiroFish); this is a small clean-room rewrite (no MiroFish code).
