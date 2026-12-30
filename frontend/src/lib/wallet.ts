import { BrowserProvider, Contract } from 'ethers';
import { api, session, origin } from './api';
import { get, writable } from 'svelte/store';
import { sessionGuard } from './session-guard';
import {
  WalletSwitchController,
  type WalletProviderMeta,
  type WalletSwitchPrompt
} from './wallet-switch';

export interface LoginOptions {
  forceAccountPicker?: boolean;
  targetAddress?: string | null;
  providerId?: string;
}

export interface DiscoveredWallet extends WalletProviderMeta {
  raw: any;
}

export interface WalletProvider {
  login(options?: LoginOptions): Promise<void>;
  logout(): Promise<void>;
  sign(message: string): Promise<string>;
  pay(order: any): Promise<string>;
}

export const walletPrompt = writable<WalletSwitchPrompt | null>(null);
export const discoveredWallets = writable<DiscoveredWallet[]>([]);

export const walletSwitch = new WalletSwitchController({
  onInvalidate: () => sessionGuard.invalidate(),
  onDisconnectSession: () => session.set(null)
});

walletSwitch.subscribe((p) => walletPrompt.set(p));
session.subscribe((s) => walletSwitch.syncSession(s?.wallet ?? null));

function providerLabel(raw: any, fallback = 'MetaMask'): string {
  if (!raw) return fallback;
  if (raw.isRabby) return 'Rabby Wallet';
  if (raw.isCoinbaseWallet) return 'Coinbase Wallet';
  if (raw.isBraveWallet) return 'Brave Wallet';
  if (raw.isPhantom) return 'Phantom';
  if (raw.isMetaMask) return 'MetaMask';
  return fallback;
}

export class MetaMaskProvider implements WalletProvider {
  private registry = new Map<string, DiscoveredWallet>();
  private selectedId = 'default';

  private syncRegistry(): void {
    discoveredWallets.set(Array.from(this.registry.values()));
  }

  registerProvider(meta: WalletProviderMeta, raw: any): DiscoveredWallet {
    const existing = Array.from(this.registry.values()).find((item) => item.raw === raw);
    if (existing) {
      if (meta.rdns && !existing.rdns) {
        const upgraded = { ...existing, name: meta.name || existing.name, rdns: meta.rdns };
        this.registry.delete(existing.id);
        this.registry.set(meta.id, upgraded);
        if (this.selectedId === existing.id) {
          this.selectedId = meta.id;
          walletSwitch.setActiveProvider(upgraded);
        }
        this.syncRegistry();
        return upgraded;
      }
      return existing;
    }
    const entry: DiscoveredWallet = { ...meta, raw };
    this.registry.set(entry.id, entry);
    if (this.registry.size === 1) {
      this.selectedId = entry.id;
      walletSwitch.setActiveProvider(entry);
    }
    this.syncRegistry();
    return entry;
  }

  selectProvider(providerId: string): DiscoveredWallet | undefined {
    const found = this.registry.get(providerId);
    if (found) {
      this.selectedId = found.id;
      walletSwitch.setActiveProvider(found);
    }
    return found;
  }

  rawProvider(providerId?: string): { raw: any; meta: WalletProviderMeta } {
    if (providerId && this.registry.has(providerId)) {
      const entry = this.registry.get(providerId)!;
      return { raw: entry.raw, meta: entry };
    }
    if (this.registry.has(this.selectedId)) {
      const entry = this.registry.get(this.selectedId)!;
      return { raw: entry.raw, meta: entry };
    }
    const e = typeof window !== 'undefined' ? (window as any).ethereum : null;
    if (!e) throw Error('Install MetaMask first');
    const meta: WalletProviderMeta = { id: 'default', name: providerLabel(e) };
    this.registerProvider(meta, e);
    return { raw: e, meta };
  }

  provider(providerId?: string): BrowserProvider {
    return new BrowserProvider(this.rawProvider(providerId).raw);
  }

  private async requestPermissions(raw: any): Promise<void> {
    if (typeof raw?.request !== 'function') return;
    try {
      await raw.request({
        method: 'wallet_requestPermissions',
        params: [{ eth_accounts: {} }]
      });
    } catch (err: any) {
      // User rejection must propagate; unsupported RPC method (-32601 / fixture) falls back to eth_requestAccounts.
      if (err?.code === 4001 || err?.code === 'ACTION_REJECTED') throw err;
      const msg = String(err?.message || err || '');
      if (err?.code === -32601 || /refuses RPC method|not supported|not found/i.test(msg)) return;
      throw err;
    }
  }

  async login(options: LoginOptions = {}): Promise<void> {
    const { raw, meta } = this.rawProvider(options.providerId);
    const p = new BrowserProvider(raw);
    const previousSession = get(session);
    const previousToken = previousSession?.token ?? null;
    const previousWallet = previousSession?.wallet?.toLowerCase() ?? null;
    const desiredTarget = options.targetAddress?.trim().toLowerCase() || null;

    walletSwitch.beginPermissionRequest();
    try {
      if (options.forceAccountPicker) {
        await this.requestPermissions(raw);
      }
      let accounts: string[] = (await p.send('eth_requestAccounts', [])) || [];
      if (
        desiredTarget &&
        !accounts.some((a) => a?.toLowerCase() === desiredTarget)
      ) {
        await this.requestPermissions(raw);
        accounts = (await p.send('eth_requestAccounts', [])) || [];
      }

      const normalizedAccounts = accounts
        .map((a) => (typeof a === 'string' ? a.toLowerCase() : ''))
        .filter(Boolean);
      if (!normalizedAccounts.length) throw Error('No wallet account connected');

      let chosen = normalizedAccounts[0];
      if (desiredTarget && normalizedAccounts.includes(desiredTarget)) {
        chosen = desiredTarget;
      } else if (options.forceAccountPicker && previousWallet && normalizedAccounts.length > 1) {
        const newlyAdded = normalizedAccounts.find((a) => a !== previousWallet);
        if (newlyAdded) chosen = newlyAdded;
      }

      // Initial account permission can itself emit accountsChanged. Capture after permission.
      walletSwitch.beginSigning(chosen);
      const ticket = sessionGuard.snapshot();
      const s = await p.getSigner(chosen);
      const address = (await s.getAddress()).toLowerCase();
      const c = await api.request('/auth/challenge', 'POST', { wallet: address });
      sessionGuard.assert(ticket);
      const signature = await s.signMessage(c.message);
      sessionGuard.assert(ticket);
      const result = await api.request('/auth/verify', 'POST', { nonce: c.nonce, signature });
      try {
        const currentAccounts: string[] = (await p.send('eth_accounts', [])) || [];
        sessionGuard.assert(ticket);
        const currentNorm = currentAccounts.map((a) => a?.toLowerCase());
        const matchesPermitted =
          options.forceAccountPicker || desiredTarget
            ? currentNorm.includes(address)
            : currentNorm[0] === address;
        if (result.wallet !== address || !matchesPermitted) {
          throw Error('Wallet changed during sign in; reconnect');
        }
        this.selectedId = meta.id;
        walletSwitch.setActiveProvider(meta);
        session.set(result);
        walletSwitch.syncSession(result.wallet, meta);
        if (previousToken && previousToken !== result.token) {
          void fetch(origin + '/auth/logout', {
            method: 'POST',
            headers: { Authorization: `Bearer ${previousToken}` },
            cache: 'no-store',
            credentials: 'omit',
            redirect: 'error'
          }).catch(() => {});
        }
      } catch (e) {
        // Best effort: retire the newly issued token, never the token of another session.
        void fetch(origin + '/auth/logout', {
          method: 'POST',
          headers: { Authorization: `Bearer ${result.token}` },
          cache: 'no-store',
          credentials: 'omit',
          redirect: 'error'
        }).catch(() => {});
        throw e;
      }
    } finally {
      walletSwitch.endLoginAttempt();
    }
  }

  async logout(): Promise<void> {
    const token = get(session)?.token;
    sessionGuard.invalidate();
    try {
      await api.request('/auth/logout', 'POST');
    } finally {
      if (get(session)?.token === token) session.set(null);
      walletSwitch.dismiss();
    }
  }

  async sign(message: string): Promise<string> {
    const auth = get(session);
    if (!auth) throw Error('Sign in required');
    const ticket = sessionGuard.snapshot();
    const s = await this.provider().getSigner();
    if ((await s.getAddress()).toLowerCase() !== auth.wallet) {
      throw Error('Select your authenticated wallet');
    }
    sessionGuard.assert(ticket);
    const signature = await s.signMessage(message);
    sessionGuard.assert(ticket);
    if (get(session)?.token !== auth.token) throw Error('Wallet session changed');
    return signature;
  }

  async pay(order: any): Promise<string> {
    const p = this.provider();
    if (Number((await p.getNetwork()).chainId) !== order.chain_id) {
      throw Error('Switch to the configured network');
    }
    const signer = await p.getSigner();
    if ((await signer.getAddress()).toLowerCase() !== order.owner.toLowerCase()) {
      throw Error('Select the wallet that reserved this space');
    }
    const contract = new Contract(
      order.token,
      ['function transfer(address,uint256) returns (bool)'],
      signer
    );
    const tx = await contract.transfer(order.treasury, BigInt(order.amount));
    return tx.hash;
  }

  watchWalletChanges(): () => void {
    if (typeof window === 'undefined') return () => {};
    const cleanups: Array<() => void> = [];
    const attached = new Set<any>();

    const bindProvider = (raw: any, meta: WalletProviderMeta, hydrateNow = false) => {
      if (!raw || attached.has(raw)) return;
      attached.add(raw);
      const entry = this.registerProvider(meta, raw);
      const onAccounts = (accounts: unknown) => {
        const list = Array.isArray(accounts) ? accounts.map(String) : [];
        walletSwitch.handleAccountsChanged(list, entry);
      };
      const onDisconnect = () => {
        walletSwitch.handleDisconnect(entry);
      };
      raw.on?.('accountsChanged', onAccounts);
      raw.on?.('disconnect', onDisconnect);
      cleanups.push(() => {
        raw.removeListener?.('accountsChanged', onAccounts);
        raw.removeListener?.('disconnect', onDisconnect);
      });
      if (hydrateNow && typeof raw.request === 'function') {
        void Promise.resolve(raw.request({ method: 'eth_accounts' }))
          .then((accs: unknown) => {
            const list = Array.isArray(accs) ? accs.map(String) : [];
            walletSwitch.hydrate(list, entry);
          })
          .catch(() => {});
      }
    };

    const eth = (window as any).ethereum;
    if (eth) {
      if (Array.isArray(eth.providers) && eth.providers.length) {
        eth.providers.forEach((p: any, idx: number) => {
          bindProvider(p, { id: `injected-${idx}`, name: providerLabel(p, `Wallet ${idx + 1}`) }, idx === 0);
        });
      } else {
        bindProvider(eth, { id: 'default', name: providerLabel(eth) }, true);
      }
    }

    const onAnnounce = (event: any) => {
      const detail = event?.detail;
      if (!detail?.provider || !detail?.info) return;
      const meta: WalletProviderMeta = {
        id: detail.info.uuid || detail.info.rdns || `eip6963-${this.registry.size}`,
        name: detail.info.name || providerLabel(detail.provider),
        rdns: detail.info.rdns
      };
      bindProvider(detail.provider, meta, this.registry.size === 0);
    };

    window.addEventListener('eip6963:announceProvider', onAnnounce);
    cleanups.push(() => window.removeEventListener('eip6963:announceProvider', onAnnounce));
    window.dispatchEvent(new Event('eip6963:requestProvider'));

    const checkActiveAccounts = () => {
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
      try {
        const { raw, meta } = this.rawProvider();
        if (typeof raw?.request !== 'function') return;
        void Promise.resolve(raw.request({ method: 'eth_accounts' }))
          .then((accs: unknown) => {
            const list = Array.isArray(accs) ? accs.map(String) : [];
            walletSwitch.handleAccountsChanged(list, meta);
          })
          .catch(() => {});
      } catch {
        // No wallet installed yet; nothing to poll.
      }
    };

    window.addEventListener('focus', checkActiveAccounts);
    document.addEventListener('visibilitychange', checkActiveAccounts);
    cleanups.push(() => {
      window.removeEventListener('focus', checkActiveAccounts);
      document.removeEventListener('visibilitychange', checkActiveAccounts);
    });

    return () => {
      for (const fn of cleanups) fn();
    };
  }
}

export const wallet = new MetaMaskProvider();
