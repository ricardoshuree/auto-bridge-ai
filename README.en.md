# auto-bridge · for software development, not for automation

[Português](README.md) · **English**

> **auto-bridge is meant for developing software:** from the requirement to code that is tested and kept in git. It is not a tool for automating tasks,
> routines or processes.

**A software factory with two Claudes and one Product Owner.** You talk to Claude in the chat. It specifies, reviews and writes the work order. Claude Code
writes the code, tests it and keeps everything in git. Nothing starts without your yes; with autonomy on, the chat's review can count as your yes at delivery.

![You approve, Claude in the chat specifies and reviews, and Claude Code builds and tests, connected by a bridge](docs/imagens/papeis.en.svg)

## Who it is for

Anyone who wants to take a project from the first requirement to delivery, on Windows, without carrying messages between two agents: a consultant, an
analyst, a solo developer. You do not need to know how to code to approve: each reply says, in plain language, what needs your decision.

## When to use it and when not to

| Use it to | Do not use it to |
|---|---|
| Build a system, from the first requirement to delivery | Schedule tasks or run daily routines |
| Evolve a system that already exists without breaking what works | Connect apps to each other, as an automation tool does |
| Keep every decision, test and cost next to the code | Have several agents writing to the same project at the same time |

The system you build with it can automate anything you like. auto-bridge is the factory, not the product.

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

Work moves in small Sprints (the name comes from Scrum, but our Sprint lasts hours and closes by scope, not by calendar). Each Sprint starts from a Backlog Item on the board and ends with your yes, or with the chat's review when autonomy is on.

![Backlog, Refinement, Sprint Planning, Sprint, Increment, Sprint Review and Retrospective, with three Product Owner Gates](docs/imagens/ciclo.en.svg)

1. **Backlog.** The Backlog Item says what is wanted. The first question is whether it needs to exist.
2. **Refinement.** Claude in the chat asks one thing at a time and writes down goals, limits and decisions. **Gate 1: your yes.**
3. **Sprint Planning.** The specification becomes a *ticket*: a few tasks, each with what to do, how to test it and when to stop. **Gate 2: your yes** (with autonomy on, your yes to the queue of Sprints written in the plan counts for the ticket of each Sprint in it).
4. **Sprint.** Claude Code (the *developer*) receives the ticket through the bridge and works task by task, with a test, a commit and a push for each. With the *tester* on (the default for a new installation), a program that uses no model runs the tests in a copy of the project at every commit while the developer keeps going, and the Sprint only closes with the last commit passing; to turn it off, set `tester: false` in the copy's `bridge.yaml`. With the *reviewer* on (also the default), another Claude, in a fresh read-only session, reviews the delivery at the end of the Sprint and writes an opinion, which is support only: the chat's review is still the one that counts; to turn it off, set `revisor: false` in the copy's `bridge.yaml`. The Sprint runs in a separate process that starts outside Claude Desktop's process group: closing Claude Desktop does not stop it. **When Claude Desktop updates itself, the Sprint keeps running** (proven with Claude Desktop force-closed, the way an update closes it). If the computer does not allow starting it that way (an antivirus, for example), it starts the old way, and the delivery's answer warns that it will not survive a Claude Desktop update.
5. **Increment.** In the return ticket, it reports what it did, what it decided and what it did **not** verify.
6. **Sprint Review.** Claude in the chat checks the files and the numbers, and explains what is ready. **Gate 3: your yes moves the Backlog Item to "Delivered".** With autonomy on (the default for a new installation), a chat review that passes every criterion of the method counts as that yes, and the chat delivers the next Sprint of the queue you approved; to turn it off, set `autonomia: false` in the copy's `bridge.yaml`.
7. **Retrospective.** Lessons, leftovers and measured cost feed the next Sprint.

**The ticket queue.** With the queue on (the default for a new installation), up to three approved Sprints, from the same Backlog Item and the same branch, run one after the other without waiting for the chat in between: the first is delivered as usual, and the others wait in `bridge-notes\fila\`. The queue stops on its own at the first bad sign (a task with a concern, a failing test, a fix asked by the reviewer, a ticket out of shape) and with the Stop button, even in the gap between two Sprints; whatever did not run keeps waiting. Nothing reaches `main` through the queue: its Sprints merge no branch, and the chat reviews all of them at the end. It only moves with the tester and the reviewer on; to turn it off, set `fila: false` in the copy's `bridge.yaml`.

Claude in the chat leads the rituals: every reply says which step you are in and what is left to decide. Path B has one extra yes, to check the
portrait of the project before the first change.

## A real Sprint

This example comes from auto-bridge itself, on December 30, 2026.

| | |
|---|---|
| **The request** | Turn the helpers on and off from the settings screen, and open the progress page on a phone |
| **Tasks** | 4 of 4 done |
| **Tests** | 2510 passed, none failed |
| **Time** | 1 h 40 min |
| **Cost** | US$ 14.55, plus US$ 1.56 for the reviewer |
| **What the review found** | With phone access on and the page not restarted, the next delivery did not open the page. No test had caught it |
| **What happened** | The request was not marked as delivered: the fix became the first task of the next Sprint |

Across the 68 auto-bridge Sprints that ran in one go, up to January 1, 2027, the middle half took 30 to 78 minutes and cost US$ 4.05 to US$ 10.06, not
counting the reviewer. The cost is an equivalent, based on list prices: it is not the bill.

## Words used here

| Word | What it means |
|---|---|
| Item do Backlog (Backlog Item) | A request on the project board (formerly card) |
| DET (specification) | The document with what will be built and the decisions made |
| Sprint | A small set of tasks that Claude Code does in one go; it lasts hours and closes by scope |
| Tarefa (task) | One step of the ticket, with a test, a commit and a push |
| Bilhete (ticket) | The written request for a Sprint, and also the answer that comes back |
| Ponte (bridge) | The program that takes the ticket to Claude Code and brings the answer |
| Gate | The moment when everything waits for your yes (at Gate 3, with autonomy on, the chat's review counts as your yes) |
| Release | Several Sprints with the same goal |
| Métricas (metrics) | The measured numbers of a Sprint |
| Product Owner | You, the owner of the project, who gives the yes at the Gates |
| Roteiro (path) | The steps after installing: A, no code yet, or B, existing code |

## What you can watch

**observa** is a local page that shows the work without using the model. Open it with `start.ps1`. Its screens are in Portuguese.

| Tab | What it shows |
|---|---|
| Ao vivo (live) | What Claude Code is doing now, the forecast for each task, the running cost and the stop button |
| Ciclo (cycle) | Expected and actual for each Sprint, and this computer's speed, with the Ajustar (tune) button |
| Terminal | The running conversation of Claude Code, read-only: the request, the replies and each action with a summary of its result |
| Trilha (timeline) | How long each Sprint took |
| Métricas (metrics) | Cost, time, tests and tasks for each Sprint |
| Backlog | The project board, with the cost and tests of each Backlog Item |
| Configurações (settings) | The cost warning, the optional automatic stop, the helpers (Tester, Revisor, Fila and Autonomia), the installation check, whether observa checks for a new version, and network access |
| Upgrade | The new version, with what changed, and the button that updates the project: it checks, swaps the files, restarts Claude Desktop and follows each step up to what is left for you to do |

[![The observa Terminal tab: Claude Code's conversation scrolls behind a blurred strip, where an orange tram crosses a bridge from left to right](docs/telas/terminal.svg)](https://ricardoshuree.github.io/auto-bridge-ai/docs/telas/terminal.html)

The image is an example of the Terminal tab, whose screen is in Portuguese; a click opens the page, so you can scroll the conversation.

## Principles

- **Product Owner Gates.** The size of the work changes the ceremony, never the approval.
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
| [Superpowers](https://github.com/obra/superpowers) | Specify before coding, one question at a time; decisions marked by author; a cold read by someone who did not see the conversation; test before code; a status for each task; two review verdicts |
| [Ponytail](https://github.com/DietrichGebert/ponytail) | "Does this need to exist?"; the least code that solves the problem; tests according to risk; the list of what is never cut; recorded debt; a method that measures itself |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) | Requirements written as change: what is added, what is modified and what is removed |
| [GitHub Spec Kit](https://github.com/github/spec-kit) | Cross-check: every requirement has a task, and every task has a requirement |

What was adopted and rejected from each one, with the version consulted, is in [origens](knowledge-bridge/origens). Credits are in [NOTICE.md](NOTICE.md).

## Comparison with Maestri and Orca

[Maestri](knowledge-bridge/origens/maestri-orca.md) and [Orca](https://github.com/stablyai/orca) also work with coding agents, but they solve a different
problem: running several at once and seeing what each one does. auto-bridge is about deciding what to do, checking what was done and keeping the
project's memory.

### Criteria table (updated January 1, 2027)

Scores from 1 to 5. The highest in each row is in bold.

| Criterion | auto-bridge | Maestri | Orca |
|---|:---:|:---:|:---:|
| Governance and checking | **5** | 2 | 3 |
| Project memory between sessions | **5** | 3 | 2 |
| Parallelism and throughput | 2 | 4 | **5** |
| Visibility of what the agents do | 4 | **5** | 4 |
| Code review | **4** | 3 | **4** |
| Product Owner effort per Sprint | **4** | 3 | 3 |
| Domain knowledge | **5** | 1 | 1 |

**How to read it.** The scores are the judgment of the people who make auto-bridge, not a measurement. Maestri and Orca were not installed: the sources
are their websites and documentation. Three criteria (governance, memory and domain) are exactly what this method was created to solve. Variety of
agents, operating systems and phone use got no score, and the other two are ahead on those.

> **Note: what parallelism costs.** We measured two developers at the same time against one working in sequence, on January 1, 2027.
>
> | Both change | Cost | Time | Extra work for the merge |
> |---|---|---|---|
> | Separate files | **+39%** on average (+30% and +49%) | 26% and 11% shorter | 1.2 s, no conflict |
> | The same files | **+136%** on average (+161% and +115%) | 19% and 11% **longer** | A conflict in both rounds: one more Claude Code session, of about 40 s, just to solve it |
>
> The merge session alone cost the equivalent of 72% and 61% of all the work done in sequence. The cost also rises because each developer reads the
> project from scratch. That is why auto-bridge keeps one developer at a time and gains time with parallel tests and the queue.
> The measurement applies to small tasks, in auto-bridge itself, with two rounds of each.

### Full comparison table

| | auto-bridge | Maestri | Orca |
|---|---|---|---|
| **What it is** | A method with fixed roles: the chat plans and reviews, Claude Code builds, you approve | An infinite canvas with terminals, notes and browsers | A development environment for agents in parallel |
| **How work is split** | A message with tasks and the status of each one | A "Maestro" agent recruits others and gives each one a responsibility | Tasks with a specification, dependencies and a status |
| **Work at the same time** | One developer at a time, parallel tests and a queue of up to three Sprints | Floors, each with its own branch and folder | One isolated environment per task |
| **Checking** | Automatic tester, independent reviewer and the chat's review | Shows the changes before the merge and stops on a conflict; follows pull requests | Line comments, sent together to the agent; follows pull requests |
| **Do tests block delivery?** | Yes, with the tester on (the default) | No automatic block documented | No automatic block found in the documentation we read |
| **Project memory** | Specification, lessons, messages and metrics in git, plus the Claude Project | Notes that survive an agent restart | No memory of its own: it uses the agent's instruction files |
| **Phone** | The page opens over the local network; it sends no alerts | App, with alerts | App, with alerts and replies to the agent |
| **Agents supported** | Claude Code only | Claude Code, Codex, OpenCode and a plain shell | 27 listed, and other terminal agents |
| **Systems** | Windows | macOS, Windows and Linux | macOS, Windows and Linux |
| **Price** | Free, plus the Claude subscription | Free with 1 workspace; Pro for R$ 95 (Brazilian price), paid once; plus the agents' subscriptions | Free, plus the agents' subscriptions |
| **Code** | Open (MIT) | Closed | Open (MIT) |
| **Usage data** | Collects none; Claude follows its own policy | Says it collects none; the agents follow their own policies | Collects anonymous usage data; you can turn it off |
| **Version consulted** | 0.9.0 | 0.36.1 for Windows | 1.4.329 |

Consulted on January 1, 2027. Both change quickly: check their websites before deciding.

## What is here

| Folder | Contents |
|---|---|
| [docs](docs) | The installation guide and five user guides |
| [knowledge-bridge](knowledge-bridge) | The method: principles, cycle, templates, rules, lessons and origins |
| [tools-bridge](tools-bridge) | The bridge, observa, the metrics, the checks, the tester and the reviewer |
| [templates](templates) | What each project receives |
| [tests](tests) | auto-bridge's own tests, which do not go into your project |

## What's new

Newest first. To bring a new version into a project that already uses the method, see
[guide 04](docs/04-atualizar-o-metodo.md).

### 0.9.0

- In the **Ao vivo** (live) tab, each task of the Sprint shows how long it usually takes and, while it runs, around
  what time it should finish. The forecast comes from the Sprints that have already finished; a task that goes past
  what was expected turns amber.
- The **Ciclo** (cycle) tab is new: a chart with each Sprint's duration, cost and speed, compared with what was
  expected. A click on a point shows what the Sprint did. The "Onde estamos" (where we are) flow stays only in the
  Ao vivo tab.
- At the top of the Ciclo tab, the **Este computador** (this computer) card says whether the bridge is slow here. If it
  is, the **Ajustar** (adjust) button takes Windows' power brake off the bridge's programs (Windows asks once, in an
  administrator window), and **Desfazer** (undo) puts it back as it was. The bridge measures its speed at the start of
  each Sprint.
- **Network access** is turned on in one step: in the Configurações tab, tick **Permitir abrir pela rede** (allow
  opening over the network) and save. With the port closed, Windows asks once to allow it through the firewall; then
  observa restarts by itself, and the page comes back by itself. `doctor.ps1` says whether the page opens over the
  network, and `uninstall.ps1` undoes the firewall change.
- The tab that was called **Update** is now **Upgrade**. If you are on 0.8.0, you update with its button, which there
  still shows the name Update; if you are on 0.7.0 or earlier, once by the command (`update.ps1`).
  [Guide 04](docs/04-atualizar-o-metodo.md#da-080-para-a-090) (in Portuguese) explains both paths.
- Tests run faster, without testing less, and Windows no longer slows down the bridge, the tester or the programs they
  start.

### 0.8.0

- observa's **Upgrade** tab tells you when there is a new version (a 🔔 in the menu) and updates the project with one
  click: it checks, swaps the files, restarts observa and Claude Desktop and follows each step up to what is left for
  you to do, with Copy buttons for the Project's Instructions and for the new-conversation request.
  [Guide 04](docs/04-atualizar-o-metodo.md#o-caminho-de-um-botão-a-aba-upgrade) (in Portuguese) explains each step.
- observa checks the published version at most once a day, sending nothing about the project. In the Configurações
  tab, the **Conferir sozinho** (check by itself) box turns every check off.
- If you are on an earlier version, you update to 0.8.0 **once by the command** (`update.ps1`, with the ready command
  in the Configurações tab); from then on, by the button.
- The button was tested on copies, with a stand-in Claude Desktop, and then, on January 1, 2027, with the real one:
  51 seconds from the click to the end.
- **The thriftier tester**, optional: with `suite_completa: no_fim`, each commit runs only the fast parts, and the
  whole suite runs on request and always on the last code commit, which is the only "passed" that closes the Sprint.
  A part that only goes over the time limit runs once more, alone and with twice the time; code identical to a commit
  that already passed the whole suite reuses that result; `pastas_de_registro` says what is only a record. If you turn
  nothing on, the tester is the same as always. [Guide 03](docs/03-dia-a-dia.md) (in Portuguese) has the steps to
  pick the fast parts.
- The proof that a Sprint survives a Claude Desktop update: in a re-enactment, with Claude Desktop force-closed as an
  update does, a test program started by the bridge the same way as a Sprint kept running.

### 0.7.0

- The method, the screens and the messages use Scrum names: Sprint, Task, Backlog Item, Metrics, Product Owner and
  the others, in the before-and-after table of [guide 04](docs/04-atualizar-o-metodo.md#nomes-que-mudaram) (in
  Portuguese). Requests and tickets with the old names still work.
- In observa's Configurações (settings) tab, Tester, Revisor (reviewer), Fila (queue) and Autonomia (autonomy)
  turn on and off with a checkbox.
- observa can open on your phone, over the local network. It comes off; when on, anyone on the same Wi-Fi sees the
  screen, with no password.
- The command that updates the project's auto-bridge appears ready in the Configurações tab, with a copy
  button.
- `start.ps1` brings observa up faster: it checks the firewall in under a second.
- The Sprint starts outside Claude Desktop's process group: closing Claude Desktop does not stop it, **and when Claude
  Desktop updates itself, the Sprint keeps running** (proven later in a re-enactment of the update, with a test program
  started the same way as a Sprint).
- To update: no Sprint running, your `bridge.yaml` change saved in a commit, `update.ps1`, a restart of Claude Desktop
  and observa, and `soul.md` pasted again into the Project's Instructions, because the names changed in it.

### 0.6.1

- In observa's Terminal tab, a bridge with a moving tram stays fixed at the top, and the conversation scrolls behind it.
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

## What stays on your computer and what leaves it

| | What happens |
|---|---|
| **Code, messages and metrics** | They stay in the project folder and its git |
| **What Claude reads** | It goes to Anthropic, as in any use of Claude, under the terms of your subscription |
| **Remote repository** | Claude Code pushes each commit to the address you configured. If it is public, anyone can also see the `auto-bridge` folder, with the messages and the metrics |
| **Progress page** | It only opens on this computer. Network access is one step in the Configurações tab (Windows asks once to allow it through the firewall); then anyone on the same Wi-Fi can see it, with no password |
| **New version** | observa reads two public files on GitHub, at most once a day, and sends nothing from the project. You can turn this off |

auto-bridge has no server of its own and collects no usage data.

**Client data:** the folder you name in `bridge.yaml` does not go into git. That does not stop Claude Code from reading its files while it works: if some
data must not leave the computer, keep it outside the project folder.

## Frequently asked questions

**Do I need to know how to code?** Not to approve: each reply says, in plain language, what needs your decision. You need to know what you want and check
that the result does the job.

**How much does it cost?** auto-bridge is free. You pay for the Claude subscription, and each Sprint uses part of its usage limit. The screen shows the
equivalent cost as it runs.

**Can I use it on a project that already has code?** Yes, with path B. The first Sprint only reads the project and draws a portrait of it, changing nothing.

**Can I stop halfway?** Yes. The stop button ends the Sprint when the current task finishes, with the work saved in git, or right away.

**How do I undo it?** With `uninstall.ps1`. It first only shows what it would do, then removes everything it added, with a backup. Your code stays.

## Current limits

- Runs on Windows. There is no macOS or Linux support.
- One Sprint at a time in each project.
- The guides, the screens and the messages are in Brazilian Portuguese.
- The cost shown is an equivalent, based on list prices. It is not your bill.

## License

[MIT](LICENSE) · created by [@ricardoshuree](https://github.com/ricardoshuree)
