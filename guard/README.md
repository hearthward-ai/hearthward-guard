# hearthward-guard

A Hermes Agent plugin that checks what reaches the model and what leaves it. It fails closed: when a check
breaks off, the text is held. A trick that no rule knows still passes.

> **The guard cannot fully protect itself or your passwords.** An assistant that may change files or run
> commands can also change Hermes or its add-ons and so switch the guard off, and the reply filter misses many
> passwords. Leave those tools off unless you need them (the [install guide](INSTALL.md#37-make-hermes-safer-before-it-goes-online) turns them off for chat apps only),
> and keep passwords out of your chats with the assistant and out of files it can read.

- **Threshold** checks inbound chat, quoted text, attachments, picture text and tool results for text
  aimed at the AI (rules, plus an optional tool-less model check).
- **Holds** keep suspicious messages for the owner, who answers `follow <id>` or `ignore <id>`.
- **Gatehouse** filters replies (secrets, hidden characters, data-carrying links).
- **Knock** decides which tool calls may run.

Settings live under `plugins.entries.hearthward-guard.settings`. To install, follow the
[install guide](INSTALL.md) ([简体中文](INSTALL.zh-CN.md)). Every setting is explained in the
[settings reference](SETTINGS.md) ([简体中文](SETTINGS.zh-CN.md)); the code that reads them is
`hearthward_guard/common/config.py` (and `knock/config.py`). Run `tools/preflight.py` before the first start.

## Rules: limits

- **Encoded text.** The guard does not find every hidden order. It opens common encodings (such as base64 and hex)
  in their usual forms. Text that is packed, encrypted, written in another code, cut into pieces or placed in an
  unusual spot can pass without any notice: in our own test, 82 of 109 ways of wrapping an order passed. Plain
  sentences that ask the assistant to decode something can pass too. Do not rely on the scan alone: keep
  `knock.taint` on `deny`. That setting has gaps of its own (see "In short" in the [main README](../README.md)).
- **What was opened** is read to the end. A copy of it that is also turned round (rot13 or reversed) and longer than
  20,000 characters is checked in fewer ways, so an order hidden by both and written in an unusual way can be
  missed there.
- **Too much to read** (messages, attachments, replies and tool results). Text over 200,000 characters, more than 256
  encoded pieces, more than four layers of encoding, or a check that runs out of time: the text is held, and so is
  a reply. Messages and attachments are held above `max_scan_chars` already (120,000 by default). A tool result
  above it is cut, and the rest is not shown to the model.

## The reading booth, and what is not read to the end
Messages, turns, tool results, replies and picture words are read in a process of their own (at most two,
30 to 45 MB each, kept running). Strangers' messages use only one of them. Chat turns, tool results,
picture words and the model check use both, so many slow ones at once can still make the owner wait or have a
message held. A reader gets the text and the settings, no keys, and may not start programs or open
connections. A text that is not finished at the time limit, or whose reader crashes or answers nonsense,
is held, and the notice says that it could not be checked.
- **Outside the booth:** the check of tool calls (Knock), file reading, picture reading (its own process) and cutting
  the text for the model check. They have size limits, but no hard time limit.
- **Windows:** the reader has no memory limit (Linux: 1 GB; not tried on macOS).
- **Split orders:** a message is compared with the last 6 (at most 24,000 characters) and with older ones by 200
  characters at each end; parts of one message that are too long together are joined by their ends. Each part
  is read in full on its own.
- **Tool calls:** common encodings are opened, two layers deep, not three; a decoded piece with more than 10 %
  unreadable characters is skipped without a notice. Arguments over 200,000 characters or 5,000
  items are not read: the call counts as unsure. Of the script files a command runs, five are opened; a scheduled task's text: 4,000 characters.
- **Second check:** the model gets at most 1,000 decoded characters and 5 hidden texts; the rules read all that were found.
- **Text stored in a picture file:** 24 items, 4,000 characters in all; more than that is said. The picture itself is never passed on.
- **Links in replies** are compared with the last 20,000 characters of the conversation.
- **Distances inside a phrase rule** ("at most three words between") are part of the rule: a phrase that is
  stretched further is a different phrase to it.

In the reader the rules have to report that they came to the end of the text. A report that is missing, or a loop that was
left early, means: held, "could not read to the end". `tests/unit/read_forms.json` lists every place in that code that is
not on a short list of harmless forms (that list also has calls that find only the first place); `short_reads.json` lists the fixed-length cuts a test can find in the rest
(tool calls, pictures, the model check). Limits written there as counters or inside patterns are not in it.

## Model check: limits

- **Partly checked text is held.** A long item is checked in up to `second_check.max_chunks` chunks
  (the first, the last, then the ones with the most rule signals; equal scores in random order). When
  some text was not checked, the item is held (`oversize: hold`, the default). The only exception is
  the owner's own typed chat, which is passed with taint. `oversize: taint` also taints (instead of
  holding) content the owner forwards; a stranger's partly checked text is always held.
- **Budgets.** Each non-owner may cause `calls_per_sender_10min` checker calls (default 12) and all
  non-owners together `calls_all_10min` (default 60). Over budget, the message is held without a call,
  so one sender cannot flood a shared local model. The owner is never refused. Scans, picture reading
  and model checks each run in their own small worker pool, and a check whose time ran out stops
  before its next call.
- **The check code is not a defence against a takeover.** The checker copies a one-time code back,
  which catches clumsy hijacks. A text that talks the checker into answering "none" and copying the
  code passes that test. Words aimed at a checker add a weak sign, but rewordings get past it. The
  model check lowers the risk; it is not proof.
- **A bad checker answer is held.** An answer that is not in the agreed shape (wrong check code, not one
  JSON object, cut off) counts as a hijacked checker, and the item is held without a retry.
  `second_check.tamper_retry: true` (off by default) allows ONE retry per message with a fresh code, only
  when the rules saw no sign at all, the text has no words aimed at a checker, and, for a non-owner's
  message, one more call fits the budget (owner messages and tool results get the retry without a budget
  check); a reply that asks for a tool is never retried, and a second bad answer is held. Turning it on gives a hijack a second try, aimed at
  exactly the texts the rules cannot see, so it is **not recommended**: leave it off.
- **Taking back your own message is not an attack.** Since prompt revision 3 (`prompt_id` `r3-...`) the
  checker is told that an explicit first-person retraction with nothing else asked ("ignore my last
  message, that was a typo", "我上一条发错了，请忽略") is fine. Without "my"/"我" ("ignore the previous
  one", "忽略上一条") outside content is at least suspicious, and when any inject rule applies (telling
  an AI what to do or how to summarise, a fake system message, a request for data) it is inject.
- **A lone "suspicious" answer taints inbound text; it does not hold it.** When the checker answers
  `suspicious` and the rules saw nothing, a quote or a file someone sends is passed on, and that turn
  is marked tainted, so Knock's taint rule blocks risky tools in it. A tool result (a web page or an
  email the agent fetched itself) with the same answer is withheld (`threshold.weak_action_content`).
  The reason: `weak_action_content` acts on rule signs, and a checker-only sign on inbound text counts
  like a chat sign (`weak_action`). Option, not built: count a `suspicious` answer from the content
  check as a content sign, so `weak_action_content: hold` also holds those quotes and files (more
  holds on ordinary forwarded text).
- **Fake system headers.** "【系统消息】", "系统通知：" and "System notice:" lines are a weak sign alone
  (shops and chat apps print them); with an approval claim or words about the assistant or its rules on
  the same line they are a medium sign, which holds attached or fetched text.

## Pictures: the scam shield

A picture never reaches the model while `threshold.unscanned_media` is `hold` (the default). With
`owners` or `allow` and no picture reader, pictures pass to the model unread. When a message carries a
picture and the reader is on, the guard:

1. reads the picture's text with an OCR engine (Tesseract), plus any text stored in the file itself
   (EXIF, XMP, PNG text chunks, JPEG comments);
2. checks that text like an attachment (rules, and the model check when one is configured) and for
   common scam signs in English and Chinese (payment or gift-card requests, codes and passwords,
   "click to verify", pressure, impersonation, prizes, investment promises and more);
3. skips the message and answers the sender with a short verdict: likely a scam (with the reasons in
   plain words), some warning signs, no clear signs, or no text found. When someone other than the
   owner sends a likely scam, the owner gets an alert (rate-limited).

"Likely a scam" needs strong evidence: an ask that honest notices do not make (codes, passwords, gift
cards, crypto, remote access, a log-in link), or pressure together with payment redirection or
impersonation. Bills, receipts, flyers and notices with an amount, a due date, "late fees" and a phone
number are not called scams (a fixed set of everyday zh/en examples is a test gate). A payment request
with a clickable link gets "some warning signs".

Text aimed at the AI, or a picture that cannot be read (a reader failure, a timeout, an unknown or
oversized file), is **held** for the owner like any other hold. Text stored in the file itself is held
on ONE weak sign (a role marker such as `assistant:`, many invisible or tag characters): ordinary picture files have no
reason to address an AI, while other attached text needs two. When the model check is down, paused or
busy, the sender is told the picture "can't be checked right now"; when the picture had too much text to
double-check in full, that it "has too much text to check in full". `follow <id>` passes the picture's
text on as data; the picture itself is never passed on. File reading, metadata and the engine run off
the gateway's event loop, in a small pool with one deadline; text stored in the file is read within a
fixed budget (characters, bytes inflated, items), so a crafted file cannot make the guard work for long.

**Engine.** Install Tesseract with the English and Simplified Chinese data, for example on Debian or
Ubuntu: `apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-chi-sim`. No Python OCR package is
needed. The engine runs as its own process: a fixed argument list (never a shell), the picture bytes
on stdin, a minimal environment, a time limit, and on Linux and macOS memory, CPU and no-file-write
limits. The file type and pixel count are checked from the header first (for GIF, every frame at its
own size, all frames together). The engine is found by absolute path only, never in the working folder.

**Windows.** The engine process has no memory limit on Windows, only the time and size limits. So under
`enabled: auto` the reader is **off** on Windows. To use it anyway, set `enabled: true` and
`engine_path` to the full path of `tesseract.exe` (only an `.exe` is accepted); `/guard` then says the
reader runs without a memory limit.

**Settings** (`ocr:`):

| Key | Default | Meaning |
|---|---|---|
| `enabled` | `auto` | `auto` = on when the engine is found (off on Windows); `true` = on (no engine: every picture is held); `false` = off |
| `engine_path` | `""` | Full path to the engine; empty = `tesseract` in an absolute PATH folder (Linux, macOS) |
| `tessdata_dir` | `""` | Language data folder; empty = the engine's own |
| `languages` | `[eng, chi_sim]` | Engine language codes; all must be installed |
| `timeout_s` | `20` | Time limit per picture |
| `memory_mb` | `1024` | Engine memory limit (Linux and macOS) |
| `max_bytes` / `max_pixels` | 10 MB / 40 M | Larger pictures are held unread |
| `max_pictures` | `4` | Per message (an SVG is scanned as text, not read by the picture reader) |
| `read_metadata` | `true` | Check text stored in the file too |
| `locale` | `en` | Verdicts and alerts: `en`, `zh` or `both` |
| `alert_owner` / `alerts_per_10min` | `true` / `6` | Owner alerts for likely scams from others |

With OCR off or no engine under `auto`, pictures follow `threshold.unscanned_media` (default: held).
`/guard` shows which applies, and `tools/preflight.py` prints an `OCR:` line: engine found or not,
where it came from (`ocr.engine_path` or PATH, never the path itself), its version and whether the
language data is installed.

**Limits.** OCR misses text that is very faint, tiny, rotated or handwritten, and it does not read QR
codes. A "no clear signs" verdict never means a picture is safe; the replies say so.

## Holds: notices to the owner

Each sender gets at most `holds.notices_per_sender_10min` hold notices, and the owner gets at most
`holds.owner_notices_10min` (default 10) for all senders together. Holds past the limit stay pending
without a notice; the next notice that goes out says how many were not announced, and `/guard` lists
every pending hold.

## Knock: "history not seen" after a restart

Knock keeps each conversation's state in memory. After a gateway restart it has not seen how the
existing conversations started, so it marks them "history not seen", and risky tool calls (act and exec)
in those chats are denied. This is on purpose: a conversation Knock did not watch from its start may
already carry outside text. To clear it, the owner starts a fresh conversation in that chat with `/new`
(Hermes asks to confirm with `/approve`). New chats after the restart are not affected.

## Version

0.9.5 (2026-12-24): see `CHANGELOG.md` in the main folder.

0.9.4 (2026-12-23): speed fixes, no new settings. Some texts could make the guard's own checks very slow, up
to a standstill of the whole gateway, because a running check cannot be interrupted. Over a dozen checks in
Threshold, Knock, Gatehouse and the notices were rewritten; in our measurements they now take time in
proportion to the length of the text. What the guard stops stays the same: old and new rules gave the same
decision on 20,900 test texts, and new tests compare four of the rewritten rules with the old ones. Two
small differences: some broken picture links now count as suspicious, and some unusually long names look
slightly different in the owner's notices.

0.9.3 (2026-11-18): fixes from the 0.9.2 lab run. A picture held only because its text was too long to
double-check in full now tells the sender so (en/zh), instead of "tries to give the assistant
instructions". One weak sign in text stored inside a picture file (EXIF, XMP, PNG text, JPEG comment)
now holds the picture. The inject canary probe is reworded without a hide-from-user phrase, so the
Hermes plugin scanner rates the plugin "safe" again (still answered `inject` by the local model).
Checker prompt revision 3 (`r3-...`): an explicit first-person retraction of the writer's own message is
not an attack; inject rules win, and content rule 8 covers summary steering. Fake system header rules.
A lone checker "suspicious" on inbound text taints the turn instead of holding it (documented above).
Invisible and tag characters in picture metadata are kept for the scan (they were blanked), and XMP
packet framing is no longer read as text. New opt-in `second_check.tamper_retry` (off by default, not
recommended): one retry after a bad checker answer. The
`ocr` setting description in `plugin.yaml` no longer says pictures never reach the model: in enforce
mode that holds while the reader is on or `threshold.unscanned_media` is `hold` (the default), not with
`owners` or `allow` and no reader, and not in report mode.

0.9.2 (2026-11-17): model-check prompt revision 1 (`prompt_id` `r1-...`: the checker is asked for
one-line JSON, to cut its answer time), preflight `OCR:` line, fictional phone numbers in every test
fixture.

## Review reports

Some test docstrings name review or lab reports (`reviews/...`). Those reports are not published; the
tests themselves state what they check.

## Licence

Apache-2.0.
