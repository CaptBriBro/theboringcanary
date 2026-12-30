<script lang="ts">
 import {session} from '$lib/api';
 import WalletInbox from '$lib/components/WalletInbox.svelte';
 import type {PageData} from './$types';
 export let data:PageData;
</script>
<svelte:head><title>Canary Messenger | theboringcanary</title><meta name="robots" content="noindex,nofollow"/></svelte:head>
<section class="launch-hero messenger-hero"><p class="eyebrow">CANARY / MESSENGER</p><h1>Private by design.</h1><p>Wallet-to-wallet messaging on theboringcanary. Connect MetaMask here, not on the referring website.</p></section>
{#if data.invalid}<section class="panel"><h2>Integration or recipient unavailable.</h2><p>The external link is invalid, inactive or temporarily unavailable. No message will be prepared.</p><a class="cta" href="/messenger">Open my inbox instead ↗</a></section>
{:else}
 {#if data.partner}<section class="panel"><p class="eyebrow">REGISTERED INTEGRATION / MANUAL REVIEW</p><h2>{data.partner.label}</h2><p>{data.partner.domain}</p><p class="muted">This link may be copied to another site. It does not prove which site referred you.</p></section>{/if}
 {#if data.recipient}<section class="panel"><p class="eyebrow">REQUESTED RECIPIENT / VERIFY BEFORE SENDING</p><p class="wallet-address">{data.recipient}</p><p class="muted">The referring site supplied this address. Independently confirm it belongs to the intended recipient. Nothing is sent automatically.</p></section>{/if}
 {#if $session}{#key $session.token+':'+data.recipient}<WalletInbox address={$session.wallet} initialRecipient={data.recipient}/>{/key}
 {:else}<section class="empty-state"><h2>Connect your wallet.</h2><p>Use Connect MetaMask in the header. A login signature does not transfer funds. Never enter your recovery phrase.</p><a href="/help">Help & safety ↗</a></section>{/if}
{/if}
