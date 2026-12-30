<script module lang="ts">
  // Ephemeral in-memory draft (never stored on disk) so pre-login input survives layout {#key $session.token} remount, then clears immediately.
  const ephemeralDraft = { recipient: '', message: '', deferred: false };
  function clearEphemeralDraft() {
    ephemeralDraft.recipient = '';
    ephemeralDraft.message = '';
    ephemeralDraft.deferred = false;
  }
</script>

<script lang="ts">
  import { onMount } from 'svelte';
  import { session } from '$lib/api';
  import { wallet } from '$lib/wallet';
  import WalletInbox from '$lib/components/WalletInbox.svelte';
  import type { PageData } from './$types';

  export let data: PageData;

  const carried = { ...ephemeralDraft };
  if ($session) clearEphemeralDraft();

  let draftRecipient = data.prefillTo || carried.recipient || '';
  let draftMessage = carried.message || '';
  let draftDeferred = carried.deferred || false;
  let connecting = false;
  let connectError = '';

  $: isIt = data.lang === 'it';
  $: byteLength = new TextEncoder().encode(draftMessage).length;
  $: if (!$session) {
    ephemeralDraft.recipient = draftRecipient;
    ephemeralDraft.message = draftMessage;
    ephemeralDraft.deferred = draftDeferred;
  }

  onMount(() => {
    if ($session) clearEphemeralDraft();
  });

  async function signInToSend() {
    if (connecting) return;
    connecting = true;
    connectError = '';
    try {
      await wallet.login();
    } catch (e: any) {
      const code = e?.code;
      connectError =
        code === 4001 || code === 'ACTION_REJECTED'
          ? isIt
            ? 'Richiesta rifiutata nel wallet. Puoi riprovare quando vuoi.'
            : 'Wallet request declined. You can try again when ready.'
          : e instanceof Error
            ? e.message
            : String(e);
    } finally {
      connecting = false;
    }
  }
</script>

<svelte:head>
  <title>
    {isIt
      ? 'Messaggi privati Web3 wallet-to-wallet'
      : 'Private Web3 Wallet-to-Wallet Messaging'} | theboringcanary
  </title>
  <meta name="description" content={data.copy.description} />
  <link rel="canonical" href={`${data.origin}/${data.lang}`} />
  <link rel="alternate" hreflang="en" href={`${data.origin}/en`} />
  <link rel="alternate" hreflang="it" href={`${data.origin}/it`} />
  <link rel="alternate" hreflang="x-default" href={`${data.origin}/en`} />
  <meta property="og:title" content={data.copy.title} />
  <meta property="og:description" content={data.copy.description} />
  <meta property="og:url" content={`${data.origin}/${data.lang}`} />
</svelte:head>

<section class="hero">
  <p class="eyebrow">
    001 / {isIt ? 'MESSAGGISTICA PRIVATA WEB3' : 'PRIVATE WALLET MESSAGING'}
  </p>
  <div class="row">
    <h1>{data.copy.title}</h1>
    <span class="hero-arrow" aria-hidden="true">↗</span>
  </div>
  <p class="readable">{data.copy.description}</p>
</section>

<section aria-label={isIt ? 'Invia un messaggio privato' : 'Send a private message'}>
  {#if $session}
    {#key $session.token}
      <WalletInbox
        address={$session.wallet}
        defaultSection="compose"
        initialRecipient={draftRecipient}
        initialMessage={draftMessage}
        initialDeferred={draftDeferred}
      />
    {/key}
  {:else}
    <div class="home-compose-grid">
      <section class="panel home-compose-panel">
        <p class="eyebrow">{isIt ? 'NUOVO MESSAGGIO CIFRATO' : 'NEW ENCRYPTED MESSAGE'}</p>
        <h2>{isIt ? 'Invia un messaggio a un wallet.' : 'Send a message to a wallet.'}</h2>
        <label>
          {isIt ? 'Wallet destinatario' : 'Recipient wallet'}
          <input
            placeholder="0x…"
            bind:value={draftRecipient}
            autocomplete="off"
            spellcheck="false"
          />
        </label>
        <label>
          {isIt ? 'Messaggio privato' : 'Private message'}
          <textarea
            bind:value={draftMessage}
            maxlength="4096"
            placeholder={isIt
              ? 'Scrivi il tuo messaggio. Verrà cifrato sul tuo dispositivo dopo aver collegato il wallet…'
              : 'Write your message. It will be encrypted on your device after connecting your wallet…'}
          ></textarea>
        </label>
        <label class="row">
          <input style="width:auto" type="checkbox" bind:checked={draftDeferred} />
          {isIt
            ? 'Consenti consegna differita se il destinatario non ha ancora una chiave di cifratura'
            : 'Allow deferred delivery when the recipient has no encryption key yet'}
        </label>
        <p class="muted">{byteLength} / 4096 UTF-8 bytes</p>
        <div class="row">
          <button type="button" disabled={connecting} onclick={signInToSend}>
            {connecting
              ? isIt
                ? 'Collegamento wallet…'
                : 'Connecting wallet…'
              : isIt
                ? 'Collega wallet per cifrare e inviare ↗'
                : 'Sign in with wallet to encrypt & send ↗'}
          </button>
          <a class="cta secondary" href="/start?lang={data.lang}">
            {isIt ? 'Come funziona' : 'How it works'}
          </a>
        </div>
        {#if connectError}
          <p role="alert">{connectError}</p>
        {/if}
      </section>

      <aside class="panel home-compose-aside">
        <p class="eyebrow">{isIt ? 'PRIVACY & CHIAVI' : 'PRIVACY & KEYS'}</p>
        <h3>{isIt ? 'Cifrato prima di lasciare il browser.' : 'Encrypted before leaving your browser.'}</h3>
        <p class="muted">
          {isIt
            ? 'Collega MetaMask (o un altro wallet EVM) per firmare l’accesso gratuito e attivare la tua chiave locale X25519. La bozza qui a fianco resterà compilata dopo il login.'
            : 'Connect MetaMask (or another EVM wallet) to sign in for free and activate your local X25519 key. Your draft on the left is preserved after login.'}
        </p>
        <div class="row">
          <a class="cta secondary" href="/business">
            {isIt ? 'Team & Business' : 'Team & Business'} ↗
          </a>
          <a class="cta secondary" href="/developers">
            {isIt ? 'Integra sul tuo sito' : 'Embed on your site'} ↗
          </a>
        </div>
      </aside>
    </div>
  {/if}
</section>

<h2 class="section-title">{data.copy.how}</h2>
<div class="grid">
  {#each data.copy.features as f, i}
    <article class="panel feature-card">
      <p class="eyebrow">0{i + 1}</p>
      <h3>{f}</h3>
      <p>{data.copy.details[i]}</p>
    </article>
  {/each}
</div>

<h2 class="section-title">{data.copy.faq}</h2>
{#each data.copy.questions as [q, a]}
  <details class="panel">
    <summary>{q}</summary>
    <p>{a}</p>
  </details>
{/each}

<section class="panel welcome-callout secondary-wall-callout">
  <div>
    <p class="eyebrow">002 / THE COLLECTIVE CANVAS</p>
    <h2>{data.copy.wallHeading}</h2>
    <p>{data.copy.wallSummary}</p>
  </div>
  <div class="row">
    <a class="cta secondary" href="/wall">{data.copy.wall} ↗</a>
    <a href="/history">{data.copy.history} →</a>
  </div>
</section>
