import { compileFile } from 'cashc'
import { readdirSync, writeFileSync, mkdirSync } from 'node:fs'

mkdirSync('artifacts', { recursive: true })
for (const f of readdirSync('src').filter((n) => n.endsWith('.cash'))) {
  const artifact = compileFile(new URL(`../src/${f}`, import.meta.url))
  writeFileSync(`artifacts/${f.replace('.cash', '.json')}`, JSON.stringify(artifact, null, 2))
  console.log(`compiled ${f}: ${artifact.abi.map((a) => a.name).join(', ')} (${artifact.bytecode.split(' ').length} opcodes)`)
}
