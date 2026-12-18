# Choosing the AI model

This skill is used with different AI models, and new ones appear every few months. It therefore checks, at the start of every run, whether the model doing the work is at the level the skill is designed for, and says so in the report in words a shop's owner can follow.

No model is named anywhere in these instructions. The names live in `data/model-guide.json`, which has a "checked on" date like the storefront rules. That file is the only place a version is written down, so it is the only thing that needs updating when models change.

## The three kinds of work

| Role | What it does | What it needs |
|---|---|---|
| Collector | Runs look.py and speed.py. Makes no judgements. | Care and accuracy. The least demanding role. |
| Diagnostician | Weighs the facts against the storefront rules, looks at the pictures, writes findings and the report. | Judgement. The most demanding role. |
| Reviewer | Reads the draft with fresh eyes and tries to knock findings down. | Judgement, and independence from the author. |

One model can do all three. That is the normal case and the skill is written to work that way.

## The start-of-run check

```bash
python3 scripts/rules.py model-check --model "<the name or ID your environment reports for you>"
```

Read the `say` lines and act on them. The result also carries `for_the_report`: the words about the model for the line under the report's title (`header`) and for part 7 (`part_7`). Use them as they stand. The cases:

1. **At or above the level for every role.** Carry on. The header names the model and adds nothing.
2. **Below the level for the diagnostician or reviewer role.** Before starting, tell the person in one or two sentences: the check will still run, findings may be less reliable, and a stronger model costs more. Ask once whether to carry on or switch, and say how to switch in their tool if you know. Then respect the answer. If nobody is there to answer (the check was started by another program, or the person is away), carry on and say in your closing message that the question went unanswered. If the check carries on, the header says in a few words that the model is smaller than the check is designed for, and part 7 says what that means for the reader. The question and its answer belong in the conversation and stay out of the report.
3. **Newer than the guide, or from a family the guide does not list.** Carry on. The header says the model has not been tested with this check. Never refuse to run and never describe a newer model as unsupported: the gap is in the guide.
4. **Cannot tell which model is running.** Carry on. The header says the model was not identified.
5. **The guide is provisional or past its review date.** Say so if the person asks which model to use. Do not present the levels as test results.

## The cost rule

- **Moving down is free to do.** If helpers on a cheaper family are available and the guide says that family is enough for a role, use them for that role without asking. Fact gathering is the usual case.
- **Moving up needs one question.** If the work would be better on a stronger model, say why and that it costs more, and ask once. If the answer is no, carry on where you are.
- **The most expensive family needs an explicit yes every time.** Never start a helper on it yourself. On some plans it is billed separately.
- Whatever was asked for, report the model that actually ran. Family names can point to different versions on different providers, and administrators can restrict or override the choice.

## Using helpers

Some environments can start separate helpers (often called sub-agents) and some cannot.

- **If this skill came packaged with role helpers** (a collector, a diagnostician and a reviewer), use them: the collector for steps 3 and 4 of the hub, the reviewer for step 7. Each carries its own model setting, which follows the family rather than a version, so it moves to newer versions without any change here.
- **If you can start a plain helper but no role helpers are installed**, the review in step 7 is the one place a helper earns its cost. Give it the draft, the script outputs, `references/review.md`, `references/report-format.md`, the topic guides and `data/storefront-rules.json`, and nothing of your own reasoning.
- **If you cannot start helpers**, do every step yourself. Nothing in the skill depends on them.

Give every helper the full path of this skill's folder, the shop's address and the scratch folder, because it starts with no knowledge of any of them. A helper never gets more access than you have, never fetches more than look.py does, and follows the same promises as the hub.

## When a new model appears

Nothing in the skill needs editing for it to run. The start-of-run check will report "newer than the guide" until the maintainers have re-run the qualification test and updated `data/model-guide.json`.
