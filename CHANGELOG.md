# Changelog

## Unreleased

Documentation only, no change to the code. The READMEs and the settings reference now say near the top that the guard cannot fully protect itself or your passwords: an assistant that may change files or run commands can switch it off, and the reply filter misses many passwords.

## 0.9.5 (2026-12-24)

**What you will notice**

- More texts are held, and the notice says why. A text whose checks did not come to their end is held (exception: your own typed message, when only the model check was incomplete). An encoding that the guard does not recognise is not noticed.
- Reading a slow message, reply or tool result can no longer stall the whole assistant. It is done in up to two extra Python processes (30 to 45 MB each), and one that takes too long is ended. Checks of tool calls and file reading still have no hard time limit.
- Slow messages from strangers use only one of the two. Chat turns, tool results, picture words and the model check use both, so many slow ones at once can still make the owner wait or have a message held. If a message had to wait too long, that is the reason you are told.
- If no reading process can start, or the rules fail on every text, everything is held, and `/guard` and the preflight say so.
- Replies with more than 256 encoded pieces are withheld.
- The scam check now sees a phone number before a full stop ("Call 000-5550147."), and every link when several stand together without a space.
- A single broken byte no longer keeps a base64 or hex text in its usual form from being read.
- If a picture file stores more text than was read, the result says so.

**What 0.9.4 let through**

Harmless pieces placed in front could use up a limit inside the guard, and the rest was then not checked, without a word. Some damaged encoded texts were not read either; a part of this is repaired, not all (see Known limits). This affected the check for orders, the scam check and the check of tool calls. Please update.

**Not tried by us**

- Linux is run only by the automatic tests on GitHub; macOS has not been tried.
- We tested by hand with Python 3.12 on Windows. The other versions run only in the automatic tests.

**Known limits**

- On a small computer, 100,000 characters of program code can take longer than the time limit. The text is then held.
- Orders hidden in encoded text can still pass without a notice (82 of 109 ways in our test; 84 in 0.9.4). We tried to close this and stopped, because encodings have no end. See `guard/README.md`.
- The backstop `knock.taint` does not notice all outside text; see "In short" in the README.
- The other limits are in `guard/README.md`.
