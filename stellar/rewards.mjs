// Stellar Rewards for Community Copilot — Stellar Hacks: Full Orbit.
//
// A moderator approves a member's helpful answer; this module creates a
// claimable balance (test XLM) on Stellar testnet for that member's
// Stellar address. The reward exists on chain before the member claims
// it, which fits community rewards: no wallet setup is needed at the
// moment the moderator approves the answer.
//
// Tech: Stellar JavaScript SDK (@stellar/stellar-sdk), Horizon testnet
// API, claimable balances, Friendbot (testnet funding only).
// No real funds anywhere in this module: network passphrase and Horizon
// URL are pinned to testnet. The moderator secret is read by the caller
// from a server-side environment variable and is never logged or saved.
import https from "node:https";
import {
  Asset,
  Claimant,
  Horizon,
  Keypair,
  Memo,
  Networks,
  Operation,
  StrKey,
  TransactionBuilder,
} from "@stellar/stellar-sdk";

export const HORIZON_URL = "https://horizon-testnet.stellar.org";
export const FRIENDBOT_URL = "https://friendbot.stellar.org";
export const EXPLORER_TX = "https://stellar.expert/explorer/testnet/tx/";


const server = new Horizon.Server(HORIZON_URL, { timeout: 120000 });

// Small https helper (no extra dependencies). Node's fetch can fail on
// POST through some proxies; https is reliable everywhere.
function httpsJson(method, url, body = null) {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const req = https.request(
      { hostname: u.hostname, path: u.pathname + u.search, method,
        headers: body ? { "Content-Type": "application/x-www-form-urlencoded",
                          "Content-Length": Buffer.byteLength(body) } : {},
        timeout: 60000 },
      (res) => { let d = ""; res.on("data", (c) => (d += c));
                 res.on("end", () => { let j = {}; try { j = JSON.parse(d); } catch {}
                                       resolve({ status: res.statusCode, json: j }); }); });
    req.on("timeout", () => req.destroy(new Error("request timed out")));
    req.on("error", reject);
    req.end(body || undefined);
  });
}

export function isValidStellarAddress(address) {
  return typeof address === "string" && StrKey.isValidEd25519PublicKey(address.trim());
}

/** Fund a testnet account with Friendbot (free test XLM, testnet only). */
export async function fundWithFriendbot(publicKey) {
  const res = await httpsJson("GET", `${FRIENDBOT_URL}/?addr=${encodeURIComponent(publicKey)}`);
  if (res.status !== 200) throw new Error(`Friendbot failed: HTTP ${res.status}`);
  return res.json;
}

/**
 * Create a claimable balance reward for a member.
 * @param {object} opts
 * @param {string} opts.moderatorSecret  Server-side only, never logged.
 * @param {string} opts.memberAddress    Member's Stellar public key (G...).
 * @param {string|number} opts.amount    Test XLM amount, e.g. "5".
 * @param {string} [opts.note]           Short memo (max 28 bytes on chain).
 * @returns {Promise<{txHash:string, explorerUrl:string, sponsor:string,
 *   memberAddress:string, amount:string, claimableBalanceId:string|null}>}
 */
export async function createReward({ moderatorSecret, memberAddress, amount, note = "" }) {
  if (!moderatorSecret) throw new Error("STELLAR_MODERATOR_SECRET is not configured on the server");
  if (!isValidStellarAddress(memberAddress)) throw new Error("Invalid Stellar address (expected a G... public key)");
  const amt = Number(amount);
  if (!Number.isFinite(amt) || amt <= 0 || amt > 1000) throw new Error("Amount must be between 0 and 1000 test XLM");

  const moderator = Keypair.fromSecret(moderatorSecret.trim());
  const account = await server.loadAccount(moderator.publicKey());
  const builder = new TransactionBuilder(account, {
    // 1,000,000 stroops = 0.1 test XLM. Testnet fee market is often
    // congested by bots; a base-level fee can queue past the timeout.
    fee: "1000000",
    networkPassphrase: Networks.TESTNET,
  }).addOperation(
    Operation.createClaimableBalance({
      asset: Asset.native(),
      amount: amt.toFixed(7).replace(/0+$/, "").replace(/\.$/, ".0"),
      claimants: [new Claimant(memberAddress.trim(), Claimant.predicateUnconditional())],
    })
  );
  const memo = String(note || "").slice(0, 28);
  if (memo) builder.addMemo(Memo.text(memo));

  const tx = builder.setTimeout(180).build();
  tx.sign(moderator);
  // Submit asynchronously: synchronous Horizon submission waits for
  // ledger inclusion and can hang under testnet fee-market congestion.
  // Async returns immediately; then poll the transaction by hash.
  const res = await httpsJson("POST", `${HORIZON_URL}/transactions_async`,
    new URLSearchParams({ tx: tx.toXDR() }).toString());
  const submitted = res.json;
  if (res.status !== 200 && res.status !== 201) {
    const codes = submitted?.extras?.result_codes;
    throw new Error(`Horizon submit failed: HTTP ${res.status} ${codes ? JSON.stringify(codes) : ""}`.trim());
  }
  const hash = submitted.hash || tx.hash().toString("hex");
  let result = null;
  for (let i = 0; i < 40 && !result; i++) {
    await new Promise((r) => setTimeout(r, 3000));
    const check = await httpsJson("GET", `${HORIZON_URL}/transactions/${hash}`).catch(() => null);
    if (check?.status === 200) result = check.json;
  }
  if (!result) throw new Error(`Transaction ${hash} submitted but not confirmed within 120s; check explorer`);
  if (!result.successful) throw new Error(`Transaction ${hash} failed on chain`);

  // Read the claimable balance back from Horizon as proof.
  let claimableBalanceId = null;
  try {
    const page = await server.claimableBalances().claimant(memberAddress.trim()).limit(20).order("desc").call();
    const mine = page.records.find((r) => r.sponsor === moderator.publicKey());
    if (mine) claimableBalanceId = mine.id;
  } catch {
    // Read-back is best-effort; the tx hash is the primary proof.
  }

  return {
    txHash: result.hash,
    explorerUrl: EXPLORER_TX + result.hash,
    sponsor: moderator.publicKey(),
    memberAddress: memberAddress.trim(),
    amount: String(amt),
    claimableBalanceId,
  };
}

/**
 * Leaderboard read back from Stellar: claimable balances sponsored by
 * the moderator account, grouped by claimant.
 */
export async function leaderboard(sponsorPublicKey) {
  if (!isValidStellarAddress(sponsorPublicKey)) throw new Error("Invalid sponsor address");
  const page = await server.claimableBalances().sponsor(sponsorPublicKey).limit(200).order("desc").call();
  const byMember = new Map();
  for (const r of page.records) {
    if (r.asset !== "native") continue;
    const claimant = r.claimants?.[0]?.destination;
    if (!claimant) continue;
    const row = byMember.get(claimant) || { memberAddress: claimant, rewards: 0, totalXlm: 0 };
    row.rewards += 1;
    row.totalXlm += Number(r.amount);
    byMember.set(claimant, row);
  }
  return [...byMember.values()]
    .map((r) => ({ ...r, totalXlm: Number(r.totalXlm.toFixed(7)) }))
    .sort((a, b) => b.totalXlm - a.totalXlm);
}
