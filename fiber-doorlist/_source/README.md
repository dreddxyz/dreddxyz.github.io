# Fiber Doorlist

One paid workshop pass admits one guest. The guest reserves a pass and pays a 1 test CKB Fiber invoice. At the door, both volunteers use the same organizer service. It checks the merchant's invoice and records the first admission in SQLite. A second scan shows the time of the original admission.

The [browser preview](https://dreddxyz.github.io/fiber-doorlist/) simulates checkout. The [video](https://dreddxyz.github.io/fiber-doorlist/demo.mp4) shows actual Pudge payments. The steps below run the guest and organizer services against your own local Pudge nodes.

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
python3 -m unittest -v checkout_probe test_attendance
```

All four offline tests should pass. They use controlled invoice responses. The concurrency test holds both checks after reading the unused ticket and releases them to compete for the same database update.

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
