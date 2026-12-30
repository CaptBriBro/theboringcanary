<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/stores';
  import { session } from '$lib/api';
  import { wallet, discoveredWallets } from '$lib/wallet';

  let error = '';
  let busy = false;
  let selectedProviderId = '';

  $: isIt =
    $page.url.pathname === '/it' ||
    $page.url.pathname.startsWith('/it/') ||
    (typeof navigator !== 'undefined' && (navigator.language || '').toLowerCase().startsWith('it'));

  $: if (!selectedProviderId && $discoveredWallets.length) {
    selectedProviderId = $discoveredWallets[0].id;
  }

  function formatError(e: unknown): string {
    const code = (e as any)?.code;
    if (code === 4001 || code === 'ACTION_REJECTED') {
      return isIt
        ? 'Richiesta wallet rifiutata. Puoi riprovare quando vuoi.'
        : 'Wallet request declined. You can try again when ready.';
    }
    return e instanceof Error ? e.message : String(e);
  }

  async function connect() {
    if (busy) return;
    busy = true;
    try {
      error = '';
      await wallet.login(selectedProviderId ? { providerId: selectedProviderId } : {});
    } catch (e) {
      error = formatError(e);
    } finally {
      busy = false;
    }
  }

  async function switchOrAddAccount() {
    if (busy) return;
    busy = true;
    try {
      error = '';
      await wallet.login({
        forceAccountPicker: true,
        ...(selectedProviderId ? { providerId: selectedProviderId } : {})
      });
    } catch (e) {
      error = formatError(e);
    } finally {
      busy = false;
    }
  }

  async function disconnect() {
    if (busy) return;
    busy = true;
    try {
      error = '';
      await wallet.logout();
    } catch {
      error = isIt
        ? 'Logout sul server non confermato; sessione locale chiusa.'
        : 'Server logout could not be confirmed; session cleared locally.';
    } finally {
      busy = false;
    }
  }

  onMount(() => wallet.watchWalletChanges());
</script>

<div class="wallet-controls">
  {#if $discoveredWallets.length > 1}
    <select
      class="wallet-provider-select"
      aria-label={isIt ? 'Seleziona wallet' : 'Select wallet provider'}
      bind:value={selectedProviderId}
      onchange={() => wallet.selectProvider(selectedProviderId)}
      disabled={busy}
    >
      {#each $discoveredWallets as w (w.id)}
        <option value={w.id}>{w.name}</option>
      {/each}
    </select>
  {/if}
  {#if $session}
    <button
      type="button"
      class="secondary"
      disabled={busy}
      onclick={switchOrAddAccount}
      title={isIt
        ? 'Cambia account o collega un altro account non connesso da MetaMask'
        : 'Switch account or connect another unconnected account in MetaMask'}
    >
      {isIt ? 'Cambia account' : 'Switch account'}
    </button>
    <button type="button" disabled={busy} onclick={disconnect}>
      {$session.wallet.slice(0, 8)}… Disconnect
    </button>
  {:else}
    <button type="button" disabled={busy} onclick={connect}>
      {busy ? 'Connecting…' : 'Connect MetaMask ↗'}
    </button>
  {/if}
</div>
{#if error}
  <small role="alert">{error} <a href="/help">Help & safety</a></small>
{/if}
