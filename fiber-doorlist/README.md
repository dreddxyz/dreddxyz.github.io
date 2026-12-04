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

The [26-second recording](https://dreddxyz.github.io/fiber-doorlist/demo.mp4) shows the guest and organizer flow with two Fiber nodes on Pudge. The guest pays a test CKB invoice, the merchant sees `Paid`, and the organizer checks the same pass twice.

The [registration-period snapshot](https://github.com/dreddxyz/dreddxyz.github.io/tree/2bf5717f29e7c977601a6de005a3fca12b542a57/fiber-doorlist) preserves the preview and recording as published before the December 4 hackathon build period.
