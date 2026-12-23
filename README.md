# traceroot for Dify

[traceroot](https://traceroot.ai) is the open-source platform that continuously improves your AI agents. This plugin lets a Dify workflow, chatflow or agent read from your traceroot project: agent runs, the failures that keep coming back, and evaluation results.

Every tool is read-only.

- **Source code:** https://github.com/traceroot-ai/traceroot-dify-plugin
- **Support:** open an issue in that repository or write to founders@traceroot.ai

## Tools

| Tool | What it returns |
|---|---|
| **List traces** | Recent agent runs with time, duration, errors, tokens, cost and a link. Filter by time, errors, name, user or signal |
| **Get a trace** | The steps of one run with status, error message, model, tokens and cost. Prompts, inputs and outputs are optional |
| **List signals** | Recurring problems, each with its status and how often it was hit. A signal groups traces that failed the same way |
| **Get a signal** | One recurring problem with its recent traces, latest summary and root cause analysis, when one exists |
| **List evaluation runs** | Recent evaluation runs with the version each one tested |
| **Get an evaluation run** | Number of results and errors, mean scores, and metrics such as duration and cost |

## Set up

You need a traceroot project with data in it. [Get started with tracing](https://traceroot.ai/docs/tracing/get-started) shows how to send the first trace. Signals come from [detectors](https://traceroot.ai/docs/detectors/introduction), so turn on at least one detector to use the signal tools.

1. In [traceroot](https://app.traceroot.ai), open your project's settings and create an API key with **Read only** access, which is all the plugin needs. Copy it right away, because the full key is shown once.
2. In Dify, open the installed traceroot plugin and add an authorization.
3. Paste the key into **Project API key**.
4. Keep **Base URL** as `https://app.traceroot.ai` for traceroot Cloud. If you host traceroot yourself, enter the address of your API, for example `https://traceroot.example.com`.
5. Save. The plugin checks the key with traceroot before Dify stores it.

A key belongs to one project. To read from another project, add a second authorization with that project's key.

### Connection requirements

Tested on self-hosted Dify 1.21.0 with traceroot Cloud.

The base URL must start with `https://`. Plain `http://` is accepted only for an address on your own machine or private network, such as `http://localhost:8000` or a Docker service name, so the key never crosses the internet unencrypted. The plugin sends `GET` requests to `/api/v1/public/` on that address and to no other host.

## Examples

**Ask an agent what is failing.** Add the traceroot tools to a Dify agent and ask: "Which problems is our support agent running into, and what causes the most frequent one?" The agent calls **List signals**, then **Get a signal**.

**Send a daily failure report.** In a workflow with a schedule trigger, add **List signals** with status **Open**, pass its `text` output to an LLM node that writes the summary, and send the result to your team's chat.

**Check a fix.** Run **List evaluation runs**, then **Get an evaluation run** for the run before the change and the run after it, and compare the scores. Compare runs of the same evaluation and dataset version only. **Get a signal** also shows whether a resolved problem has come back.

## Outputs

Each tool returns `text` and `json`, plus named variables you can select in later workflow nodes, such as `traces`, `signals`, `root_cause` and `scores`.

Long inputs and outputs are shortened, and **Get a trace** returns up to 200 steps. A longer run keeps its failed steps first, then its earliest ones; `error_count` and `spans_left_out` cover the whole run. Open `trace_url` to see all of it. An answer larger than 8 MB is refused with a message; read that trace without inputs and outputs.

**Get a signal** returns `root_cause` only when traceroot confirms the analysis belongs to that signal. Otherwise `root_cause` is empty and `details_note` says why, for example when the analysis ran on a trace that raised several signals, or on a trace whose hit may have been moved from another signal.

## If something fails

| Message | What to do |
|---|---|
| `traceroot rejected the API key` | Create a new key in the project's settings and update the authorization |
| `Could not reach traceroot at ...` | Check the base URL, and that your Dify server can reach it |
| `Trace not found`, `Signal not found`, `Evaluation run not found` | The ID belongs to another project, or the trace is older than your plan's retention |
| `The base URL must start with https://` | Use the `https://` address of your traceroot API |
| `The answer from traceroot is larger than 8 MB` | Turn off inputs and outputs in **Get a trace**, or ask for fewer items |
| `traceroot's rate limit was reached` | Wait for the time in the message, or call the tool less often |

## Privacy

Traces can hold your users' data. Read [PRIVACY.md](PRIVACY.md) before you pass trace content to a model.
