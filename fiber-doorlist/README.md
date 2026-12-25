# Fiber Doorlist

Fiber Doorlist turns a paid workshop invoice into one admission. A volunteer at the door can check a pass again to see when the guest first entered.

## Try a pass

Open the [interactive preview](https://dreddxyz.github.io/fiber-doorlist/). The walkthrough runs in one browser tab and simulates settlement. It needs no wallet.

| Action | What to look for |
| --- | --- |
| Select **Reserve pass**, then **Check this pass**. | The desk displays **Awaiting payment**. |
| Select **Simulate payment**. | The guest receives a code beginning with `DEMO-`. |
| Select **Check this pass**. | The desk displays **Entry granted** and records the admission time. |
| Check the same pass again. | The desk displays **Already checked in** with the original admission time. |

The organizer's **Checked in** count increases once per admitted pass. Select **Next guest** to try a second pass in the same workshop. Refreshing the tab keeps the current pass, its original admission time and the count. **Reset walkthrough** clears the simulated workshop.

## What ran on testnet

The [English demo](https://dreddxyz.github.io/fiber-doorlist/demo.mp4?v=en-20261205) shows two guests paying separate invoices of 1 test CKB each on Pudge. The merchant reported `Paid` and the payer reported `Success` for both. The desk started at zero, admitted the first guest, rejected a repeat scan with the original entry time, then admitted the second guest. Attendance went from 0 to 1 to 1 to 2 and stayed at 2 after reloading the desk. The [December 5 recording receipt](https://dreddxyz.github.io/fiber-doorlist/pudge-attendance-en.json) contains both Fiber payment hashes, fees, scan decisions and admission times. The [December 4 receipt](https://dreddxyz.github.io/fiber-doorlist/pudge-attendance.json) documents the earlier run.

The [registration-period snapshot](https://github.com/dreddxyz/dreddxyz.github.io/tree/2bf5717f29e7c977601a6de005a3fca12b542a57/fiber-doorlist) preserves the preview and recording as published before the December 4 hackathon build period.

## Try two desks in one tab

After **Simulate payment**, select **Simulate lost reply** on Desk A. Switch to Desk B and check the same pass. It will show the original entry and count one guest. Switch back to Desk A and choose **Recover result** to see its confirmation without counting a second guest. Refreshing the tab preserves a pending reply.

These desks share browser state for the walkthrough. The preview QR is marked as a demo and cannot open a real door.

## Verify simultaneous scans

In the [recorded Pudge testnet run](testnet-concurrent-en.json), two volunteers checked the same paid pass. One received `admitted`, the other received `already_entered`, and both saw the same timestamp. Final attendance was one.

To reproduce the race locally, open [the source folder](_source/) or extract the [source ZIP](fiber-doorlist-judges-source.zip). Run the following in that directory with Python 3.9+.

```sh
python -m unittest -v test_attendance test_receipts
```

These tests use separate SQLite connections and simulated invoice responses. They also cover a delayed payment status and a timeout while another scan records entry. No wallet or Fiber node is required.
