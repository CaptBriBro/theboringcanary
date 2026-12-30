<script lang="ts">
 import {serviceGroups} from '$lib/experience/services';
 import {session} from '$lib/api';
</script>
<svelte:head><title>All services | theboringcanary</title><meta name="description" content="Explore Canary Wall, Studio, Connect, Business and developer tools."/></svelte:head>
<section class="launch-hero"><p class="eyebrow">CANARY / SERVICE DIRECTORY</p><h1>One wallet.<br/>Many possibilities.</h1><p>Explore the entire Canary ecosystem from one place. Connect MetaMask when you need to access your private services.</p></section>
<div class="service-directory">{#each serviceGroups as group}<section class="panel service-group"><p class="eyebrow">{group.index} / CANARY</p><h2>{group.title}</h2><p>{group.description}</p><ul>{#each group.items as item}<li><a href={item.href}><strong>{item.label} ↗</strong><small>{item.description}</small></a></li>{/each}</ul></section>{/each}</div>
{#if $session?.admin}<section class="panel"><h2>Administration</h2><a class="cta" href="/admin">Open Control Center ↗</a></section>{/if}
<p class="muted">The service directory is public. Wallet-protected pages still require authentication. Experimental features and payments depend on deployment configuration.</p>
