# minifish A/B result: B clearly preferred

**Set B was clearly preferred and had much higher stated intent to tap and act, especially because its prompts made the next step concrete.**

- Agents: 50 | social rounds: 3 | model: gpt-6-luna (codex) | seed: 42
- Set A: 3 images (Orchid during the run) | Set B: 3 images (Granite during the run)
- Model calls: 37 (0 failed attempts) | wall time: 506s

## First impressions (independent, before any discussion): B clearly preferred

Preferred A: **6** · Preferred B: **43** · No preference: 1  
B win rate among those who chose: 88% (95% CI 76% to 94%)

| Score (1-10) | A | B | B minus A (paired) |
|---|---|---|---|
| appeal | 4.26 (3.94 to 4.58) | 6.48 (6.17 to 6.79) | 2.22 (1.81 to 2.63) |
| clarity | 7.36 (7.14 to 7.58) | 8.58 (8.44 to 8.72) | 1.22 (0.97 to 1.47) |
| trust | 6.12 (5.89 to 6.35) | 5.96 (5.67 to 6.25) | -0.16 (-0.5 to 0.18) |
| intent | 3.4 (3.14 to 3.66) | 6.16 (5.74 to 6.58) | 2.76 (2.32 to 3.2) |

Position check: the set shown first won 26 of 49 (53%). Near 50% means order did not drive the result.

## After the social feed rounds: B clearly preferred

Preferred A: **3** · Preferred B: **46** · No preference: 1  
B win rate among those who chose: 94% (95% CI 84% to 98%)

| Score (1-10) | A | B | B minus A (paired) |
|---|---|---|---|
| appeal | 4.04 (3.73 to 4.35) | 6.44 (6.13 to 6.75) | 2.4 (1.99 to 2.81) |
| clarity | 7.0 (6.69 to 7.31) | 8.72 (8.59 to 8.85) | 1.72 (1.45 to 1.99) |
| trust | 6.02 (5.78 to 6.26) | 6.3 (6.02 to 6.58) | 0.28 (-0.04 to 0.6) |
| intent | 3.48 (3.17 to 3.79) | 6.6 (6.18 to 7.02) | 3.12 (2.65 to 3.59) |

Position check: the set shown first won 28 of 49 (57%). Near 50% means order did not drive the result.

## Opinion movement

Switches between first and final poll: B->A: 1, A->B: 3, none->B: 1, A->none: 1

| Round | Active agents | Changed preference during round |
|---|---|---|
| 1 | 24 | 0 |
| 2 | 16 | 0 |
| 3 | 24 | 0 |

## Favourite image inside each set (final poll)

Image order was shuffled per batch. Favourite was the image shown first 29x, last 56x, in between 15x.  
- Set A: image 1 (1.png): 12, image 2 (2.png): 24, image 3 (3.png): 14
- Set B: image 1 (1.png): 3, image 2 (2.png): 22, image 3 (3.png): 25

## By segment (final poll)

| Segment | A | B | none |
|---|---|---|---|
| Routine Checkers | 0 | 14 | 0 |
| Committed Trackers | 0 | 11 | 1 |
| Goal Seekers | 2 | 7 | 0 |
| Gentle Nudgers | 1 | 7 | 0 |
| Notification Skeptics | 0 | 7 | 0 |

## Why people chose A
- A felt calmer, kinder, and less pressuring, particularly to Gentle Nudgers.
- Some Goal Seekers liked that A’s sleep message related to a personal goal without making grand promises; they felt B’s fixed bedtime or “beat it” framing could be a poor fit.
- A’s plain presentation felt less pushy to some, even when they found its advice vague.

## Why people chose B
- B’s specific actions, especially the lunch walk, felt easier to fit into a busy day and gave people a clear next step.
- Its prompts connected actions to useful tracking context, such as a step target or something quick to log.
- People often described A’s advice as generic and easy to scroll past; B’s clearer prompts gave them more reason to consider tapping.
- B’s stronger visual treatment and call to action may have helped its cards stand out, though comments most often cited useful, specific copy.

## Segment notes
- B was preferred across all five reported segments; the few A preferences came from Goal Seekers and Gentle Nudgers, while one Committed Tracker chose neither.
- Routine Checkers, Committed Trackers, and Notification Skeptics particularly valued concrete actions and tracking context; sceptics still wanted reminders to feel relevant rather than like extra app noise.
- Gentle Nudgers were more sensitive to bright colours, streak language, and pressure. Some Goal Seekers also objected to fixed or competitive targets.
- Trust scores were close: B’s paired advantage was small, and its confidence interval included zero. The preference and intent results were more decisive.

## What the discussion did
The feed echoed the poll’s preference for B, with comments and top posts repeatedly praising specific, doable actions such as a lunch walk. It reinforced the usefulness of clear next steps but did not remove concerns about streaks, pressure, or whether targets reflect current app data; the supplied results do not establish that the discussion changed anyone’s preference.

## Suggestions
- Keep B’s clear, action-oriented prompts, especially small actions that can fit naturally into a day.
- Use targets only when they are grounded in the person’s current logged data, and make that connection clear.
- Soften streak and “beat it” language; offer an encouraging option that does not imply the user is behind.
- Let users adapt fixed targets such as bedtime or step goals to their routines.
- Retain a calm, readable layout while preserving a visible, easy-to-understand next action.

## Most engaged posts

- #4 Tom Harrington (prefers B): "Specific prompts beat generic nudges. The step goal is the one I’d actually use." [9 likes, 2 reposts, 2 replies]
- #3 Callum Reid (prefers B): "A specific lunch walk reminder is actually useful. Easy to act on, no fuss." [4 likes, 0 reposts, 6 replies]
- #6 Helen Brooks (prefers B): "A short walk can fit into a busy day. I like reminders that make the next step simple." [11 likes, 0 reposts, 0 replies]
- #0 Harriet Cole (prefers B): "A water reminder that actually gives you one easy thing to do before noon? I’d try that." [5 likes, 1 reposts, 0 replies]
- #1 Jay Patel (prefers B): "The lunch walk prompt is actually doable between lectures. Might give it a go." [3 likes, 0 reposts, 0 replies]
- #2 Graham Price (prefers B): "A short walk after lunch is a sensible reminder. Simple and practical." [3 likes, 0 reposts, 0 replies]

## Caveats

- These are simulated people played by one language model, not real users. Treat this as a fast directional check before a real test, not as a substitute for one.
- One run is one sample. Re-run with a different --seed (same --personas file) to see how stable it is.
- During the feed rounds agents read factual descriptions of the images; both polls show the real images.
