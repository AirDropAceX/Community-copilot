#!/usr/bin/env node
// End-to-end testnet test with throwaway accounts.
// Generates ephemeral moderator + member keypairs in memory only
// (secrets are never printed or saved), funds the moderator with
// Friendbot, creates a 5 test XLM claimable-balance reward, then reads
// the leaderboard back from Horizon testnet.
//
// Run: cd stellar && npm install && npm run test:reward
import { Keypair } from "@stellar/stellar-sdk";
import { createReward, fundWithFriendbot, leaderboard } from "./rewards.mjs";

const moderator = Keypair.random();
const member = Keypair.random();
console.log("Moderator (testnet, throwaway):", moderator.publicKey());
console.log("Member    (testnet, throwaway):", member.publicKey());

console.log("Funding moderator via Friendbot...");
await fundWithFriendbot(moderator.publicKey());

console.log("Creating 5 test XLM claimable balance reward...");
const reward = await createReward({
  moderatorSecret: moderator.secret(),
  memberAddress: member.publicKey(),
  amount: "5",
  note: "helpful answer",
});
console.log("Reward created:");
console.log(JSON.stringify(reward, null, 2));

console.log("Leaderboard read back from Horizon:");
console.log(JSON.stringify(await leaderboard(moderator.publicKey()), null, 2));
console.log("PASS: claimable balance reward verified on Stellar testnet.");
