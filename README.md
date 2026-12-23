# Community Copilot — AI Assistant for Web3 Teams

Built for the **Fireworks Ultra-fast Buildathon** (Indie track, solo), Dec 14–20, 2026.
The same build is planned for the Terminal3 grant (Dec 24) and Stellar Hacks (Dec 29).

**Built by a community manager, for community managers.** Every day, Web3 moderators
answer the same member questions, fight scam links, and write announcements under
time pressure. Community Copilot does all three in one page.

## What it does

Four tabs, no login, works immediately with built-in sample data:

1. **FAQ Chat** — Paste the project's docs or FAQ. Members ask questions and get
   answers grounded only in that text, with the exact source passage shown so a
   moderator can verify every reply. If the docs do not cover a question, it says
   so instead of inventing an answer.
2. **Scam Link Check** — Paste a suspicious link or DM. It returns a risk score
   (0–100), a plain-language verdict, and every flag it found: lookalike and
   hyphenated brand domains, shortened URLs, seed phrase requests, wallet-connect
   bait, urgency pressure, fake airdrop/mint claims, and admin-impersonation DMs.
   It ends with the moderator action to take.
3. **Stellar Rewards** — see below.
4. **Announcement Drafter** — Type the news in plain words, pick a tone
   (hype / professional / friendly / urgent) and platform (Telegram / Discord / X),
   and get a formatted, ready-to-post draft with a call to action and copy button.
   X drafts are kept within 280 characters.

## How to run

No build step, no dependencies (Python 3 standard library only).

- **With Nexus (recommended):** put your Nexus API key in a local `.env`
  file (copy `.env.example`; `.env` is git-ignored) or export it, then:

  ```bash
  cd fireworks-community-assistant
  NEXUS_API_KEY=... python3 server.py
  # then open http://localhost:8000
  ```

  `server.py` serves the page and proxies FAQ questions to Fireworks
  Nexus. The key stays on the server; the browser never sees it.
- **Offline demo:** open `index.html` in any browser. Without the proxy
  the FAQ tab answers extractively from the docs, so the demo never fails.

## How the AI works today, and where Fireworks/Nexus plugs in

The FAQ tab is built in the shape of a RAG pipeline:

1. **Chunk** the pasted docs into sections.
2. **Retrieve** the most relevant passages with a local TF-IDF-style scorer
   (heading matches get a bonus, since FAQ headings mirror member questions).
3. **Answer** — currently extractive and fully offline, so the demo can never
   fail on venue Wi-Fi or a missing API key.

The Nexus integration is the `APP_CONFIG` block at the top of the script in
`index.html`, the `askModel()` function, and `server.py`:

```js
const APP_CONFIG = {
  useRemoteModel: true,
  model: "Nexus Auto",
  apiUrl: "/api/chat"   // local proxy in server.py, no key in the browser
};
```

The browser sends the question plus retrieved passages to `POST /api/chat`.
`server.py` holds the Nexus API key server-side (environment variable or
git-ignored `.env`) and forwards to
`https://api.fireworks.ai/inference/v1/chat/completions` with model `auto`
(Nexus Auto, the router included in the Nexus Pro pass). The model writes
the fluent, grounded answer. If the proxy or key is unavailable, the app
falls back to the extractive answer automatically.

**Security note:** no API key is in the browser code or this repo. A key
only ever lives in the server environment or a local `.env` file.

## Stellar Rewards (Stellar Hacks: Full Orbit)

Built 23 December 2026 for **Stellar Hacks: Full Orbit** (deadline
29 December 2026, 9:00pm WAT; submission planned 28 December).

A moderator approves a member's helpful answer in the Rewards tab, and
the app creates a **claimable balance** of test XLM for that member's
Stellar address. Claimable balances fit community rewards well: the
reward exists on chain even before the member claims it, so no wallet
setup is needed at approval time. The tab shows the transaction hash
(linked to the testnet explorer) and a leaderboard of rewarded
contributors read back from Stellar.

**Stellar tech used:**

- Stellar JavaScript SDK (`@stellar/stellar-sdk`) in `stellar/rewards.mjs`
- Claimable balances (`createClaimableBalance` operation, unconditional claimant)
- Horizon testnet API (`horizon-testnet.stellar.org`), async transaction
  submission (`/transactions_async`) with confirmation polling
- Friendbot (`friendbot.stellar.org`) for free testnet funding
- Testnet only: network passphrase and Horizon URL are pinned to testnet,
  no real funds anywhere

**Run it:**

```bash
cd stellar && npm install        # Stellar JS SDK (one time)
cd ..
# Create a testnet moderator account and fund it free via Friendbot,
# then put its secret in .env (git-ignored, see .env.example):
#   STELLAR_MODERATOR_SECRET=S...
python3 server.py                # http://localhost:8000, open Stellar Rewards tab
```

The moderator secret stays server-side: `server.py` passes it to
`stellar/reward-cli.mjs` through the environment only. It is never in
the browser, never an argument, and never committed.

**Test it end to end (throwaway accounts, no secret needed):**

```bash
cd stellar && npm run test:reward
```

This generates ephemeral moderator and member keypairs in memory,
funds the moderator with Friendbot, creates a 5 test XLM claimable
balance, and reads the leaderboard back from Horizon.

**Verified testnet transactions (23 December 2026):**

- `489820ba1435d91120224da960947d7262edd1edc4b39c0d83e36c421ffc3bac`
  — 5 test XLM claimable balance, sponsor
  `GD6QRXMYCXIJOQYFENMVNACKLK7BL6KWRGGDZVV2JUHAFBZCXJTYNNO4`, member
  `GA4V2P7XGESH6PHIIHYSFO3TPUUJAK5CQBWYJPGGFFIQNXBY2EHQWDYQ`,
  claimable balance ID
  `00000000129ca939d0b337a37b4a5919821848df2ae3f72f6e86f53551b3711e97f23e55`.
  Explorer: https://stellar.expert/explorer/testnet/tx/489820ba1435d91120224da960947d7262edd1edc4b39c0d83e36c421ffc3bac
- `5e56eafaaf5f34bff1b936ef9106fdbe7509f3c0483e38a7f6283e90a443fc5a`
  — same flow through the app API (`POST /api/rewards` + leaderboard read-back).
- `1575d9912edcf4fcfb025526348b4e2ecbf6ae631517fc4c6d642c949f0f7303`
  — earlier 5 test XLM claimable balance, memo "helpful answer".

Note: testnet submission can take a minute or more under fee-market
congestion; the module uses a 0.1 test XLM fee and async submission
with polling so rewards still confirm.


## Demo script (2 minutes)

1. **0:00** The problem: "I manage Web3 communities. Every day I answer the same
   questions and fight scam links."
2. **0:20** FAQ tab: click "When does staking start?" — answer appears with its
   source passage. Then ask "Is there a presale?" to show it will not invent.
3. **0:50** Scam tab: click "Try a fake mint DM" — high risk score, flags
   explained. Then "Try a legit announcement" for the contrast.
4. **1:20** Announcement tab: click "Load sample", switch platform to X to show
   the 280-character version, copy the draft.
5. **1:50** Close: who it is for, roadmap below.

## Roadmap

- Discord and Telegram bot integration (answer in-channel, auto-delete scam links)
- Impersonator handle and lookalike domain monitoring
- Moderator approval queue for drafted announcements
- Multi-project workspaces
- Terminal3 SDK integration (identity-verified moderator actions)

## Files

- `index.html` — the whole app UI (HTML, CSS, JS in one file)
- `stellar/rewards.mjs` — Stellar JS SDK claimable-balance rewards + leaderboard
- `stellar/reward-cli.mjs` — CLI bridge used by `server.py` (secret via env only)
- `stellar/test-reward.mjs` — end-to-end testnet test with throwaway accounts
- `server.py` — static server + Nexus proxy that keeps the API key server-side
- `.env.example` — template for the local, git-ignored `.env` holding the key
- `README.md` — this file

## AI code disclosure

This project was built with AI assistance (Muse) during the buildathon
windows (Fireworks, Terminal3, Stellar Hacks), directed and reviewed by
the entrant. The Stellar Rewards module was AI-generated and then tested
live on Stellar testnet; transaction hashes above are real testnet
transactions. Sample project "NovaChain" and all sample
docs, scam messages and announcements are fictional demo data written for this
build. No real API keys are included in the code.

## License

MIT. See [LICENSE](LICENSE).
