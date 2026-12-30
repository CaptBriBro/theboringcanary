<script lang="ts">
 import {api} from '$lib/api';
 export let orderId:string;
 let notes:any[]=[],note='',busy=false,error='';
 async function load(){notes=await api.request(`/admin/payments/review/${encodeURIComponent(orderId)}/notes`)}
 async function run(add=false){busy=true;error='';try{if(add){await api.request(`/admin/payments/review/${encodeURIComponent(orderId)}/notes`,'POST',{reason:note});note=''}await load()}catch(e){error=String(e)}finally{busy=false}}
</script>
<details><summary>Reconciliation journal</summary><p class="muted">Notes only. No funds are transferred and no financial status changes.</p><button class="secondary" disabled={busy} onclick={()=>run()}>Load latest notes</button>{#each notes as n (n.id)}<p>{new Date(n.created*1000).toISOString()} · {n.note}</p>{/each}<label>Operational note<textarea bind:value={note} maxlength="1000"/></label><button disabled={busy||note.trim().length<3} onclick={()=>run(true)}>Append note</button>{#if error}<p role="alert">{error}</p>{/if}</details>
