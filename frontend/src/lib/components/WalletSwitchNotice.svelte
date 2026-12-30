<script lang="ts">
  import { page } from '$app/stores';
  import { session } from '$lib/api';
  import { wallet, walletPrompt, walletSwitch } from '$lib/wallet';

  let busy = false;
  let error = '';

  $: isIt =
    $page.url.pathname === '/it' ||
    $page.url.pathname.startsWith('/it/') ||
    (typeof navigator !== 'undefined' && (navigator.language || '').toLowerCase().startsWith('it'));

  function short(addr: string | null | undefined): string {
    if (!addr) return '';
    return `${addr.slice(0, 6)}…${addr.slice(-4)}`;
  }

  function formatErr(e: unknown): string {
    const code = (e as any)?.code;
    if (code === 4001 || code === 'ACTION_REJECTED') {
      return isIt
        ? 'Richiesta rifiutata nel wallet. Puoi riprovare quando vuoi.'
        : 'Wallet request declined. You can try again when ready.';
    }
    return e instanceof Error ? e.message : String(e);
  }

  async function switchToDetected() {
    const p = $walletPrompt;
    if (!p || busy) return;
    busy = true;
    error = '';
    try {
      await wallet.login({
        targetAddress: p.detectedWallet,
        forceAccountPicker: !p.detectedWallet,
        providerId: p.providerId
      });
    } catch (e) {
      error = formatErr(e);
    } finally {
      busy = false;
    }
  }

  async function connectAnother() {
    const p = $walletPrompt;
    if (busy) return;
    busy = true;
    error = '';
    try {
      await wallet.login({
        forceAccountPicker: true,
        providerId: p?.providerId
      });
    } catch (e) {
      error = formatErr(e);
    } finally {
      busy = false;
    }
  }

  async function disconnectCurrent() {
    if (busy) return;
    busy = true;
    error = '';
    try {
      await wallet.logout();
    } catch {
      error = isIt
        ? 'Logout sul server non confermato; sessione locale chiusa.'
        : 'Server logout could not be confirmed; session cleared locally.';
    } finally {
      busy = false;
    }
  }

  function dismiss() {
    error = '';
    walletSwitch.dismiss();
  }
</script>

{#if $walletPrompt}
  {@const p = $walletPrompt}
  <aside
    class="wallet-switch-banner"
    role="region"
    aria-live="polite"
    aria-label={isIt ? 'Avviso cambio account o wallet' : 'Wallet account change notice'}
  >
    <div class="wallet-switch-inner">
      <div class="wallet-switch-copy">
        <span class="eyebrow">
          {isIt ? `RILEVATO CAMBIO IN ${p.providerName.toUpperCase()}` : `${p.providerName.toUpperCase()} CHANGE DETECTED`}
        </span>
        {#if p.kind === 'unconnected-account'}
          <strong>
            {isIt
              ? `L'account o wallet selezionato in ${p.providerName} non è ancora connesso a questo sito.`
              : `The account selected in ${p.providerName} is not connected to this site yet.`}
          </strong>
          <p>
            {#if $session}
              {isIt
                ? `Sei attualmente autenticato come ${short($session.wallet)}. Vuoi collegare il nuovo account non connesso e passare a quello?`
                : `You are currently signed in as ${short($session.wallet)}. Would you like to connect the new account and switch to it?`}
            {:else}
              {isIt
                ? `Vuoi autorizzare e collegare il nuovo account in ${p.providerName} per accedere a Canary?`
                : `Would you like to authorize and connect the selected account in ${p.providerName} to sign in?`}
            {/if}
          </p>
        {:else if p.kind === 'switch-account' || p.kind === 'provider-changed'}
          <strong>
            {isIt
              ? p.kind === 'provider-changed'
                ? `Hai selezionato un altro wallet (${p.providerName}: ${short(p.detectedWallet)}).`
                : `Hai cambiato account in ${p.providerName}: da ${short(p.previousWallet)} a ${short(p.detectedWallet)}.`
              : p.kind === 'provider-changed'
                ? `Another wallet became active (${p.providerName}: ${short(p.detectedWallet)}).`
                : `Account changed in ${p.providerName}: from ${short(p.previousWallet)} to ${short(p.detectedWallet)}.`}
          </strong>
          <p>
            {isIt
              ? `Vuoi cambiare sessione e accedere con ${short(p.detectedWallet)}, oppure collegare un altro account non ancora connesso?`
              : `Would you like to switch your Canary session to ${short(p.detectedWallet)}, or connect another unconnected account?`}
          </p>
        {:else}
          <strong>
            {isIt
              ? `Nuovo account attivo in ${p.providerName}: ${short(p.detectedWallet)}.`
              : `Active account changed in ${p.providerName}: ${short(p.detectedWallet)}.`}
          </strong>
          <p>
            {isIt
              ? `Questo account non ha ancora una sessione attiva su Canary. Vuoi collegarlo e accedere, o scegliere un altro account?`
              : `This account is not signed in to Canary yet. Would you like to connect and sign in, or choose another account?`}
          </p>
        {/if}
        {#if error}
          <p role="alert" class="wallet-switch-error">{error}</p>
        {/if}
      </div>

      <div class="row wallet-switch-actions">
        {#if p.detectedWallet}
          <button type="button" disabled={busy} onclick={switchToDetected}>
            {busy
              ? isIt
                ? 'Collegamento…'
                : 'Connecting…'
              : isIt
                ? `Passa a ${short(p.detectedWallet)} e accedi ↗`
                : `Switch to ${short(p.detectedWallet)} ↗`}
          </button>
          <button type="button" class="secondary" disabled={busy} onclick={connectAnother}>
            {isIt ? 'Collega altro account…' : 'Connect another account…'}
          </button>
        {:else}
          <button type="button" disabled={busy} onclick={connectAnother}>
            {busy
              ? isIt
                ? 'Autorizzazione…'
                : 'Authorizing…'
              : isIt
                ? 'Collega nuovo account e accedi ↗'
                : 'Connect new account & sign in ↗'}
          </button>
        {/if}
        {#if $session}
          <button type="button" class="secondary" disabled={busy} onclick={disconnectCurrent}>
            {isIt ? 'Disconnetti' : 'Disconnect session'}
          </button>
        {/if}
        <button type="button" class="secondary" disabled={busy} onclick={dismiss}>
          {$session
            ? isIt
              ? 'Mantieni attuale'
              : 'Keep current'
            : isIt
              ? 'Ignora'
              : 'Dismiss'}
        </button>
      </div>
    </div>
  </aside>
{/if}
