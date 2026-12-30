<script lang="ts">import {page} from '$app/stores';</script>
<svelte:head><title>Page unavailable | theboringcanary</title><meta name="robots" content="noindex"/></svelte:head>
<section class="error-page"><p class="eyebrow">CANARY / {$page.status}</p><h1>Something went off the grid.</h1><p>{$page.status===404?'This page or artwork is not available.':'The request could not be completed. Please try again later.'}</p><div class="row"><a class="cta" href="/en">Return home ↗</a><a class="cta secondary" href="/wall">Explore the wall</a></div></section>
