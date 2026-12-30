<script lang="ts">
 import {api} from '$lib/api';import {onMount} from 'svelte';
 export let paymentId:string;export let refundHash:string|null=null;
 let hash='',error='',busy=false,verified=refundHash;
 async function record(){if(!confirm('Verify an already executed full refund? This does not send money.'))return;busy=true;error='';try{const result=await api.request(`/admin/commerce/refunds/${paymentId}`,'POST',{tx_hash:hash.trim()});verified=result.tx_hash}catch(e){error=String(e)}finally{busy=false}}
 onMount(async()=>{try{const r=await api.request(`/admin/commerce/refunds/${paymentId}`);verified=r?.tx_hash||null}catch(e){error=String(e)}})
</script>
<div class="panel"><h4>Verified refund</h4>{#if verified}<p role="status" style="overflow-wrap:anywhere">Full refund recorded: {verified}</p>{:else}<p class="muted">Only unallocated payments. Transfer outside this site from the original treasury to the original payer, on the same chain, for the exact received amount. Record the existing transaction here; this does not initiate a transfer.</p><label>Refund transaction hash<input bind:value={hash} placeholder="0x…" disabled={busy}/></label><button class="secondary" disabled={busy||!/^0x[0-9a-fA-F]{64}$/.test(hash.trim())} onclick={record}>Verify and record refund</button>{/if}{#if error}<p role="alert">{error}</p>{/if}</div>
