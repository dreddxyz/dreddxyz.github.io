# Fiber Doorlist

One paid workshop pass admits one guest. The guest reserves a pass and pays a 1 test CKB Fiber invoice. At the door, both volunteers use the same organizer service. It checks the merchant's invoice and records the first admission in SQLite. A second scan shows the time of the original admission.

The [browser preview](https://dreddxyz.github.io/fiber-doorlist/) simulates checkout. The [video](https://dreddxyz.github.io/fiber-doorlist/demo.mp4) shows actual Pudge payments. The steps below run the guest and organizer services against your own local Pudge nodes.

## Start here without a wallet

Extract the ZIP and open a terminal in the folder containing this README. Run these commands with Python 3.9+ (on Windows, use `python` instead of `python3`).

```bash
python3 rehearsal.py
python3 phones.py --practice
```

The first command runs [the 20-guest HTTP rehearsal](PILOT.md). It should print `final_attendance: 20`, one winning scan, one duplicate and a recovered response. The second command starts a separate, interactive practice workshop with **simulated invoices** in a temporary database. No CKB, network connection or camera is needed.

1. Open [the private pairing screen](http://127.0.0.1:18242/) on this computer. Open desk A and desk B in their own tabs. Each tab gets its own volunteer key.
2. Select the code beneath the first practice QR and paste it at desk A. Press **Check pass**. Alternatively choose **Choose photo** and select the QR image. Green means one admission.
3. Check that pass at B. The amber result shows the first desk and original time. Both counters settle at one within five seconds. The blue result is a recovered record, never another admission.
4. Stop the process with Ctrl+C. This revokes the links and discards the practice workshop. The Pudge database remains untouched.

## Pair two phones

Run the following on a computer reachable from both phones. Replace the example address with its private LAN IPv4 address. Provide a TLS certificate and private key for a hostname that resolves to that address and is trusted by both phones. Omit `--host` if the certificate covers the IP itself. Keep key files outside this folder. Use a private network without client isolation. Do not ignore certificate warnings.

```bash
python3 phones.py --practice --bind 192.168.1.20 --host desk.example.org \
  --cert /private/fullchain.pem --key /private/privkey.pem
```

Open the loopback pairing screen on the computer. Scan one **pairing** QR per phone with its system camera. Keep these links private. Hide the pairing codes before presenting tickets. On the desk, press **Scan QR** and grant camera access. The first valid ticket starts a check and stops the camera. Images stay on the device. Text input remains available. The website preview's DEMO codes are deliberately rejected.

To check actual Pudge passes, follow sections 1–2 below and run the same HTTPS command **without** `--practice` using the same workshop database as the guest service. Start `guest.py` on the trusted computer. Present its paid QR to either phone. The HTTPS server exposes only the organizer desk. Keep guest checkout, pairing, database and both nodes private. The two bearer links are temporary and can be copied. Stop the server to revoke both. This is a supervised pilot, not a public ticketing service.

### If the connection drops

Hold entry. Each scan uses a fresh random attempt ID. SQLite commits the winning desk, ID and time together. The tab keeps the ticket digest and pending ID in session storage. The raw pass never needs to be stored by the desk. A refresh in that tab can recover the result. Closing the tab loses that context.

**Recover result** only reads the record. It never submits another admission. A blue **Check-in recovered** means this same check already succeeded. Confirm that the original guest is still waiting. **Already checked in** means a different check already admitted the guest. If no server confirmation arrives, keep the line paused for this pass. Use **Rescan** on the same pass after checking connectivity. An in-flight first request may still win. Reconcile ambiguous cases with both volunteers.

### Optional browser checks

`node --test test_qr.cjs` uses the bundled [QR libraries](vendor/SOURCES.md) and synthetic pixels. For a full browser exercise use Node 22+, an installed `playwright-core`, and `CHROME_BIN` set to the Chromium executable. Run `node --test smoke.cjs` with ports 19341 and 19342 free. Set `PYTHON` if the command is not `python3`. This test uses two isolated browser contexts and a synthetic video stream. Verify real cameras and Wi-Fi with the [field checklist](PILOT.md).

## 1. Prepare the workshop

Use Bash in Linux or Ubuntu on WSL, Python 3.9+ with SQLite, and curl. No pip packages are needed. From the directory containing the ZIP, extract into a new local directory. Run the remaining commands in the same shell.

```bash
archive="$PWD/fiber-doorlist-judges-source.zip"
workshop=$(mktemp -d)
cd "$workshop"
python3 -m zipfile -e "$archive" .
cp .env.example .env
set -a
. ./.env
set +a
python3 -m unittest -v checkout_probe test_attendance test_receipts test_phones test_rehearsal
```

All 16 offline tests should pass. They use controlled invoice responses. The concurrency test holds both checks after reading the unused ticket and releases them to compete for the same database update.

The receipt tests also simulate a slow merchant. If another scan records entry while a desk waits for payment status, a late `Open` response or a network timeout now returns the original check-in time. Only the winning desk with the same attempt ID sees **Check-in recovered**. A different desk sees **Already checked in**. Without a recorded admission, a timeout still leaves the pass unconfirmed.

## 2. Supply two Pudge Fiber nodes

The live run uses two distinct Fiber v0.10.1 nodes, a funded direct channel for native test CKB, and one test CKB of spendable outbound liquidity at the payer. It uses no mainnet funds. Reuse an existing Pudge channel if you have one. On a new machine:

1. Follow the [pinned Fiber testnet setup](https://github.com/nervosnetwork/fiber/blob/v0.10.1/README.md#build-from-source-and-run-a-testnet-node) for two separate node directories and two separate testnet wallets. Start from the release's `config/testnet/config.yml` for both. Keep `fiber.chain: testnet` and the testnet scripts.
2. On the same host, set `fiber.listening_addr` to `/ip4/127.0.0.1/tcp/18228` for the payer and `/ip4/127.0.0.1/tcp/18229` for the merchant. Set `rpc.listening_addr` to `127.0.0.1:18227` and `127.0.0.1:18237` respectively. The application connects to loopback RPC. Keep the node, peer, channel, payment and invoice RPC modules available.
3. Fund the two testnet wallets from the [Pudge faucet](https://faucet.nervos.org/). The [channel setup guide](https://github.com/nervosnetwork/fiber/blob/v0.10.1/docs/public-nodes.md) lists the funds needed for the channel and change cells. Connect the payer directly to **your merchant's** listening address with `connect_peer`, open a native CKB channel to its pubkey with `open_channel`, and accept on the merchant if manual acceptance is configured. Wait for `list_channels` to show `ChannelReady`. Keep both nodes running throughout checkout. Node data and wallet keys stay outside this archive.

If your RPC or web ports differ, edit the four port numbers in `.env` and source it again with `set -a; . ./.env; set +a`. Both app processes and the verifier must share the same absolute `DOORLIST_DB` path. Check the nodes without making a payment:

```bash
python3 verify_concurrent.py --preflight
```

Expected: `Pudge`, both node versions and `ChannelReady`. A connection refusal usually means the node is stopped or its RPC port differs. A missing ready channel means the payer and merchant need a funded connection to each other.

## 3. Pay once and scan from two volunteer clients

Run this block once in the fresh workshop. It starts the normal guest and organizer servers, waits for both HTTP pages, then pays **one new invoice for one test CKB**, with a maximum routing fee of zero.

```bash
(
  set -eu
  python3 organizer.py >desk.log 2>&1 & desk_pid=$!
  python3 guest.py >guest.log 2>&1 & guest_pid=$!
  trap 'kill "$guest_pid" "$desk_pid" 2>/dev/null || true' EXIT
  for port in "$DOORLIST_DESK_PORT" "$DOORLIST_GUEST_PORT"; do
    curl -fsS --retry 8 --retry-connrefused --retry-delay 1 "http://127.0.0.1:$port/" -o /dev/null
  done
  kill -0 "$guest_pid" "$desk_pid"
  python3 verify_concurrent.py >receipt.json
  cat receipt.json
)
```

The check reserves through the guest API. It uses the test reservation's internal code once to probe the unpaid door and verifies that the guest has not received a code yet. It then pays through guest checkout and waits for the payer and merchant to agree on the same payment hash. Two independent HTTP clients connect to the organizer, wait at a barrier and submit the paid code together.

A passing receipt contains an unpaid refusal at count 0, payer `Success`, merchant `Paid`, exactly one `admitted`, exactly one `already_entered`, the same admission timestamp in both replies, overlapping requests, and a final count of 1. Either volunteer can win. The receipt omits the pass code. A second run needs a fresh workshop database; keep the old one if you want to inspect it. After a payment timeout, inspect the existing invoice before starting another run.

## Try it manually

After the automated run stops the web servers, start `python3 organizer.py` and `python3 guest.py` in separate terminals, each in the extracted directory with the same environment loaded. Open the [guest](http://127.0.0.1:18241/) and [desk](http://127.0.0.1:18240/) pages (adjust URLs if you changed ports). Reserve, pay, copy the guest code and check it twice at the desk. A new reservation spends another test CKB when paid.

This is a local workshop demo. The guest payment button draws on the demo payer. Keep the services on loopback. A pass is a bearer code: whoever presents it first can enter. Organizers must use the same workshop database. Fiber confirms payment; the conditional SQLite update records admission. The first paid admission requires the merchant RPC to be reachable.
