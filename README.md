# TestPilot

TestPilot runs your Python code with hundreds of inputs, asks you about the results that look odd, and turns your answers into tests. For a pull request, it runs the old and the new code side by side and shows what really changed.

**Try it: https://testpilot-python.vercel.app**

![The home page, with a white test aircraft in an orange wind tunnel](docs/images/home.jpg)

## Why

Code can show what it does. Only a person knows what it was meant to do. Tools that guess the expected result often write tests that lock a bug in place. TestPilot never guesses:

```
Is this right?   shipping(50.0) gives 3.99
                 The description includes 50 itself, but the code leaves it out.
                 “free for orders of 50 or more”
```

Say yes, and it becomes a test. Say no, and it becomes a bug with a failing test.

## What it does

| Step | What happens |
| --- | --- |
| Explore | Calls each function up to a few hundred times, aimed at every limit it finds in the code, and records which lines ran |
| Decide | Picks out crashes, impossible values, broken promises in the description, changed inputs and more, and asks you |
| Prove | Plants small bugs, one at a time, and shows which ones your tests would miss. It offers the example that catches each one |
| Compare | Runs both versions of a pull request on the same inputs and lists each difference in behavior |
| Ship | Writes plain pytest files that need nothing from TestPilot, and runs them |

![A pull request called "Tidy up the rate code" that changes four functions](docs/images/changes.jpg)

![Planted bugs, caught and missed](docs/images/strength.jpg)

## Who it helps

| At work | What they get |
| --- | --- |
| Business experts | Questions as plain sentences, and a report to answer on. No code to read |
| Developers | A pytest file with the limits, crashes and empty cases in it |
| Testers | The unusual cases, and a count of the mistakes their tests would miss |
| Reviewers | Every result that a pull request changes |
| Data analysts | A check of small calculations before they reach a dashboard |

New to testing? The site has a [step-by-step guide](https://testpilot-python.vercel.app/#/help/guide).

## Use it

**On the website.** Paste code, drop files, or give the address of a public pull request. The Python engine runs in your browser, so your code is not uploaded.

**In your terminal.** It needs Python 3.11 or newer and no other packages.

```bash
pip install git+https://github.com/MunagalaDhanush/testpilot-ai

testpilot check src/          # what the code does, and what looks odd
testpilot check src/ --report report.html  # the same in plain words
testpilot ask src/pricing.py  # answer the questions, then write the tests
testpilot pr --base main      # what this branch changed
```

**On every pull request.**

```yaml
name: TestPilot
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  testpilot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: MunagalaDhanush/testpilot-ai@main
```

## How well it works

We ran it on the public functions of 15 modules from Python's standard library, which other people wrote and which have almost no type hints. It got no help and used no AI. Of 98 functions, 87 could run on their own.

| Measure | Result |
| --- | --- |
| Lines that ran, on average | 85% |
| Planted bugs caught by the first examples | 59% of 1,083 |
| After adding the examples it suggests | 64% |
| No input found that shows a difference | 36% |

The last group mixes changes that truly make no difference with code that TestPilot never reached. Run `python bench/standard_library.py` to repeat it.

**Limits.** It cannot know what you meant, so a wrong result that looks ordinary can pass. It skips code that needs the network, files, the clock or random numbers. It tests one call at a time. "No difference found" is evidence and not a proof. On your computer it blocks common side effects, but it is not a jail: do not run code you do not trust.

## AI is optional

Everything above works without AI. With a Gemini key, three buttons appear: ideas for more inputs, a suggested fix, and open questions to the companion. Each idea and each fix is run before you see it.

## How it is built

```mermaid
flowchart LR
  E["testpilot/<br/>Python engine, no dependencies"] --> C[Command line]
  E --> A[GitHub Action]
  E --> B["Your browser<br/>Python in WebAssembly"]
  B -. only for AI .-> S["server/<br/>FastAPI"]
```

| Folder | What is in it |
| --- | --- |
| `testpilot/` | The engine: reads code, chooses inputs, runs them safely, judges results, plants bugs, compares versions, writes tests |
| `server/` | A small FastAPI service for the three AI buttons, with limits |
| `tests/`, `bench/` | Tests for all of it, and the measurement above |
| `web/` | The screens, in React and Three.js. They call the same Python engine, in a web worker |

```bash
pip install -e ".[server]" pytest ruff mypy uvicorn
pytest                                   # engine, command line and service
uvicorn api.index:app --port 8000        # the service
npm install --prefix web && npm run dev --prefix web   # the site
```

The first version of this project, with LangGraph agents and a queue, is kept on the branch `v1-original`.

## Credits

Designed by Dhanush Munagala. The companion's figure is [Particle Agent](https://21st.dev/@movin/components/particle-agent) by Ahmed Raza (MIT). Python runs in the browser thanks to [Pyodide](https://pyodide.org). Other open-source parts are listed in `web/public/THIRD_PARTY_NOTICES.txt`. This project is not related to other tools named TestPilot or Test Pilot.

© 2026 Dhanush Munagala. All rights reserved. See `LICENSE`.
