// Proves the SDK can build a contract address on chipnet from the compiled artifact.
import { Contract, MockNetworkProvider } from 'cashscript'
import { readFileSync } from 'node:fs'
import { hash160, secp256k1 } from '@bitauth/libauth'

const artifact = JSON.parse(readFileSync('artifacts/TimeLockVault.json', 'utf8'))
const priv = () => crypto.getRandomValues(new Uint8Array(32))
const pub = (k) => secp256k1.derivePublicKeyCompressed(k)
const owner = pub(priv()), beneficiary = pub(priv())
const provider = new MockNetworkProvider() // chipnet-style addresses, no real network
const c = new Contract(artifact, [owner, hash160(beneficiary), 1_900_000_000n], { provider })
console.log('address :', c.address)
console.log('tokenAddr:', c.tokenAddress)
