<script lang="ts">
 import {page} from '$app/stores';import SecureBusinessInbox from '$lib/components/SecureBusinessInbox.svelte';
 $: id=$page.params.id??'';$: owner=$page.url.searchParams.get('owner')??'';
</script>
{#key id+'|'+owner}<SecureBusinessInbox {id} {owner}/>{/key}
