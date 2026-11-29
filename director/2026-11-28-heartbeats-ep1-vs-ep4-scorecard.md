# Heartbeats of Desire, episode 1, against the reference clip: scorecard

Started 28 Nov 2026. One row a round, as the director skill's "close the gap" workflow
asks. The reference is `~/Downloads/ep4_preview.mp4` (a third-party vertical drama,
episode 4 preview; see [the founding study](2026-11-25-ep4-vs-heartbeats-ep1.md)). Only its
craft is compared, never its lines, people or scenes.

## Scores

Measured with `skills/director/scripts/measure.py`, a `whisper` transcript read against
the script, and frames at one or two a second. Faces and continuity are judged by eye.

| Cut | Median shot | Shots over 4 s | Cuts a minute | Lines that differ from the script | Lila's face | Continuity breaks seen | Audio peak |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reference | 1.5 s | 3% | 32 | not scored | not scored | not scored | -1.6 dB |
| `run_577cedaa0d8b` (27 Nov, first render) | 4.1 s | 55% | 16 | 6: one line twice, two passages of nonsense, three small | changes in most shots | shoe picked up four times; stray hand; card changes | -0.3 dB |
| `run_64903545a792` (round 0: speech, bedroom, face prompt) | 3.9 s | 45% | 17 | 1: extra words after "Sorry about that" | steady in the bedroom, changes in the garage | stray hand; a half-second insert | -0.7 dB |
| `run_fa0f8c73e6ce` (round 1: new work-outfit picture, garage keyframes) | 3.9 s | 34% | 17 | 1: the same | steady in the bedroom and the garage; rounder in the office | Ryder's hair slick in three shots, curly in the rest; Lila turns to camera with another face and bag at 127 s; the card is a sheet of paper | 0.0 dB |
| `run_c1e5cc4aaa71` (round 2: 19 shots of 4 to 8 s, 42 planned views) | 2.5 s | 20% | 20 | 1: stray syllables after the first line; the rest match | steady in all three places; a little younger in one garage close-up (71 s) | four garage singles stand against a plain grey wall, the others against brick and cars; Derek's mouth moves without a line at about 30 s | -2.6 dB |
| `run_d1e8ad3adb6c` (round 3: long lines cut between their sentences, 48 planned views) | 2.3 s | 9% | 24 | 0 heard; the last word ("Wow.") is breathed under the music and a transcript misses it | steady in all three places | three garage singles against the plain grey wall; Ryder's hair loose in one close-up (86 s), tied back in the rest | -2.7 dB |
| `run_f38157e0d241` (round 4: the garage's entrance picture redrawn facing the entrance) | 2.3 s | 11% | 24 | 0 | steady in all three places | none in the garage's backgrounds; Ryder's hair loose in one close-up (86 s) | -2.6 dB |
| `run_29ce0725180a` (round 5: lines over 3 s cut between their sentences, 53 planned views) | 2.2 s | 8% | 27 | 0 | steady in all three places | none seen on the shot sheet | -2.4 dB |
| `run_2d1fe8831541` (round 6: a long sentence cut at its comma, 55 planned views) | 2.2 s | 6% | 27 | 0 lost; an unscripted "Thank you" in a silent view at 114 s | steady in all three places | none in the backgrounds; one garage clip plays its three planned views as one 6 s shot | -2.7 dB |
| `run_a7c620bcde74` (round 6 with a second take of two garage clips) | 2.1 s | 6% | 28 | 0 | steady in all three places | none seen | -2.6 dB |
| `cutaways_on_run_a7c620bcde74.mp4` (round 7: six reaction cutaways laid over that cut) | 1.8 s | 5% | 31 | 0 (the sound is that cut's, untouched) | steady | none seen in the frames around each cutaway | -2.6 dB |

Loudness, measured on the round 7 cut with `ffmpeg -af ebur128`: -13.5 LUFS integrated
against the reference's -12.7, range 7.4 LU against 6.2. Close enough to leave.

Not yet scored against the reference: the share of close singles (76% in the storyboard,
69% in the reference) and words per line (7.0 against about 5).

## Rounds

### Round 0: speech, the bedroom, the face prompt (27 to 28 Nov, commit `0fbdc14`)

- **Found:** lines doubled or garbled where a part of a line was cued over a shot its
  speaker isn't in; the storyboard had Lila pick the shoe up twice; the keyframe prompt
  kept the face of the outfit picture.
- **Changed:** a part goes to its speaker's own shot and is laid over the listener at
  assembly; two bedroom shots re-planned by hand; the outfit picture keeps build and
  clothes only.
- **Result:** the transcript matches the script but for one clip; the shoe is picked up
  once; the bedroom face holds.

### Round 1: the work-outfit picture and the garage (28 Nov)

- **Found:** the garage face still changed. Lila's work-outfit picture showed a younger
  face than her face picture and pulled every keyframe drawn from it.
- **Changed:** the outfit picture redrawn from the face picture (a second take, since the
  sheet's "collarless" blouse contradicted every keyframe); nine garage keyframes
  redrawn; Ryder's sleeve close-up re-planned as plain listening. In the app: a scene's
  choices carry over to a replaced pick; an insert may carry its line in the sound
  sentence; the limiter's ceiling lowered to about -3 dB after the encoder pushed a peak
  to 0 dB.
- **Result:** Lila reads as one woman through the garage. The pace has not moved, as
  expected: nothing in this round touched the storyboard.

### Round 2: pace (28 Nov, commit `d63b4c1` plus the opening fade)

- **Gap:** our median shot was 3.9 s against 1.5 s. Thirty of 34 clips held one view.
- **Change:** the episode re-storyboarded as 19 shots of 4 to 8 s with the views named
  inside each, so the cut planner cuts inside every clip. Two rules added to
  `pace.COVERAGE_RULES` first: the speaker of a line is in the shot that carries it, and
  a prop is picked up once and put down once in a scene.
- **First try, `rev_345676a2cbb6`: a copy.** It published with no shot changed. The
  model handed the 34 old shots back and the gate excused them, because coverage was
  only checked on shots a revision changed. Fixed: targeted shots are held to the rules,
  and the coverage check refuses a line cued in a shot its speaker isn't in.
- **Second try, `rev_48ba01523930`:** 19 shots, 42 planned views. Rendered as
  `run_0eb04560ea63`, re-assembled as `run_c1e5cc4aaa71`.
- **Result:** median shot 3.9 s to 2.5 s, shots over 4 s 34% to 20%, cuts a minute 17 to
  20. Every line is heard once and matches the script. Twenty of the 42 keyframes passed
  their check; the rest were approved on the best draw and looked over by eye.
- **What is still slow:** the eight views over 4 s (7.3, 5.2, 4.4, 6.6, 6.1, 8.0, 4.2 and
  4.4 s). Each is one long line, or two lines of one speaker, held on one view: the cut
  planner refuses a cut inside a line. The 8 s one is an insert of two hands under two
  sentences.
- **Also found:** the mix hit full scale in its first tenth of a second (the first clip
  starts loud, before the limiter has closed). The first clip's sound now opens on a
  short fade; the peak is -2.6 dB.
- **Cost:** a 6 to 8 s clip takes about 3 minutes to render against 90 s for a 4 s one,
  so the 19 clips took an hour, the same as the 34 short ones.

### Round 3: long lines (28 Nov)

- **Gap:** eight views over 4 s, each one long line held on one view.
- **Change:** a line of two or more sentences may be cut between its sentences
  (`plans.sentences`, `sentence_breaks`; the planner is given each line's `breaks_s` and
  told to cut a line of 4 s or more there, to another size of the speaker or an insert,
  never to the listener). Each view quotes its own sentence, exactly as two lines of one
  speaker already did, so the video model needed no test. A cut inside a sentence is
  still refused.
- **Applied:** the seven shots holding a view over 4 s re-planned; six took the cut (the
  8 s hands insert became a 4.3 s insert and a 3.7 s two-shot), one is a single sentence
  of 7 s and stayed whole. 48 views, up from 42.
- **Result:** median shot 2.5 s to 2.3 s, shots over 4 s 20% to 9%, cuts a minute 20 to
  24, and no line lost or doubled. The four views still over 4 s are 7.3, 4.1, 4.2 and
  4.0 s; only the first is felt.
- **Cost:** every video prompt came up out of date after the change, so all 19 clips
  rendered again (80 minutes), not the seven re-planned ones. Not yet traced.

### Round 4: the garage's reverse angle (28 Nov)

- **Gap:** three singles of Lila in the garage stood against a plain grey wall.
- **Found:** not the pocket picture. The set's "customer entrance approach" picture was
  described as facing the entrance but drawn facing the cars, like the wide view it was
  edited from. A reverse angle on Lila had no picture of what is behind her, and the
  keyframe invented a wall.
- **Changed:** the area picture redrawn with a direction that names it the reverse angle
  of the wide view (brick walls, concrete, the bright doorway); nine keyframes of three
  shots redrawn by hand, since a run flags a replaced picture but does not redraw for
  it; three clips rendered again.
- **Result:** every garage single now stands in the same brick room. Pace unchanged.

### Round 5: every long line, and what a cut may go to (28 Nov)

- **Found:** the script's sentences average 4.4 words, as short as the reference's
  lines; it is the lines that are long (7.0 words), because many are two or three
  sentences. So the pace is in the cut plan, not the script.
- **Changed:** a multi-sentence line is cut at a break once it runs past the pace's
  longest view (3 s at brisk; it was a flat 4 s). Four more shots re-planned, 48 views to
  53. For stories still to be written, the script step now asks for lines of 6 words or
  fewer on average at a brisk pace (`pace.script_rules`).
- **First render, `run_0fbd80f13892`: a line lost.** The planner cut "You tell dad
  jokes, but dirty." to an insert of a hand and a shoe. The video model speaks a
  sentence only on a face it sees: the sentence went unspoken and its last words landed
  on the next speaker. The planner rule now sends a cut at a sentence break to another
  size or angle of the speaker, face in frame, never to an insert.
- **Also found:** the speech check read lips parting for a kiss as speech, five takes in
  a row, and a released hold renders again without a limit. The check's guide now
  excludes a kiss, a breath, a sigh and a laugh.
- **Result, `run_29ce0725180a`:** median shot 2.3 s to 2.2 s, shots over 4 s 11% to 8%,
  cuts a minute 24 to 27, every line heard once.

### Round 6: the long sentence, and the wall again (28 Nov)

- **Gap:** the 7 s opening view, one sentence of 17 words.
- **Changed:** a sentence over 10 words may be cut at the comma nearest its middle
  (`plans._clauses`), each view quoting its clause on the speaker's face. The opening
  view became 3.0 s and 4.0 s; a garage line split the same way.
- **First render, `run_4969c2385ee0`:** median 2.1 s, 6% over 4 s, 28 cuts a minute, the
  longest view 4.3 s. Both split sentences are spoken whole, with a pause of half a
  second to a second across the cut. But re-planning the garage shot re-read its scene,
  and the reading put Lila's three singles back in front of the blank pocket wall.
- **Fixed:** the reading is told that an area showing a blank wall, a corner or a pocket
  is only for the moment its `used_for` names, and is given each area's `used_for`.
- **Second render, `run_2d1fe8831541`:** the singles stand in the brick room. Its numbers
  are a little behind the first (2.2 s, 27 cuts a minute, longest 6.1 s) because one
  garage clip played its three planned views as one shot: a take's luck, not the plan.
  Two takes and a pick would settle it.
- **Second take of two clips, `run_a7c620bcde74`:** one more take of the clip that
  ignored its cuts came back with all three views (7 minutes, not a second take of the
  whole episode): median 2.1 s, 28 cuts a minute, longest view 4.6 s. The "Thank you"
  was not in any clip: the transcript of the full cut invented it under the music.

### Round 7: reaction cutaways (28 Nov, through the skill's scripts, not the app)

- **Gap:** the reference cuts to the listener inside a line; a clip of ours can't, because
  the video model speaks the line on whichever face is in frame.
- **Changed:** two scripts in the director skill. `reaction_clip.py` redraws an approved
  keyframe of the listener with the mouth closed and renders a silent 4 s clip from it and
  the face picture; `cutaways.py` lays such pictures over an episode's sound from a list.
- **Made:** eight reaction clips (two in a first try by hand), about 3 minutes each. Four
  are good: Derek's smile fading, Lila caught out at her desk, Ryder's amused half-smile,
  Lila's closed-lip smile in the garage. Four are not: in three the mouth opens part-way
  through although the still's is closed (one usable for its first second only), and in
  one the redrawn still moved Lila from the window to the bed.
- **Placed:** five cutaways of 1.2 to 1.3 s on the second half of a turning line, each
  inside one shot and ending on that shot's own cut (11 s, 46 s, 58 s, 74 s, 88 s). The
  desk reaction is used twice, from different seconds of the clip.
- **Result:** with six, median shot 2.1 s to 1.8 s, cuts a minute 28 to 31, shots over
  4 s 6% to 5%: under the 2.0 s target, against the reference's 1.5 s and 32.
- **A sixth, and one refused:** Lila's eye-roll at the window under "Good thing I'm your
  boss" (27 s), from her keyframe as it was (its mouth was already closed, so nothing was
  redrawn and the room stayed). A seventh in the garage was taken out: the shot it cut
  into has Lila on the right with her hand on the car, and the reaction has her on the
  left holding her bag. A reaction has to match the side and the hands of the shot it
  interrupts.
- **Not done:** this cut is a file made beside the episode renders. The app's own
  assembly knows nothing of it: a re-assembly drops the cutaways until they are laid
  again.

## Open gaps

1. Cutaways live outside the app (round 7). To keep them through a re-assembly they
   need a place in the plan and in `shots/assemble.py`: the owner's call.
2. A clip that ignores its planned cuts, and a word invented in a silent view: render two
   takes for a cut that will be shown, and pick.
3. Small: "car" slurred at 74 s in every take (heard as "cancher", "cacken", "to share",
   "Ganon" in four takes). Not the delivery note: a take with "plainly and clearly" in
   place of "dry emphasis on the final word" slurred it too. The model's, as far as tried. (Ryder's hair, listed earlier, was
   checked on a sheet of all 14 of her garage keyframes: curly and tied back in each.)
4. A run should redraw a keyframe whose set picture was replaced, or say that it won't;
   a re-plan re-reads its scene and can change backgrounds nobody touched.
5. Render size: fast renders are 512x896, full size is 768x1344 (the reference is
   720x1280). One 4 s clip at full size took 7 min 35 s against 2 min 8 s: about four
   hours for the episode. The owner's call.
