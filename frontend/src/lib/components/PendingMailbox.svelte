<script lang="ts">
  import type {PendingNotice,PendingOutgoing} from '$lib/encryption/types';
  export let sent:PendingOutgoing[]=[];
  export let received:PendingNotice[]=[];
  export let busy=false;
  export let release:(m:PendingOutgoing)=>void;
  export let claim:(id:string)=>void;
  export let cancel:(id:string)=>void;
  export let block:(address:string)=>void;
</script>
<section class="panel">
  <h2>Pending delivery</h2>
  <p class="muted">Standard deferred messages need the sender to return. Experimental offline messages can be claimed by the recipient without the sender, but require both release authorities to decrypt.</p>
  <h3>Outgoing ({sent.length})</h3>
  {#each sent as m (m.id)}
    <article class="panel"><strong>{m.recipient}</strong><p>{m.offline?'Recipient can claim without sender online':m.ready?'Recipient ready · release from this device':'Waiting for recipient encryption key'}</p><small>Expires {new Date(m.expires*1000).toLocaleDateString()}</small>
      <div class="row">{#if !m.offline}<button disabled={busy||!m.ready} onclick={()=>release(m)}>Deliver</button>{/if}<button class="secondary" disabled={busy} onclick={()=>cancel(m.id)}>Cancel</button></div>
    </article>
  {:else}<p class="muted">No queued outgoing messages.</p>{/each}
  <h3>Incoming ({received.length})</h3>
  {#each received as m (m.id)}
    <article class="panel"><strong>{m.sender}</strong><p>{m.offline?'Experimental offline message · claim without sender, then authenticate to both authorities.':'Encrypted message awaiting sender delivery. No content is available yet.'}</p><small>Expires {new Date(m.expires*1000).toLocaleDateString()}</small>
      <div class="row">{#if m.offline}<button disabled={busy} onclick={()=>claim(m.id)}>Claim encrypted message</button>{/if}<button class="secondary" disabled={busy} onclick={()=>cancel(m.id)}>Decline</button><button class="secondary" disabled={busy} onclick={()=>block(m.sender)}>Block sender</button></div>
    </article>
  {:else}<p class="muted">No pending incoming messages.</p>{/each}
</section>
