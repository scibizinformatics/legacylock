// Derives the contract address/redeem script with the OFFICIAL CashScript SDK, from the JSON that
// scripts/derive_address.py prints (read on stdin). Used only to cross-check the Python implementation.
// NOT YET RUN: needs `npm install` in this folder (network access).
import { readFileSync } from 'node:fs';
import { Contract, MockNetworkProvider } from 'cashscript';

const artifactPath = process.argv[2];
// optional 2nd argument: path to the JSON file (more reliable than stdin on Windows)
const derived = JSON.parse(readFileSync(process.argv[3] ?? 0, 'utf8'));
const artifact = JSON.parse(readFileSync(artifactPath, 'utf8'));

const args = derived.constructor_args.map((a) => (a.type === 'int' ? BigInt(a.value) : a.value));
const contract = new Contract(artifact, args, {
  provider: new MockNetworkProvider(),
  addressType: derived.address_type,
});

console.log(JSON.stringify({
  redeem_script: contract.bytecode,
  sdk_address: contract.address,        // prefix differs (mock network); compare the script, not the prefix
}, null, 2));
