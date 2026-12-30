<script lang="ts">
 import {api} from '$lib/api';import {usdc} from '$lib/payments';import VerifiedRefund from './VerifiedRefund.svelte';
 let rows:any[]=[],busy=false,error='',loaded=false;
 async function load(){busy=true;error='';try{rows=await api.request('/admin/commerce/credit-reviews');loaded=true}catch(e){error=String(e)}finally{busy=false}}
</script>
<section class="panel"><h2>Credit purchases in review</h2><button class="secondary" disabled={busy} onclick={load}>Load credit reviews</button>{#each rows as p (p.id)}<article class="panel" style="overflow-wrap:anywhere"><h3>{p.credits} credits · {usdc(p.amount)} USDC</h3><p>{p.id}<br/>{p.owner}<br/>{p.tx_hash}</p><p>{p.outcome}</p><VerifiedRefund paymentId={p.id} refundHash={p.refund_hash}/></article>{:else}{#if loaded}<p>No credit purchases in review.</p>{/if}{/each}{#if error}<p role="alert">{error}</p>{/if}</section>
