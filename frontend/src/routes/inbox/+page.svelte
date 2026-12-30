<script lang="ts">
  import PageHeading from '$lib/components/PageHeading.svelte';import EmptyState from '$lib/components/EmptyState.svelte';
 import {page} from '$app/stores';
  import {session} from '$lib/api';
  import WalletInbox from '$lib/components/WalletInbox.svelte';
</script>
<svelte:head><title>Wallet inbox | theboringcanary</title><meta name="robots" content="noindex"/></svelte:head>
<PageHeading index="004 / CONNECT" title="Your wallet inbox." description="Private text messages between wallet addresses."/>
{#if $session}
  {#key $session.token}<WalletInbox address={$session.wallet} initialRecipient={/^0x[0-9a-fA-F]{40}$/.test($page.url.searchParams.get('to')||'')?($page.url.searchParams.get('to')||''):''}/>{/key}
{:else}<EmptyState title="Your wallet is your identity." description="Connect MetaMask using the button in the header to continue."/>{/if}
