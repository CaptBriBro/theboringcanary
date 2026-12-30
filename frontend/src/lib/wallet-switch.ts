// Isolated state machine for wallet/account changes (EIP-1193 & EIP-6963).
export type WalletPromptKind =
  | 'switch-account'
  | 'unconnected-account'
  | 'connect-detected'
  | 'provider-changed';

export interface WalletProviderMeta {
  id: string;
  name: string;
  rdns?: string;
}

export interface WalletSwitchPrompt {
  kind: WalletPromptKind;
  previousWallet: string | null;
  detectedWallet: string | null;
  providerId: string;
  providerName: string;
}

function norm(address?: string | null): string | null {
  const v = (address || '').trim().toLowerCase();
  return /^0x[0-9a-f]{40}$/.test(v) ? v : null;
}

export class WalletSwitchController {
  private authenticatedWallet: string | null = null;
  private observedWallet: string | null = null;
  private hadConnection = false;
  private connectingPermission = false;
  private signingWallet: string | null = null;
  private activeProvider: WalletProviderMeta = { id: 'default', name: 'MetaMask' };
  private dismissedSignature: string | null = null;
  private prompt: WalletSwitchPrompt | null = null;
  private readonly listeners = new Set<(prompt: WalletSwitchPrompt | null) => void>();
  private readonly hooks: {
    onInvalidate: () => void;
    onDisconnectSession: () => void;
  };

  constructor(hooks: {
    onInvalidate: () => void;
    onDisconnectSession: () => void;
  }) {
    this.hooks = hooks;
  }

  subscribe(fn: (prompt: WalletSwitchPrompt | null) => void): () => void {
    this.listeners.add(fn);
    fn(this.prompt);
    return () => this.listeners.delete(fn);
  }

  getPrompt(): WalletSwitchPrompt | null {
    return this.prompt;
  }

  getActiveProvider(): WalletProviderMeta {
    return this.activeProvider;
  }

  setActiveProvider(meta: WalletProviderMeta): void {
    this.activeProvider = meta;
  }

  private emit(next: WalletSwitchPrompt | null): void {
    if (next) {
      const sig = `${next.kind}:${next.previousWallet ?? ''}:${next.detectedWallet ?? ''}:${next.providerId}`;
      if (this.dismissedSignature === sig) return;
    }
    this.prompt = next;
    for (const fn of this.listeners) fn(this.prompt);
  }

  hydrate(accounts: string[], provider?: WalletProviderMeta): void {
    if (provider) this.activeProvider = provider;
    const first = norm(accounts[0]);
    this.observedWallet = first;
    if (first) this.hadConnection = true;
    if (this.authenticatedWallet && first !== this.authenticatedWallet) {
      this.hooks.onInvalidate();
      this.emit({
        kind: first ? 'switch-account' : 'unconnected-account',
        previousWallet: this.authenticatedWallet,
        detectedWallet: first,
        providerId: this.activeProvider.id,
        providerName: this.activeProvider.name
      });
    }
  }

  syncSession(wallet: string | null, provider?: WalletProviderMeta): void {
    const normalized = norm(wallet);
    this.authenticatedWallet = normalized;
    if (provider) this.activeProvider = provider;
    if (normalized) {
      this.observedWallet = normalized;
      this.hadConnection = true;
      this.dismissedSignature = null;
      if (
        this.prompt &&
        (this.prompt.detectedWallet === normalized || this.prompt.kind === 'unconnected-account')
      ) {
        this.emit(null);
      }
    }
  }

  beginPermissionRequest(): void {
    this.connectingPermission = true;
    this.dismissedSignature = null;
  }

  beginSigning(wallet: string): void {
    const normalized = norm(wallet);
    this.connectingPermission = false;
    this.signingWallet = normalized;
    if (normalized) {
      this.observedWallet = normalized;
      this.hadConnection = true;
    }
  }

  endLoginAttempt(): void {
    this.connectingPermission = false;
    this.signingWallet = null;
  }

  handleAccountsChanged(accounts: string[], provider?: WalletProviderMeta): void {
    const meta = provider ?? this.activeProvider;
    const providerChanged = meta.id !== this.activeProvider.id;
    const next = norm(accounts[0]);

    // A new state from the wallet resets prior dismissal if the target itself changed.
    if (this.dismissedSignature) {
      const currentSigPart = `:${next ?? ''}:${meta.id}`;
      if (!this.dismissedSignature.endsWith(currentSigPart)) {
        this.dismissedSignature = null;
      }
    }

    if (this.connectingPermission && !providerChanged) {
      this.observedWallet = next;
      if (next) this.hadConnection = true;
      return;
    }

    if (this.signingWallet) {
      if (next === this.signingWallet && !providerChanged) return;
      this.hooks.onInvalidate();
      const prev = this.authenticatedWallet ?? this.signingWallet;
      this.observedWallet = next;
      if (next) this.hadConnection = true;
      this.emit({
        kind: !next
          ? 'unconnected-account'
          : providerChanged
            ? 'provider-changed'
            : this.authenticatedWallet
              ? 'switch-account'
              : 'connect-detected',
        previousWallet: prev,
        detectedWallet: next,
        providerId: meta.id,
        providerName: meta.name
      });
      return;
    }

    if (this.authenticatedWallet) {
      if (next === this.authenticatedWallet && !providerChanged) {
        this.observedWallet = next;
        this.dismissedSignature = null;
        if (this.prompt) this.emit(null);
        return;
      }
      this.hooks.onInvalidate();
      if (!providerChanged) this.observedWallet = next;
      if (next) this.hadConnection = true;
      this.emit({
        kind: !next
          ? 'unconnected-account'
          : providerChanged
            ? 'provider-changed'
            : 'switch-account',
        previousWallet: this.authenticatedWallet,
        detectedWallet: next,
        providerId: meta.id,
        providerName: meta.name
      });
      return;
    }

    // No active Canary session: detect account switch or switch to an unconnected account in wallet.
    if (next && (next !== this.observedWallet || providerChanged)) {
      const prev = this.observedWallet;
      if (!providerChanged) this.observedWallet = next;
      this.hadConnection = true;
      this.hooks.onInvalidate();
      this.emit({
        kind: providerChanged ? 'provider-changed' : 'connect-detected',
        previousWallet: prev,
        detectedWallet: next,
        providerId: meta.id,
        providerName: meta.name
      });
      return;
    }

    if (!next && !providerChanged && (this.observedWallet !== null || this.hadConnection)) {
      const prev = this.observedWallet;
      this.observedWallet = null;
      this.hooks.onInvalidate();
      this.emit({
        kind: 'unconnected-account',
        previousWallet: prev,
        detectedWallet: null,
        providerId: meta.id,
        providerName: meta.name
      });
    }
  }

  handleDisconnect(provider?: WalletProviderMeta): void {
    if (provider && provider.id !== this.activeProvider.id) return;
    this.hooks.onInvalidate();
    this.observedWallet = null;
    this.authenticatedWallet = null;
    this.emit(null);
    this.hooks.onDisconnectSession();
  }

  dismiss(): void {
    if (this.prompt) {
      this.dismissedSignature = `${this.prompt.kind}:${this.prompt.previousWallet ?? ''}:${this.prompt.detectedWallet ?? ''}:${this.prompt.providerId}`;
    }
    this.prompt = null;
    for (const fn of this.listeners) fn(null);
  }
}
