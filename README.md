# Jev: the wrong way and the right way

[![test](https://github.com/Hijanhv/jev-wrong-vs-right/actions/workflows/test.yml/badge.svg)](https://github.com/Hijanhv/jev-wrong-vs-right/actions/workflows/test.yml)

Jev is easy to call and easy to ask badly. This repo takes eight mistakes, puts a better version next to each one, and scores both on the same labelled examples.

> **Status: no scores yet.** The code is finished and tested offline, but I have not run it against the real Jev API. This page will show the scores, good or bad, once I have.

## What is Jev?

[Jev](https://typesafe.ai) is a model from TypeSafe AI that makes decisions and does not write text. You send it some content and a few questions. It sends back answers your code can use, with probabilities.

| Question type | You ask | You get |
|---|---|---|
| Noul | Is this true? | A probability from 0 to 1 |
| Choice | Which of these? | One option, and a probability for each |
| Score | Where on this scale? | A position on levels you describe |
| Box | Where in this image? | The edges of a box |

```python
from typesafe_sdk import Noul, TypeSafeClient

with TypeSafeClient(model="jev-1.16.0") as client:
    answer = client.system_one(
        state="I was charged twice this month.",
        questions={"billing": Noul(instructions="Is this message about billing?")},
    )
    print(answer.nouls["billing"].noul)
```

Use it to route, filter, flag or check things, many times over. Don't use it to write, to do maths, or for anything a regular expression can settle.

## The eight mistakes

They come from [TypeSafe's own list of weak spots](https://docs.typesafe.ai/model-jaggedness). All the code is in [`experiments.py`](experiments.py).

| Mistake | Wrong | Better |
|---|---|---|
| Vague question | "Is this urgent?" | Spell out what urgent means, and what it doesn't |
| Counting | "How many are fruits?" | Ask about each item, add up in Python |
| Dates | "Was it returned within 30 days?" | Read day, month and year, compare in Python |
| Double negatives | "Is it false that they have not refused..." | "Do they agree to receive emails?" |
| Too much state | Send the whole record | Send the one field that matters |
| Text that argues | "Is this a scam?" | Say that claims inside the message are not evidence |
| Clashing criteria | `true` means "no, not spam" | Make the criteria agree with the question |
| Option order | Trust one ordering | Ask in both orders, average the probabilities |

TypeSafe's list has a ninth, generating text. It is left out because the fix is to use a different model.

Most of these come down to one habit: **let Jev make the judgment, and let your code do everything else.**

## Run it

You need Python 3.10 or newer, and a key from the [TypeSafe console](https://console.typesafe.ai).

```sh
git clone https://github.com/Hijanhv/jev-wrong-vs-right
cd jev-wrong-vs-right
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export TYPESAFE_API_KEY=your-key
python run.py
```

It makes 160 small requests, two for each of the 80 examples. Scores and every wrong answer are saved in `results/`. To run just a few, name them: `python run.py dates counting`.

The tests need no key:

```sh
pip install -r requirements-dev.txt
pytest
```

## Before you use Jev for real

- **Pin the version.** `jev-latest` can move to a new model and shift your numbers. This repo uses `jev-1.16.0`.
- **Pick your own cut-off.** The 0.5 used here is only a starting point. Label some of your own data and see where mistakes start to cost you.
- **Ask for more certainty when more is at stake.** Tagging a ticket at 0.6 is fine. Refunding money at 0.6 is not.
- **Leave a way out.** If nothing may fit, add an "other" option or ask a separate yes/no question. Otherwise Jev has to pick something.
- **A failed request is not a "no".** Treat it as no decision.
- **Send related questions together.** Several questions can share one request.

TypeSafe's [patterns page](https://docs.typesafe.ai/patterns) goes deeper on most of these.

## Limits

- There are only ten examples per mistake, and I wrote them all. The scores will show whether a habit helps here, not how accurate Jev is in general.
- I knew the documented weak spots when I wrote the examples, so they lean towards hard cases.
- The offline tests use a fake network. They check my code, not Jev.
- This is not an official TypeSafe project.

## License

[MIT](LICENSE)
