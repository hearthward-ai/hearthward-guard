# Hearthward guard

Hearthward is a hobby project: a private AI assistant that runs on your own computer, for you or your
family, for planning and everyday personal help (calendar, messages, deadlines). This repository holds its
**guard**, the part that lets an assistant read outside text (chat, email, attachments, web pages, tool
output) while lowering the chance that the text takes control of it.

> **The guard cannot fully protect itself or your passwords.** An assistant that may change files or run
> commands can also change Hermes or its add-ons and so switch the guard off, and the reply filter misses many
> passwords. Leave those tools off unless you need them (the [install guide](guard/INSTALL.md#37-make-hermes-safer-before-it-goes-online) turns them off for chat apps only),
> and keep passwords out of your chats with the assistant and out of files it can read.

**In short:** the guard does not find every hidden order, and in its default setup it misses most of them. Your
backstop is the setting `knock.taint: deny` (the default): once the guard has noticed that the assistant read text
from other people or from the web, tools that send messages, change files or run code are refused for the rest of
that conversation. **Leave it on `deny`.** Its gaps:

- **It does not notice all outside text.** Saved memory, project files that Hermes loads by itself, descriptions of
  downloaded skills, files you add to a terminal chat, and some answers from Spotify or Home Assistant do not set
  it off. Text that you paste in yourself usually does not, either. Nor does a message that arrives while the
  assistant is still working, if it goes into the running answer: a quote, a file, a message from somebody else in
  a shared chat, or a held message that you release. Release held messages only when the assistant has finished.
- **Sometimes it only asks.** After output from your own computer only, such tools ask you instead of being refused.
  Mail, web pages or files that reach the assistant through a program or folder on your computer often count as
  that, too. Read these requests carefully.
- **It ends with the conversation.** A new one starts without it, even if files or memory from the old one are
  still there.
- **It does not stop the assistant from misleading you in its answers.** Most reading and web searches stay possible,
  and a web address or a search can itself carry words from your conversation out.
- **Two small exceptions:** terminal commands from a short list that only read stay allowed. Actions in Spotify, Home
  Assistant or a kanban board ask you when the only outside text was that service's own output.

Built with AI assistance: I decide what gets built and how it should behave, and AI tools help write and
review the code. Every release has to pass the full test suite before it goes out.

The guard is a plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent) (Nous Research, MIT
licence). It has three parts:

- **Threshold**: untrusted text is scanned (rules, plus an optional tool-less local model check) and
  suspicious messages are held for the owner, who answers `follow <id>` or `ignore <id>`.
- **Knock**: a policy on tool calls. A never-allowed list, tool allowlists and the `knock.taint` rule described
  above decide which actions run, which are refused and which ask the owner first.
- **Gatehouse**: a filter on replies (secrets, hidden characters, data-carrying links).

Pictures can also be read (Tesseract OCR) and checked for common scam signs, in English and Chinese.

## Project status (December 2026)

The guard is in maintenance mode while I build a new core for the assistant it protects.

- New features are paused until the new core is ready.
- Security fixes are still planned here. Please keep reporting problems as described in [SECURITY.md](SECURITY.md).
- The Hermes Agent versions that this version was tested with are named under [Status](#status).

The next major version of the guard is planned for the new core. When it ships, I will say here how long this version keeps getting security fixes.

## Install and settings

- **[Install guide](guard/INSTALL.md)** ([简体中文](guard/INSTALL.zh-CN.md)): step by step, from an empty
  computer (Linux, or Windows with WSL) to a running, checked guard. No programming knowledge needed.
- **[Settings reference](guard/SETTINGS.md)** ([简体中文](guard/SETTINGS.zh-CN.md)): every setting, with
  its default, what it does, when to change it and a recommendation.

## What is here

| Folder | Contents |
|---|---|
| `guard/` | The plugin (`guard/hearthward_guard/`, with `plugin.yaml`), its tests, `tools/preflight.py`, and the guard's own [README](guard/README.md) with settings and limits. |
| `bench/` | A benchmark kit: `bench/attacks/` generates and runs prompt-injection and scam test cases against the guard; the rest measures a local model's speed as an agent brain. See [bench/README.md](bench/README.md) and [bench/attacks/README.md](bench/attacks/README.md). |
| `DATASETS.md` | Public attack datasets the benchmark can import. None are included; sources, licences and download steps are listed. |

## Status

Pre-release (guard 0.9.5). It has been developed against Hermes Agent 0.23.1 and tested on 0.23.1 and 0.23.3 (`requires_hermes`
in `plugin.yaml`) on one setup, and the tests use stand-ins for Hermes, not a live gateway. Expect rough edges.

## Run the tests

Python 3.10 or newer, standard library only:

```
cd guard
python -m unittest discover -s tests -t .
```

(The Tesseract integration tests skip themselves when the engine is not installed.)

## What the guard cannot do

By default the guard uses rules only. In our tests of November 2026 they held about 1 in 6 plainly worded attacks
and none of the orders hidden inside documents. An optional local model check catches much more; the recommended
model needs about 24 GB of free memory. Rewordings, new tricks and unusual file types can still get past both.

Encoded text is a gap of its own: in our own test, 82 of 109 ways of wrapping an order in it passed without any
notice (see [the guard's limits](guard/README.md#rules-limits)). The scam check misses some scams, too: "no clear
signs" is not a promise that something is safe.

## Disclaimer

- A personal hobby project, provided as-is with no warranty of any kind (see the Apache-2.0 licence).
- Not financial, legal, medical or professional advice.
- Local AI models make mistakes. Check anything important yourself.
- The guard is best-effort: it lowers prompt-injection risk but cannot promise to stop every attack.
- You are responsible for your own data, your own accounts, and following each service's terms.
- Not affiliated with or endorsed by Nous Research / Hermes Agent, Google, or any model maker.
- The guard never asks for your passwords. Keys and logins stay on your machine and are entered by you.

## Licence

Apache-2.0, see [LICENSE](LICENSE).

Exception: `bench/prompts/hermes_prompt.json` and the quoted Hermes strings listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) are MIT (Copyright (c) 2025 Nous Research); see that file.

Comments in the code such as `(review M5)` or `(lab re-test 2 bug 3)` refer to internal review and test rounds; those reports are not published.