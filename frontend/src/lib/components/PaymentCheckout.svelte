<script lang="ts">
  import { onMount } from 'svelte';
  import { checkout, usdc, type CheckoutOrder } from '$lib/payments';
  export let order: CheckoutOrder;
  export let onsettled: () => Promise<void> = async () => {};
  let hash='', message='', busy=false, now=Math.floor(Date.now()/1000), result='';
  onMount(()=>{hash=checkout.recoverHash(order);const timer=setInterval(()=>now=Math.floor(Date.now()/1000),1000);return ()=>clearInterval(timer)});
  $: remaining=Math.max(0,order.expires-now);
  async function pay(){busy=true;message='';try{hash=await checkout.pay(order);try{await checkout.watch(order,hash);message='Transaction submitted and registered for automatic verification. Do not send again.'}catch{message='Transaction submitted; automatic verification could not be registered. Keep this hash and use Verify existing payment. Do not send again.'}}catch(e){message=String(e)}finally{busy=false}}
  async function verify(){busy=true;message='';try{checkout.rememberHash(order,hash.trim());try{await checkout.watch(order,hash)}catch{/* Manual verification remains available */}const r=await checkout.verify(order,hash);result=r.status;message=r.ok?'Payment verified. Space and AI credits unlocked.':'Payment recorded for manual review: '+r.outcome+'. Do not send again.';await onsettled()}catch(e){message=String(e)}finally{busy=false}}
</script>
<section class="panel">
  <h2>Crypto checkout</h2>
  <p>Order {order.id}</p>
  <p><strong>{usdc(order.amount)} USDC</strong> · {order.w} × {order.h} pixels</p>
  {#if order.quoted_amount!==null && order.quoted_amount!==order.amount}<p class="muted">Includes a small unique payment reference adjustment. Send the exact amount shown.</p>{/if}
  <p>Chain ID: {order.chain_id ?? 'Legacy order'} · Status: {result || order.status}</p>{#if order.watch_status}<p>Automatic verification: {order.watch_status}</p>{/if}
  {#if order.status==='reserved' && !result}<p>Reservation: {Math.floor(remaining/60)}m {remaining%60}s remaining</p>{/if}
  {#if order.token}<p class="muted">Token: {order.token}<br/>Recipient: {order.treasury}</p>{/if}
  {#if (order.status==='reserved'||order.status==='expired') && !result && order.token}
    <button disabled={busy||!!hash||order.status!=='reserved'||remaining===0} onclick={pay}>Pay exact amount with MetaMask</button>
    <label>Transaction hash<input placeholder="0x…" bind:value={hash} disabled={busy}/></label>
    <button class="secondary" disabled={busy||!/^0x[0-9a-fA-F]{64}$/.test(hash.trim())} onclick={verify}>Verify existing payment</button>
    <p class="muted">{order.confirmations} confirmations{order.require_finalized?' and chain finality':''} required. A reservation can expire while a payment is confirming. Verified late payments or unavailable spaces require manual review.</p>
  {:else if order.refund_hash}<p style="overflow-wrap:anywhere">Full refund verified: {order.refund_hash}</p>
  {:else if order.status==='payment_review'||result==='payment_review'}<p>Payment recorded. Contact support with your order ID. Do not pay again.</p>
  {:else if order.status==='paid'||result==='paid'}<a href="/studio">Open AI Artwork Studio</a>
  {:else}<p>Legacy order — contact support before transferring funds.</p>{/if}
  {#if message}<p role="status">{message}</p>{/if}
</section>
