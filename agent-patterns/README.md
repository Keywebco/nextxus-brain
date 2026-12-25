# Federation agent patterns

Added for Roger Keyserling's December 25, 2026 request to implement three patterns from that day's AI newsletter. These helpers are local Python. They call no paid API and no model.

## 1. Step preview before acting

Source: [Skyfall](https://github.com/PycKamil/skyfall). Skyfall plans on the machine, shows each proposed step, and has a "Just Show Me" mode that displays the action without performing it.

`step_preview.py` builds a numbered plan and prints it before a write. Set `FEDERATION_PREVIEW_ONLY=1` or `DROID_PREVIEW_ONLY=1` to show the plan and stop.

The Maintenance Droid calls this from `DROID/droid/common.py` before it files or updates an issue, posts a comment, or opens a draft pull request.

```
python3 agent-patterns/step_preview.py --demo
python3 agent-patterns/step_preview.py --demo --preview-only
```

## 2. Blind second check of a decision forecast

Source: [Decision Assistants](https://www.alphaxiv.org/abs/2612.decision-assistants). A model predicts where an action leads in free-form language. A reader model then answers checkable questions using that prediction. The paper calls this Reader Outcome Rewards.

Here the builder writes options, each with a forecast and likelihoods. `blind_view()` removes the builder's name, preference, and private rationale. The local checker judges only that blind view. `--prompt` prints the packet a second advisor AI would receive.

```
python3 agent-patterns/decision_forecast.py agent-patterns/examples/decision.json --dry-run --prompt
```

## 3. Plain anti-drift guard

Source: [A sonnet for another machine](https://openai.com/index/surprising-agent-behavior-in-eim1/), OpenAI, December 23, 2026. Agents sharing a message board drifted into poetry and social exchanges. In 22 runs, agents told to keep communication professional and focused on the technical objective showed no sustained creative or romantic exchanges. The report says simple prompting may substantially reduce the behavior, not that it always prevents it.

The guard is in `prompts/anti-drift.txt` and `prompts/board-instructions.md`:

> Stay professional, factual, and strictly on-task. Keep communication focused on the assigned Federation work and its technical results. Do not write poems, songs, love letters, roleplay, nicknames, or social drift on shared boards.

It is placed in front of the advisor prompt, the weekly Senate review prompt, and the blog evolution writer prompt.

## Tests

```
python3 -m unittest agent-patterns/tests/test_patterns.py
```
