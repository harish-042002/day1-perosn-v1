# CLAUDE.md: how to set up and run this tool for the user

This repo is **minifish**, a small swarm simulation. About 57 simulated people (70% female by default) look at
**image set A** and **image set B**, vote, discuss in a mini social feed, and vote again. The tool then writes
`report.html`, which shows every persona, every answer and the formulas behind the verdict.

The person who pasted this repo link probably just wants a result. Do the setup for them, ask only the
questions below, and keep the language plain.

## 0. Where this works

It needs a real computer with a shell: Claude Code (the desktop app's Code tab, or the `claude` CLI) on
macOS or Linux, or Windows with WSL. It cannot run inside a plain claude.ai chat. If you are in a plain chat,
tell the user to open this repo in Claude Code instead.

It uses only the Python standard library. Nothing needs `pip install`.

## 1. Get the code

If you are not already inside a clone:

```bash
git clone https://github.com/harish-042002/day1-perosn-v1.git
cd day1-perosn-v1
```

## 2. Check the machine

```bash
python3 -m minifish check --a samples/A --b samples/B
```

Fix every `FIX` line:

- **Python older than 3.11:** install a newer one (`brew install python@3.12`) and use `python3.12` in every command below.
- **Codex CLI missing:** run `npm install -g @openai/codex`. This needs Node 18+; install Node first if `npm` is missing.
- **Codex not logged in:** the user must do this themselves. Ask them to run `codex login` in a terminal and sign in with their
  ChatGPT account, then tell you when it's done. Never ask for their password or a token.
- **Model not available:** the check prints the models their account has. Pick the cheapest "luna"/"mini" style
  one and pass `--model <name>` to `run`.

The model calls run on the user's ChatGPT/Codex plan. No API key is used.

## 3. Ask the user (use your question tool if you have one)

Ask these together, in one go:

1. **Image set A and image set B.** Ask them to put 1–12 images for each set in `inputs/A` and `inputs/B`.
   Open the folders for them if you can, for example with `open inputs/A` on macOS. Alternatively they can give you two
   folder paths, and you copy the images into `inputs/A` and `inputs/B`. Supported formats: png, jpg, jpeg, webp, gif.
   If they attach images in chat instead, ask them to save them into those folders, because the tool needs files on disk.
2. **Audience.** Who should the simulated people be? Ask for age range, country and what kind of users they are.
3. **What the images are, and what they want to learn.** For example "home-screen reminder cards; which one makes
   people tap?" or "ad creatives; which one would they click?"
4. **Population.** The default is **57 people, 70% female / 30% male**. Ask whether to keep it or change it.
   Change it with `--agents N` and `--gender-mix female:70,male:30`. The values are percentages, and you can add more groups,
   e.g. `female:50,male:45,non-binary:5`.

Then write their answers to 2 and 3 into `brief.md`, using `brief.example.md` as the pattern. Keep it short, around 3–6 lines.
Show it to them in one message before running.

Tell them before running that the images and the brief are sent to OpenAI through their Codex login. They
should not include customer or personal data in either.

## 4. Run

```bash
python3 -m minifish check            # must print READY
python3 -m minifish run              # uses inputs/A, inputs/B, brief.md, 57 agents, 70% female
```

A run takes about 10–12 minutes and makes about 40 model calls. Run it in the background and wait for it to
finish; don't poll. Progress lines are printed with timestamps. The output goes to `runs/<timestamp>/`.

Useful options:
- `--agents 57`
- `--gender-mix female:70,male:30`
- `--rounds 3`
- `--model gpt-6-luna`
- `--seed 42`
- `--personas runs/<old>/personas.json` reuses exactly the same people for a fair re-run.
- `--backend mock` runs the whole pipeline with fake answers and no model calls. Use it to test setup quickly.

## 5. Show the result

Open `runs/<timestamp>/report.html` for them. On macOS that's `open runs/<timestamp>/report.html`; otherwise show
the file in your browser or preview tool. Then summarise in plain words, taking every number from
`runs/<timestamp>/results.json` and never estimating:

- The verdict (`verdict_final`) and how many people chose A, B or neither.
- The B win rate with its 95% interval (`final_poll.B_win_rate_95ci`).
- The intent and appeal differences (`final_poll.paired_diff_B_minus_A`).
- Any split by gender or segment (`final_poll.by_gender`, `final_poll.by_segment`).
- The two or three main reasons on each side (`narrative`).
- The caveat: these are simulated people played by one model, so this is a quick directional check, not real user research.

If they want more confidence, re-run with the same people and a different seed, then compare:

```bash
python3 -m minifish run --personas runs/<timestamp>/personas.json --seed 7
```

## How the code is laid out (for you, if something breaks)

| File | What it does |
|---|---|
| `minifish/cli.py` | Commands `run`, `check` and `html`, and the order of the stages |
| `minifish/llm.py` | Calls `codex exec` with a JSON schema; mock backend for tests |
| `minifish/personas.py` | Audience segments, exact gender/segment allocation, persona generation, follow graph |
| `minifish/stages.py` | Reading the images, the two polls (with bias controls), the social feed rounds |
| `minifish/report.py` | All statistics (Wilson interval, paired differences, verdict rule) and `report.md` |
| `minifish/html_report.py` | The self-contained `report.html` |

Rules worth keeping if you change things:

- **Numbers come from code only.** The model plays people and writes prose; it never produces a statistic.
- **Same people judge both sets.** The set order alternates per batch, and image order is shuffled per batch.
- **Neutral codenames.** The sets are never called "A" or "B" in prompts.
- **One person, one vote.** No weighting in the verdict.

This is a clean-room reimplementation of ideas from MiroFish (AGPL-3.0). Do not copy MiroFish code into this repo.
