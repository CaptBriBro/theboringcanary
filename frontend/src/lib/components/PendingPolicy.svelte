<script lang="ts">
  import {onMount} from 'svelte';
  import {api} from '$lib/api';
  type Policy={enabled:boolean;retention_days:number;max_outgoing:number;max_incoming:number;per_pair_daily:number};
  let policy:Policy|null=null,error='',status='',busy=false;
  async function run(fn:()=>Promise<void>){if(busy)return;busy=true;error='';status='';try{await fn()}catch(e){error=String(e)}finally{busy=false}}
  onMount(()=>{void run(async()=>{policy=await api.request('/admin/mail/pending-policy')})});
  async function save(){await run(async()=>{if(!policy)return;policy=await api.request('/admin/mail/pending-policy','PATCH',policy);status='Settings saved. Existing messages keep their original expiry.'})}
</script>
<section class="panel"><h2>Deferred delivery policy</h2>
  <p class="muted">Pending ciphertext counts against the sender's mailbox. Disabling new pending sends does not prevent already queued messages from being delivered.</p>
  {#if policy}
    <label class="row"><input style="width:auto" type="checkbox" bind:checked={policy.enabled}/> Enable new deferred messages</label>
    <div class="grid"><label>Retention (days)<input type="number" min="1" max="365" bind:value={policy.retention_days}/></label><label>Pending per sender<input type="number" min="0" max="10000" bind:value={policy.max_outgoing}/></label><label>Pending per recipient<input type="number" min="0" max="10000" bind:value={policy.max_incoming}/></label><label>Daily per sender/recipient pair<input type="number" min="0" max="1000" bind:value={policy.per_pair_daily}/></label></div>
    <button disabled={busy} onclick={save}>Save pending mail policy</button>
  {/if}
  {#if status}<p role="status">{status}</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
</section>
