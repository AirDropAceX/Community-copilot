#!/usr/bin/env node
// CLI bridge used by server.py. The moderator secret comes only from the
// STELLAR_MODERATOR_SECRET environment variable (server-side, git-ignored
// .env). It is never passed as an argument, printed, or saved.
//
// Usage:
//   node reward-cli.mjs create <memberAddress> <amount> [note]
//   node reward-cli.mjs leaderboard
// Output: one JSON object on stdout.
import { Keypair } from "@stellar/stellar-sdk";
import { createReward, leaderboard } from "./rewards.mjs";

const [cmd, memberAddress, amount, ...noteParts] = process.argv.slice(2);
const secret = process.env.STELLAR_MODERATOR_SECRET || "";

try {
  if (cmd === "create") {
    const out = await createReward({
      moderatorSecret: secret,
      memberAddress,
      amount,
      note: noteParts.join(" "),
    });
    console.log(JSON.stringify({ ok: true, ...out }));
  } else if (cmd === "leaderboard") {
    if (!secret) throw new Error("STELLAR_MODERATOR_SECRET is not configured on the server");
    const sponsor = Keypair.fromSecret(secret.trim()).publicKey();
    const rows = await leaderboard(sponsor);
    console.log(JSON.stringify({ ok: true, sponsor, rows }));
  } else {
    throw new Error("Usage: reward-cli.mjs create <address> <amount> [note] | leaderboard");
  }
} catch (e) {
  console.log(JSON.stringify({ ok: false, error: String(e?.message || e).slice(0, 300) }));
  process.exitCode = 1;
}
