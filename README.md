# Community Copilot — AI Assistant for Web3 Teams

Built for the **Fireworks Ultra-fast Buildathon** (Indie track, solo), Dec 14–20, 2026.
The same build is planned for the Terminal3 grant (Dec 24) and Stellar Hacks (Dec 29).

**Built by a community manager, for community managers.** Every day, Web3 moderators
answer the same member questions, fight scam links, and write announcements under
time pressure. Community Copilot does all three in one page.

## What it does

Three tabs, no login, works immediately with built-in sample data:

1. **FAQ Chat** — Paste the project's docs or FAQ. Members ask questions and get
   answers grounded only in that text, with the exact source passage shown so a
   moderator can verify every reply. If the docs do not cover a question, it says
   so instead of inventing an answer.
2. **Scam Link Check** — Paste a suspicious link or DM. It returns a risk score
   (0–100), a plain-language verdict, and every flag it found: lookalike and
   hyphenated brand domains, shortened URLs, seed phrase requests, wallet-connect
   bait, urgency pressure, fake airdrop/mint claims, and admin-impersonation DMs.
   It ends with the moderator action to take.
3. **Announcement Drafter** — Type the news in plain words, pick a tone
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
- Stellar Rewards: claimable testnet XLM balances for helpful members

## Files

- `index.html` — the whole app (HTML, CSS, JS in one file, zero dependencies)
- `server.py` — static server + Nexus proxy that keeps the API key server-side
- `.env.example` — template for the local, git-ignored `.env` holding the key
- `README.md` — this file

## AI code disclosure

This project was built with AI assistance (Muse) during the buildathon window,
directed and reviewed by the entrant. Sample project "NovaChain" and all sample
docs, scam messages and announcements are fictional demo data written for this
build. No real API keys are included in the code.

## License

MIT. See [LICENSE](LICENSE).
