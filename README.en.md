# auto-bridge

[Português](README.md) · **English**

**A software factory with two Claudes and one owner.** You talk to Claude in the chat. It specifies, reviews and writes the work order. Claude Code
writes the code, tests it and keeps everything in git. Nothing starts without your yes; with autonomy on, the chat's review can count as your yes at delivery.

![You approve, Claude in the chat specifies and reviews, and Claude Code builds and tests, connected by a bridge](docs/imagens/papeis.en.svg)

## Who it is for

Anyone who wants to take a project from the first requirement to delivery, on Windows, without carrying messages between two agents: a consultant, an
analyst, a solo developer. You do not need to know how to code to approve: each reply says, in plain language, what needs your decision.

## Install

Open the **[illustrated guide](https://ricardoshuree.github.io/auto-bridge-ai/docs/instalacao/guia-ilustrado.html)**. Three questions identify your
case, and a text you paste into Claude Desktop leads the rest, one step at a time. The guide and the installation text are in Portuguese for now.

![Does the folder already have code? No code, path A. Existing code, path B](docs/imagens/instalacao.en.svg)

| | Path A · no code yet | Path B · existing code |
|---|---|---|
| **When** | The idea exists, the system does not | The system already exists |
| **First** | Claude gathers the conversations and writes the concept | Claude Code takes an X-ray, changing nothing |
| **Protection** | No code before your yes | No test that used to pass may fail |

Installing creates an `auto-bridge` folder inside your project and adds lines to the end of `CLAUDE.md` and `.gitignore`. Your code does not change. If
you want to leave, one command undoes the installation, with a backup (`uninstall.ps1`).

**What you need:** Windows 10 (1809) or later, Claude Desktop, and a Claude subscription that includes Claude Code. The installer checks for the rest and
installs what is missing: Git, Node, Backlog.md, uv and Python.

## How it works

Work moves in small batches. Each batch starts from a card on the board and ends with your yes, or with the chat's review when autonomy is on.

![Intake, specify, design the batch, build, report back, review and close, with three owner gates](docs/imagens/ciclo.en.svg)

1. **Intake.** The card says what is wanted. The first question is whether it needs to exist.
2. **Specify.** Claude in the chat asks one thing at a time and writes down goals, limits and decisions. **Gate 1: your yes.**
3. **Design the batch.** The specification becomes a *ticket*: a few items, each with what to do, how to test it and when to stop. **Gate 2: your yes** (with autonomy on, your yes to the queue of batches written in the plan counts for the ticket of each batch in it).
4. **Build.** Claude Code (the *developer*) receives the ticket through the bridge and works item by item, with a test, a commit and a push for each. With the *tester* on (the default for a new installation), a program that uses no model runs the tests in a copy of the project at every commit while the developer keeps going, and the batch only closes with the last commit passing; to turn it off, set `tester: false` in the copy's `bridge.yaml`. With the *reviewer* on (also the default), another Claude, in a fresh read-only session, reviews the delivery at the end of the batch and writes an opinion, which is support only: the chat's review is still the one that counts; to turn it off, set `revisor: false` in the copy's `bridge.yaml`.
5. **Report back.** It returns what it did, what it decided and what it did **not** verify.
6. **Review.** Claude in the chat checks the files and the numbers, and explains what is ready. **Gate 3: your yes moves the card to "Delivered".** With autonomy on (the default for a new installation), a chat review that passes every criterion of the method counts as that yes, and the chat delivers the next batch of the queue you approved; to turn it off, set `autonomia: false` in the copy's `bridge.yaml`.
7. **Close.** Lessons, leftovers and measured cost feed the next batch.

**The ticket queue.** With the queue on (the default for a new installation), up to three approved batches, from the same card and the same branch, run one after the other without waiting for the chat in between: the first is delivered as usual, and the others wait in `bridge-notes\fila\`. The queue stops on its own at the first bad sign (an item with a concern, a failing test, a fix asked by the reviewer, a ticket out of shape) and with the Stop button, even in the gap between two batches; whatever did not run keeps waiting. Nothing reaches `main` through the queue: its batches merge no branch, and the chat reviews all of them at the end. It only moves with the tester and the reviewer on; to turn it off, set `fila: false` in the copy's `bridge.yaml`.

Claude in the chat leads the rituals: every reply says which step you are in and what is left to decide. Path B has one extra yes, to check the
portrait of the project before the first change.

## Words used here

| Word | What it means |
|---|---|
| Card | A task on the project board |
| DET (specification) | The document with what will be built and the decisions made |
| Lote (batch) | A small set of items that Claude Code does in one go |
| Bilhete (ticket) | The written request for a batch, and also the answer that comes back |
| Ponte (bridge) | The program that takes the ticket to Claude Code and brings the answer |
| Portão (gate) | The moment when everything waits for your yes (at Gate 3, with autonomy on, the chat's review counts as your yes) |
| Onda (wave) | Several batches with the same goal |
| Placar (scoreboard) | The measured numbers of a batch |
| Roteiro (path) | The steps after installing: A, no code yet, or B, existing code |

## What you can watch

**observa** is a local page that shows the work without using the model. Open it with `start.ps1`. Its screens are in Portuguese.

| Tab | What it shows |
|---|---|
| Ao vivo (live) | What Claude Code is doing now, the running cost and the stop button |
| Ciclo (cycle) | Which step the batch is in |
| Terminal | The running conversation of Claude Code, read-only: the request, the replies and each action with a summary of its result |
| Trilha (timeline) | How long each batch took |
| Placar (scoreboard) | Cost, time, tests and items for each batch |
| Backlog | The project board, with the cost and tests of each card |
| Configurações (settings) | The cost warning, the optional automatic stop and the installation check |

[![The observa Terminal tab: Claude Code's conversation scrolls behind a blurred strip, where an orange cable car crosses a bridge from left to right](docs/telas/terminal.svg)](https://ricardoshuree.github.io/auto-bridge-ai/docs/telas/terminal.html)

The image is an example of the Terminal tab, whose screen is in Portuguese; a click opens the page, so you can scroll the conversation.

## Principles

- **Owner gates.** The size of the work changes the ceremony, never the approval.
- **Measured numbers, never estimates.** With no measurement, it shows "—".
- **Visible errors.** Anything not checked is reported as "not verified".
- **Nothing is deleted.** What goes out of use moves to quarantine, with a backup.
- **Nothing beyond the request.** An extra idea comes back as a suggestion, not as code.
- **Confirm before coding.** Options, one recommendation, and the decision is yours.

The reasons are in [principios.md](knowledge-bridge/principios/principios.md) and the full cycle is in [ciclo.md](knowledge-bridge/ciclo/ciclo.md), both in
Portuguese.

## Where the rituals came from

The method combines our own practice with ideas from open projects, adapted as text. **None of their plugins is installed, and no code was copied.**

| Project | What we adopted |
|---|---|
| [Superpowers](https://github.com/obra/superpowers) | Specify before coding, one question at a time; decisions marked by author; a cold read by someone who did not see the conversation; test before code; a status for each item; two review verdicts |
| [Ponytail](https://github.com/DietrichGebert/ponytail) | "Does this need to exist?"; the least code that solves the problem; tests according to risk; the list of what is never cut; recorded debt; a method that measures itself |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | Requirements written as change: what is added, what is modified and what is removed |
| [GitHub Spec Kit](https://github.com/github/spec-kit) | Cross-check: every requirement has an item, and every item has a requirement |

What was adopted and rejected from each one, with the version consulted, is in [origens](knowledge-bridge/origens). Credits are in [NOTICE.md](NOTICE.md).

## What is here

| Folder | Contents |
|---|---|
| [docs](docs) | The installation guide and five user guides |
| [knowledge-bridge](knowledge-bridge) | The method: principles, cycle, templates, rules, lessons and origins |
| [tools-bridge](tools-bridge) | The bridge, observa, the scoreboard, the checks, the tester and the reviewer |
| [templates](templates) | What each project receives |
| [tests](tests) | auto-bridge's own tests, which do not go into your project |

## What's new

Newest first. To bring a new version into a project that already uses the method, see
[guide 04](docs/04-atualizar-o-metodo.md).

### 0.6.1

- In observa's Terminal tab, a bridge with a moving cable car stays fixed at the top, and the conversation scrolls behind it.
- On a narrow screen, observa's tab menu wraps onto more lines, with no sideways scrolling.
- The README shows an example screen of the Terminal tab; a click opens the page, so you can scroll the conversation.

### 0.6.0

- One command updates a project's auto-bridge (`update.ps1`): it checks, shows what changes, asks and does everything
  on a separate branch, with a backup and one commit; if something fails, the project goes back to how it was.
- The installation prompt recognizes an auto-bridge already installed and guides the update, from your yes to the restart.
- In observa, hovering over step 2 of the cycle shows the batch ticket's summary, and a click opens the whole ticket,
  read-only.

### 0.5.1

- The installation asks whether the project's repository is public and warns, before the first push, what everyone will see.
- The doctor warns about a test file outside the tester's parts, and the tester warns when the parts change mid-batch.
- The cycle drawing and the illustrated guide show autonomy: at Gate 3, the chat's review can count as your yes.
- Invalid numbers that reach observa and the bridge (port, size, pid) are refused with a clear message, never with
  an internal error.

### 0.5.0

- Chat autonomy: the chat's review that passes the method's criteria counts as your yes at delivery.
- The tester, a program that uses no model, runs the tests at every commit; the batch only closes with the last passing.
- The reviewer, another read-only Claude, reviews the batch at the end and writes an opinion, which is support only.
- The ticket queue runs up to three approved batches in a row and stops on its own at the first bad sign.
- All four come on in a new installation and turn off in `bridge.yaml`; whoever updates keeps all four off until
  turning each one on, as guide 04 explains.
- In the Ao vivo tab, the "Onde estamos" block shows the step and what comes next, the blocks move and the steps fold.
- The Terminal tab shows the running conversation of Claude Code, read-only.
- The empty black window that opened at every batch no longer appears.

### 0.4.0

- One command undoes the installation (`uninstall.ps1`): it first only checks, then removes the bridge, the
  `auto-bridge` folder and the lines it added, with a backup, and warns when another branch still has the method.
- `doctor.ps1` proves the bridge answers: it starts the bridge the way Claude Desktop does and counts the tools.
- With an error in `bridge.yaml`, delivery refuses before starting and names the field, the value and the fix.
- When updating the method, `iniciar.py --regerar` regenerates the instructions and keeps what you wrote by hand.
- In observa, table numbers are centered, every batch shows up in the status table, and "0 errors" no longer counts
  as a failure.
- The illustrated guide explains that the chat comes back on its own to fetch the result, and the first work order in
  guide 02 already names your project's main branch.
- Tests that do not fit in the time of one command are split, so the batch does not stop without an answer.

### 0.3.0

- The chat follows the batch to the end: when it delivers, it schedules a return to the conversation and fetches the
  result without you asking.
- The return only checks and reports: another batch, the merge and publishing wait for your yes.

### 0.2.0

- Each card works on its own branch, and the main branch only receives the work after your yes.
- In observa, the tab icon got a blinking eye, in the color of the batch state.
- On the public page, the illustrated guide's links open the formatted texts on GitHub.

## Current limits

- Runs on Windows. There is no macOS or Linux support.
- One batch at a time in each project.
- The guides, the screens and the messages are in Brazilian Portuguese.
- The cost shown is an equivalent, based on list prices. It is not your bill.

## License

[MIT](LICENSE) · created by [@ricardoshuree](https://github.com/ricardoshuree)
