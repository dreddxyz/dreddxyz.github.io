# Two volunteers and 20 guests

## Run a rehearsal without a wallet

From the source directory, run `python3 rehearsal.py`. Python's standard library is sufficient. The script starts a temporary organizer server on loopback, uses a disposable SQLite database, supplies controlled invoice states and blocks Fiber RPC. It never uses the event database. A failed check exits with an error.

| Exercise | Expected result |
| --- | --- |
| Check an unpaid ticket | Denied, count 0 |
| Two simultaneous requests for guest 1 | One admission and one duplicate with the same timestamp, count 1 |
| Desk A checks the status of an unsent scan | No admission, count 1 |
| Desk A loses the HTTP response after the server commits guest 2 | Status lookup and a retry recover the original decision on A. Desk B sees a duplicate, count 2 |
| Check guest 2 again as a new attempt | Duplicate with the original time, count 2 |
| Check 18 distinct paid passes in nine pairs | Both clients can admit guests, final count 20 |

The receipt contains aggregate results only. `regular_http_p95_ms` measures client elapsed time from request setup through JSON decoding for the last 18 check-ins. Nearest-rank p95 of 18 samples is the slowest sample. It excludes the deliberate race and dropped reply. This exercise cannot measure mobile cameras, real Fiber latency, venue Wi-Fi or human behavior.

## Run a supervised field pilot

**Question.** Can two volunteers check people in without double admission or help from the organizer when a phone loses connectivity?

**Before opening.** Get permission from the venue and participants. Use test tickets with no cash value. Follow the [setup guide](README.md) for a shared organizer and trusted HTTPS on the phones. Keep the payer and Fiber RPC private. Prepare the guest passes separately on the trusted guest device. Check that the phones show the same count. Use a separate rehearsal database for the drills, then start with a fresh event database and zero attendance. Never reset a live database to clear a count.

1. **Train both volunteers.** Present one paid test QR to both cameras together. Only one desk should grant entry. The second should show the original time. Try manual entry with camera access denied. Do not retain photos of guest passes.
2. **Practice a network loss.** Interrupt connectivity on one phone during a check. Keep the same guest at the desk and resume the pending check on that phone. A lost connection proves nothing about the server's decision. If the phone recovers its own prior entry, verify that this guest has not already walked in. Never treat a recovered result as permission for a second person. If the outcome is unclear, stop and ask the organizer to reconcile the entry with both volunteers.
3. **Observe 20 arrivals.** Split guests between two phones. Time each person from presenting the code until the volunteer sees a confirmed decision. Include manual input and retries in the same interval. Keep a separate physical tally of people admitted. Record any unresolved case as unresolved instead of omitting it from the report.
4. **Reconcile.** Refresh both desks. Compare each count with the physical tally. Stop the pilot if any unpaid or duplicate entry succeeds or the counts disagree. Keep the database private for investigation. End volunteer access after the session.

### Observation sheet

Use one row per presentation, including failed attempts. Assign a sequence number and never record names, pass contents, wallet addresses or screenshots.

| Sequence | Desk A/B | QR/manual | Seconds to decision | Decision or unresolved | Retries | Needed help and why | Person entered? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | |

Report successful unique entries, duplicate refusals, unresolved checks, manual fallbacks and guests who needed help. Calculate p95 by sorting completed first-visit durations and taking rank `ceil(0.95 × n)`, counting from one. With 20 completed visits, use the 19th duration. Report the sample size, any missing outcomes and the separate drill results alongside it. Ask both volunteers which message made them hesitate. Use those observations to choose the next change.
