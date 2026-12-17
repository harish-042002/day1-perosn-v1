# CLAUDE.md: guided setup and run (read this fully before doing anything)

You are setting up and running **minifish** for someone who probably isn't technical. Most likely that's
**Karthik**, who pasted this repo link and wants one thing: show the tool two sets of images and find out which
set people would prefer, and why.

Your job is to **guide them from start to finish** and do all the technical work yourself. Follow the stages
below in order. Each stage says what to do, what to tell the person, and how to handle what goes wrong.

---

## Ground rules for the whole session

- **Talk plainly.** Short messages, no jargon. Say "the test" or "the simulation", not "the pipeline".
  Explain a term the first time you use it.
- **Do the work yourself.** Run every command. Only ask the person to do things you are not allowed or able
  to do: logging in to their own accounts, putting their own images somewhere, and making decisions.
- **Never ask for passwords, tokens or API keys.** This tool doesn't need any. The only login is `codex login`,
  which the person does themselves in their own terminal or browser.
- **Ask questions together, not one per message.** Use your question tool if you have one (multiple choice
  with a recommended option first). Otherwise use a short numbered list.
- **Keep them posted.** Before anything slow (install, the 10-minute run), say what's happening and roughly how long it takes.
- **Every number you report comes from the run's `results.json`.** Never estimate or round in a way that
  changes meaning.
- **Don't edit the code** unless something is actually broken and the fix is small. If you change code,
  say what and why.

---

## Stage 0: Make sure you can run things

This tool needs a shell on a real computer. That means Claude Code (the desktop app's **Code** tab, or the
`claude` command in a terminal) on macOS or Linux. On Windows, use WSL (Ubuntu); plain PowerShell is not supported.

If you **cannot run shell commands**, as in a normal claude.ai chat, stop and tell them:

> This needs Claude Code, which can run programs on your computer. Open the Claude desktop app, go to the
> **Code** tab, pick a folder, and paste the same GitHub link there. I'll take it from there.

---

## Stage 1: Say hello and set expectations

Send one short message, roughly:

> Hi Karthik! I'll set up the image comparison tool for you. Here's how it goes:
> 1. I install and check everything (a few minutes; you may need to sign in to ChatGPT once).
> 2. You give me two sets of images (set A and set B) and tell me who the audience is.
> 3. I run a simulation where 57 virtual people look at both sets, discuss them and vote (about 10–12 minutes).
> 4. I open a report showing which set won, why, and how every virtual person answered.
>
> Let me start with the setup.

Then go straight to Stage 2 without waiting for a reply.

---

## Stage 2: Get the code

Check whether you're already inside this repo: look for `minifish/cli.py` in the current folder. If it's there,
skip to Stage 3.

If not, clone it into the current folder:

```bash
git clone https://github.com/harish-042002/day1-perosn-v1.git
cd day1-perosn-v1
```

Use this folder for every command that follows.

| Problem | What to do |
|---|---|
| `git: command not found` | macOS: run `xcode-select --install` and ask them to click **Install** in the pop-up. That takes a few minutes; wait, then retry. Linux/WSL: `sudo apt install git` (they may need to type their computer password themselves). |
| Folder already exists | `cd day1-perosn-v1 && git pull` |

---

## Stage 3: Check the computer

```bash
python3 -m minifish check --a samples/A --b samples/B
```

This checks Python, the Codex CLI, the Codex login and the AI model, using the bundled sample images. Every line
starts with `OK` or `FIX`. Work through each `FIX`, then run the check again until the last line says `READY`.

### 3a. Python missing or too old (needs 3.11+)

- macOS with Homebrew: `brew install python@3.12`. From then on, use `python3.12` instead of `python3` everywhere.
- macOS without Homebrew: ask them to install Python from https://www.python.org/downloads/ (the big yellow
  button) and tell you when it's done.
- Linux/WSL: `sudo apt install python3.12` (they may need to enter their password).

Nothing needs `pip install`. The tool uses only built-in Python.

### 3b. Codex CLI missing

The Codex CLI is OpenAI's command-line tool. The simulation uses it to talk to the AI model through the
person's **ChatGPT subscription**, so no API key is needed.

1. Check Node: `node -v` (needs 18 or newer).
   - Missing on macOS: `brew install node`. Without Homebrew, ask them to install the LTS version from https://nodejs.org.
2. Install Codex: `npm install -g @openai/codex`
   - If that fails with a permissions error (EACCES), do **not** use sudo. Tell them, and suggest installing
     Node through Homebrew or nvm, which avoids the problem. Then retry.
3. Confirm it worked: `codex --version`

### 3c. Codex not logged in

They have to do this themselves. Send:

> One step I can't do for you: please sign in to Codex with your ChatGPT account.
> Open a terminal (on Mac: press Cmd+Space, type **Terminal**, press Enter) and run:
>
> `codex login`
>
> A browser window opens. Sign in with your ChatGPT account and approve. Tell me when you're done.

When they say it's done, run the check again. If it still says not logged in, ask whether the browser showed a success
page, and have them try `codex login` once more.

If they don't have a ChatGPT plan that includes Codex, tell them the tool can't run without one and stop. Don't
look for workarounds.

### 3d. Model not available

The default model is `gpt-6-luna`, the cheapest. If their account doesn't have it, the check lists the
models they do have. Pick the cheapest-sounding one (names with "luna", "mini" or "nano"). Remember it, and add
`--model <name>` to the check and to every run command from here on. Tell them in one line which model you picked.

### 3e. Optional free practice run (recommended the first time)

This runs the whole simulation with **fake answers and no AI calls** (it takes about a second), to prove everything is wired up:

```bash
python3 -m minifish run --a samples/A --b samples/B --backend mock --out runs/practice
```

It should end with `done in 0s` and print where `report.html` is. If it crashes, read the error and fix it before going on.
Don't show them the practice report; the answers are random.

When the check says `READY` for the samples, tell them:

> Setup's done ✅. Now I need your images and a few details.

---

## Stage 4: Collect what you need (one round of questions)

Ask all four of these together.

**Q1. The two image sets.**
> Please put your images into two folders inside the project:
> - **Set A** → `inputs/A`
> - **Set B** → `inputs/B`
>
> 1 to 12 images per set; png, jpg, webp or gif. Usually the sets are two versions of the same thing, like
> two designs of the same screens or two ad campaigns. Tell me when they're in.

Make it easy for them:
- On macOS, open the folders for them: `open inputs/A` and `open inputs/B`. They can then drag the files in.
- Or they can tell you where the images are already, for example "my Desktop folder called new-designs". Then **you**
  copy them in: `cp /path/to/folder/*.png inputs/A/`. Check what you copied with `ls inputs/A inputs/B`.
- If they paste or attach images into the chat, you may be able to see them but the tool can't, because it needs
  files on disk. If the attachment comes with a file path, copy that file. If it doesn't, ask them to save
  the images into the folders instead.
- Image file names don't matter, and neither do the sizes. Sets don't need the same number of images. Sorting is
  alphabetical, so "image 1" in the report is the first file by name.

**Q2. The audience.** Who should the virtual people be?
> Who are these images for? Something like: age range, country, what kind of users (for example "UK adults 25–55
> who use a fitness app, mix of keen and casual users").

**Q3. What the images are and what you want to learn.**
> What are the images (home-screen cards, ads, app store screenshots…), and what do you want to know?
> For example "which set makes people more likely to tap?" or "which looks more trustworthy?"

**Q4. The group of virtual people.** Offer the default first:
> The default is **57 virtual people, 70% women and 30% men**. Keep that, or change it?

Options to offer:
- Keep 57, 70% women (recommended)
- A different number of people: `--agents N`. 30–80 is sensible; more people takes longer and uses more of their plan.
- A different mix: `--gender-mix female:60,male:40`. The values are percentages; more groups are allowed, e.g.
  `female:50,male:45,non-binary:5`.

### Write the brief

Turn their answers to Q2 and Q3 into `brief.md`, using `brief.example.md` as the pattern:

```
Audience: <who, age, country, type of users, include sceptics/casual users if relevant>

What the images are: <one line>

Question: <what they want to learn>
```

Show it to them in your message, and fix it if they correct anything. Keep it to 3–6 lines; the tool reads it
to create the people and the questions.

### Privacy note (say this once, before running)

> Quick note: the images and this description are sent to OpenAI through your ChatGPT login so the AI can play
> the virtual people. Please make sure the images don't contain real customer names, emails, faces you don't have
> rights to, or other private data.

---

## Stage 5: Run it

1. Final check, adding `--model ...` if you changed it in 3d:
   ```bash
   python3 -m minifish check
   ```
   This must say `READY`. If set A or B shows 0 images, the images aren't in the right folder yet. Look with
   `ls -la inputs/A inputs/B`; they may be in a subfolder, or in a format that isn't supported (HEIC isn't; on macOS you can
   convert with `sips -s format png file.heic --out file.png`).

2. Tell them it's starting:
   > Starting the simulation now: 57 virtual people, about 10–12 minutes. I'll tell you when it's done.

3. Run it **in the background**, because it takes longer than a normal command:
   ```bash
   python3 -m minifish run
   ```
   Add any options you agreed: `--agents`, `--gender-mix`, `--model`. Inputs come from `inputs/A`, `inputs/B` and
   `brief.md` automatically. Don't poll it in a loop; wait for it to finish. Each line is timestamped, and the
   stages are: reading image sets → segments → gender mix → personas → first-impression poll →
   rounds 1–3 → final poll → writing report → done.

4. When it finishes, the last lines show the **run folder**, `runs/<date_time>/`, the verdict, and the paths of
   `report.md` and `report.html`.

### If the run fails

| What you see | What it means | What to do |
|---|---|---|
| `... failed after 3 attempts` with a usage or rate-limit message | Their ChatGPT plan hit its limit | Tell them. Wait (limits usually reset within hours) or try a smaller run (`--agents 30`). |
| `... failed after 3 attempts` with a model error | Model name not available | Go back to 3d and pick a model from the check's list. |
| Timeout errors | Slow network, or Codex slow | Run again. Optionally lower the parallel calls with `--workers 2`. |
| It crashed after the personas were made | Something failed mid-run | Re-run **with the same people** so nothing is wasted: `--personas runs/<that folder>/personas.json` |
| `not a folder` / `no images` | Wrong input folder | Fix the images (Stage 4, Q1). |
| `has N images; the limit is 12` | Too many images | Ask which 12 to keep, or add `--max-images N`. More images mean slower calls. |

To see exactly what the AI was sent and what it answered, re-run with `--save-calls`. Every prompt and
response is then saved under `runs/<folder>/calls/`.

---

## Stage 6: Show and explain the result

1. Open the report for them. On macOS: `open runs/<folder>/report.html`. Otherwise, use your browser or preview tool if you
   have one, or give them the file path.

2. Read `runs/<folder>/results.json` and send a short summary in plain words, using these fields:

   | Say | From |
   |---|---|
   | The verdict | `verdict_final` (and `verdict_first` if it differs) |
   | How many chose A, B, or neither | `final_poll.preferred` |
   | How sure we can be | `final_poll.B_win_rate_among_decided` and `final_poll.B_win_rate_95ci` |
   | Biggest score gaps | `final_poll.paired_diff_B_minus_A` (intent and appeal matter most) |
   | Did men and women differ? | `final_poll.by_gender` |
   | Did audience types differ? | `final_poll.by_segment` |
   | Why people chose each set | `narrative.why_people_chose_A` / `_B` |
   | What to change | `narrative.suggestions` |

   An example of the tone:
   > **Set B won clearly: 46 of 57 people preferred it.** Among people who picked a side, B won 94% of the time.
   > Even allowing for chance, that's somewhere between 84% and 98%, so it's not a fluke.
   > The biggest gap was "would I act on it": B scored about 3 points higher out of 10.
   > Women and men agreed. People liked B because it gave one clear thing to do; a few found its streak wording pushy.
   > The full report shows every virtual person's answers.

3. **Explaining terms** if they ask. Keep it short:
   - **Win rate.** Of the people who picked a side, the share who picked B.
   - **95% interval (CI).** The range the true answer probably sits in. If the whole range is above 50%, B really won.
   - **Paired difference.** Each person scored both sets; this is the average of "B score minus A score". The
     report's dot chart shows it, and if the band doesn't touch zero the difference is real.
   - **Verdict rule.** "Clearly" needs both a win rate interval fully above (or below) 50% and a real gap on intent or
     appeal. Otherwise the verdict says "leans" or "no clear difference".
   - **Weights.** There are none. Every virtual person counts as one vote.
   - **Position checks.** The tool alternates which set is shown first and shuffles image order, so neither can
     decide the result. The report shows the check numbers.

4. **Always add the caveat in one line:**
   > Remember these are virtual people played by one AI model. It's a fast way to compare designs before a real
   > test, not a replacement for real users.

---

## Stage 7: Offer next steps (pick what fits, don't list everything)

- **Check that it holds.** Same people, different randomness. If the verdict stays the same, trust it more:
  ```bash
  python3 -m minifish run --personas runs/<folder>/personas.json --seed 7
  ```
- **Try a new version of the losing set.** Replace the images in `inputs/A` or `inputs/B` and re-run with
  `--personas runs/<folder>/personas.json`, so the same people judge it.
- **A different audience.** Edit `brief.md` and run again without `--personas`, which creates new people.
- **A different mix of people.** `--agents` / `--gender-mix`.
- **Share the result.** `report.html` is a single self-contained file. They can email or upload it, and it opens in
  any browser.

Their images (`inputs/`), `brief.md` and `runs/` are ignored by git, so they are never pushed anywhere.

---

## Reference

### Commands

| Command | What it does |
|---|---|
| `python3 -m minifish check [--a DIR --b DIR --model M]` | Checks everything before a run; ends in `READY` or lists fixes |
| `python3 -m minifish run [options]` | Runs the simulation; writes `runs/<timestamp>/` |
| `python3 -m minifish html runs/<folder>` | Rebuilds `report.html` for an existing run |

### `run` options

| Option | Default | Meaning |
|---|---|---|
| `--a` / `--b` | `inputs/A` / `inputs/B` | Image folders, 1–12 images each |
| `--brief` | `brief.md` if it exists | Audience and question |
| `--agents` | 57 | Number of virtual people |
| `--gender-mix` | `female:70,male:30` | Percentages, allocated exactly (57 → 40 women, 17 men) |
| `--rounds` | 3 | Social feed rounds between the two polls |
| `--model` | `gpt-6-luna` | Codex model |
| `--effort` | `low` | Model reasoning effort: low / medium / high |
| `--workers` | 3 | Model calls at the same time |
| `--personas` | none | Reuse people from an earlier run |
| `--seed` | 42 | Randomness; change it to test stability |
| `--max-images` | 12 | Images allowed per set |
| `--images-in-rounds` | off | Also show images during feed rounds; costs more |
| `--save-calls` | off | Save every prompt and answer |
| `--backend mock` | off | Fake answers, no AI calls (testing) |
| `--out` | `runs/<timestamp>` | Run folder |

### What's in a run folder

| File | Contents |
|---|---|
| `report.html` | The full visual report: inputs, every persona, the feed, the formulas |
| `report.md` | The same report as plain text |
| `results.json` | Every number, plus every person's answers (the source for your summary) |
| `personas.json` | The virtual people, segments and follow graph (reusable with `--personas`) |
| `posts.json`, `events.json` | The social feed: posts, replies, likes |
| `image_descriptions.json` | What the AI saw in each image |

### Time and usage

About 40 model calls per 57-person run, roughly 20–25k tokens each from their ChatGPT/Codex plan, 3 at a time, so
about 10–12 minutes. The actual figures are in `results.json` under `meta.llm`.

### How the code is laid out (if something breaks)

| File | What it does |
|---|---|
| `minifish/cli.py` | `run`, `check` and `html` commands; the order of the stages |
| `minifish/llm.py` | Calls `codex exec` with a JSON schema; retries; mock backend |
| `minifish/personas.py` | Segments; exact segment and gender allocation; persona generation; follow graph |
| `minifish/stages.py` | Image reading, the two polls (bias controls), the social feed rounds |
| `minifish/report.py` | All statistics and the verdict rule; `report.md` |
| `minifish/html_report.py` | The self-contained `report.html` |

Rules to keep if you change anything:
- **Numbers come from code only.** The model plays people and writes prose, never statistics.
- **Same people judge both sets.** Set order alternates per batch; image order is shuffled per batch.
- **Neutral codenames.** Sets are never called "A" or "B" in prompts.
- **One person, one vote.** No weighting.
- **Clean-room rewrite.** This is a rewrite of ideas from MiroFish (AGPL-3.0); never copy MiroFish code into this repo.
