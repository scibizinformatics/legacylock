import { ref } from 'vue'
import { BrowserProvider } from 'ethers'
// Prepared for the blockchain module: only connects the wallet and exposes the signer address for now.
export function useWallet() {
  const address = ref<string | null>(null), error = ref<string | null>(null), connecting = ref(false)
  async function connect() {
    error.value = null
    const eth = (window as any).ethereum
    if (!eth) { error.value = 'No wallet found. Install MetaMask or another browser wallet.'; return }
    connecting.value = true
    try { const p = new BrowserProvider(eth); address.value = await (await p.getSigner()).getAddress() }
    catch (e: any) { error.value = e.message } finally { connecting.value = false }
  }
  return { address, error, connecting, connect }
}
