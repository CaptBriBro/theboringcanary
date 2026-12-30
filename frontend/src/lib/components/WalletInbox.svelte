<script lang="ts">
  import {onMount} from 'svelte';
  import {api} from '$lib/api';
  import {encryption} from '$lib/crypto';
  import {offlineAvailable} from '$lib/encryption/offline';
  import {mailClient} from '$lib/encryption/mail-client';
  import {assertSession} from '$lib/encryption/key-store';
  import type {MailMessage,PendingOutgoing,PendingNotice} from '$lib/encryption/types';
  import PendingMailbox from './PendingMailbox.svelte';
  import ConversationInbox from './ConversationInbox.svelte';
  import KeyBackup from './KeyBackup.svelte';
 import SectionNav from './SectionNav.svelte';
  export let address:string;
  export let initialRecipient="";
  export let initialMessage="";
  export let initialDeferred=false;
  export let defaultSection:string='conversations';
  let list:MailMessage[]=[], contacts:any[]=[], outgoing:PendingOutgoing[]=[], incoming:PendingNotice[]=[], blocks:string[]=[];
  const sections=[{id:'conversations',label:'Conversations'},{id:'messages',label:'Messages (inbox & sent)'},{id:'compose',label:'New message'},{id:'contacts',label:'Address book'},{id:'pending',label:'Pending delivery'},{id:'security',label:'Security & backup'}];
 let active:string=initialRecipient? 'compose' : defaultSection;
 let sent=false,recipient=initialRecipient,message=initialMessage,alias='',filter='',error='',status='',selected:number[]=[],usage:any=null, busy=false,allowDeferred=initialDeferred,allowOffline=false;
  const offlineEnabled=offlineAvailable();
  async function run(fn:()=>Promise<any>){if(busy)return;busy=true;error='';status='';try{assertSession(address);await fn()}catch(e){error=String(e)}finally{busy=false}}
  async function load(){assertSession(address);const [l,c,u,o,i,b]=await Promise.all([active==='messages'?api.request<MailMessage[]>('/messages?sent='+sent):Promise.resolve([] as MailMessage[]),api.request('/contacts'),api.request('/me'),mailClient.outgoing(),mailClient.incoming(),mailClient.blocks()]);assertSession(address);list=l;contacts=c;usage=u.usage;outgoing=o;incoming=i;blocks=b;selected=[]}
  async function send(){const result=await mailClient.send(address,recipient,message,allowDeferred,allowOffline);message='';if(result.status!=='pending')sent=true;active=result.status==='pending'?'pending':'messages';await load();status=result.status==='pending'?(allowOffline?'Experimental offline message queued. Recipient can claim it without your return.':'Message queued. Return to this inbox to deliver after the recipient activates encryption.'):'Encrypted message delivered.'}
  async function refresh(){await encryption.identity(address);await load();let count=0,failed=0;for(const m of outgoing.filter(m=>m.ready)){try{assertSession(address);await mailClient.release(address,m);count++}catch{failed++}}await load();status=`Encryption active. ${count} queued messages delivered.${failed?` ${failed} remain queued; check mailbox capacity or retry.`:''}`}
  onMount(()=>{void run(load)});
  function release(m:PendingOutgoing){void run(async()=>{await mailClient.release(address,m);await load();status='Queued message delivered.'})}
  function claim(id:string){void run(async()=>{await mailClient.claim(id);sent=false;active='messages';await load();status='Message claimed. Choose Decrypt to authenticate to both release authorities.'})}
  function cancel(id:string){void run(async()=>{if(!confirm('Remove this pending message?'))return;await mailClient.cancel(id);await load()})}
  function block(other:string){void run(async()=>{if(!confirm('Block this wallet and remove its pending messages?'))return;await mailClient.block(other);await load()})}
</script>
<div class="metric-grid mail-metrics">{#if usage}<article class="metric-card"><small>Sent today</small><strong>{usage.daily}</strong></article><article class="metric-card"><small>Sent this month</small><strong>{usage.monthly}</strong></article><article class="metric-card"><small>Storage used</small><strong>{(usage.storage/1048576).toFixed(3)} MiB</strong><small>{usage.pending_storage??0} bytes reserved</small></article>{/if}</div>
<div class="workspace"><aside class="workspace-aside"><p class="eyebrow">PRIVATE / WALLET</p><SectionNav items={sections} {active} select={id=>{active=id;if(id==='messages')void run(load)}} label="Mailbox sections" disabled={busy}/><p class="muted">Your private key stays on your device.</p></aside><div class="workspace-content" aria-busy={busy}><div class="workspace-toolbar"><button disabled={busy} onclick={()=>run(refresh)}>Activate encryption / Deliver queued</button><button class="secondary" disabled={busy} onclick={()=>run(load)}>Refresh inbox</button></div>
{#if status}<p role="status">{status}</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
{#if active==='conversations'}<ConversationInbox {address} compose={other=>{recipient=other;active='compose'}}/>{/if}
<div hidden={active!=='compose'}><section class="panel"><h2>New message</h2><label>Recipient wallet<input placeholder="0x…" bind:value={recipient}/></label><label>Plain text<textarea bind:value={message} maxlength="4096"/></label>
  <label class="row"><input style="width:auto" type="checkbox" checked={allowDeferred} onchange={e=>{allowDeferred=e.currentTarget.checked;if(allowDeferred)allowOffline=false}}/> Allow deferred delivery when the recipient has no encryption key</label>
  {#if allowDeferred}<p class="muted">If no key exists, this message is encrypted for your device only. It will require your return after the recipient activates encryption. There is no automatic offline unlock.</p>{/if}
  {#if offlineEnabled}<label class="row"><input style="width:auto" type="checkbox" checked={allowOffline} onchange={e=>{allowOffline=e.currentTarget.checked;if(allowOffline)allowDeferred=false}}/> Experimental offline delivery (two independent release authorities)</label><p class="muted">If no recipient key exists, both authorities must cooperate to unlock the message. Together they could recover it. This is not pure end-to-end encryption. No automatic fallback if the service fails.</p>{/if}
  <p class="muted">{new TextEncoder().encode(message).length} / 4096 UTF-8 bytes</p><button disabled={busy||!/^0x[0-9a-fA-F]{40}$/.test(recipient.trim())||!message.trim()||new TextEncoder().encode(message).length>4096} onclick={()=>run(send)}>Encrypt & send</button></section></div>
  <div hidden={active!=='contacts'}><section class="panel"><h2>Address book</h2><label>Wallet address<input bind:value={recipient} placeholder="0x…"/></label><label>Alias<input bind:value={alias}/></label><button disabled={busy} onclick={()=>run(async()=>{await api.request('/contacts','POST',{wallet:recipient,alias});await load()})}>Save recipient</button>{#each contacts as c}<p class="row"><button class="secondary" onclick={()=>{recipient=c.wallet;active='compose'}}>{c.alias}</button><button class="secondary" disabled={busy} onclick={()=>run(async()=>{await api.request('/contacts/'+c.id,'DELETE');await load()})}>Delete</button></p>{/each}</section></div>
<div hidden={active!=='pending'}><PendingMailbox sent={outgoing} received={incoming} {busy} {release} {cancel} {block} {claim}/></div>
<div hidden={active!=='messages'}><section class="panel"><div class="row"><button class="secondary" aria-pressed={!sent} disabled={busy} onclick={()=>run(async()=>{sent=false;await load()})}>Inbox</button><button class="secondary" aria-pressed={sent} disabled={busy} onclick={()=>run(async()=>{sent=true;await load()})}>Sent</button><button disabled={busy||!selected.length} onclick={()=>run(async()=>{if(!confirm('Permanently remove your copies of the selected messages?'))return;await api.request('/messages/delete','POST',{ids:selected});await load()})}>Delete selected</button></div>
  <label>Filter by wallet<input bind:value={filter}/></label>
  {#each list.filter(m=>(sent?m.recipient:m.sender).includes(filter.toLowerCase())) as m (m.id)}
    <article class="panel"><div class="row"><input aria-label="Select message" style="width:auto" type="checkbox" checked={selected.includes(m.id)} onchange={()=>selected=selected.includes(m.id)?selected.filter(i=>i!==m.id):[...selected,m.id]}/><span>{sent?m.recipient:m.sender}</span><button class="secondary" disabled={busy} onclick={()=>run(async()=>{m.plain=await encryption.decrypt(address,m);list=[...list];if(!sent)await api.request('/mail/read/'+m.id,'POST')})}>Decrypt</button>{#if !sent}<button class="secondary" disabled={busy} onclick={()=>block(m.sender)}>Block sender</button>{/if}</div><p style="white-space:pre-wrap;overflow-wrap:anywhere">{m.plain??(JSON.parse(m.envelope).v===3?'Experimental offline encrypted message · two authorities required for recipient':'Encrypted message')}</p><small>{new Date(m.created*1000).toLocaleString()}</small></article>
  {:else}<p class="muted">No messages.</p>{/each}
</section></div>
<div hidden={active!=='security'}><details class="panel"><summary>Blocked wallets ({blocks.length})</summary>{#each blocks as b}<div class="row"><span>{b}</span><button disabled={busy} class="secondary" onclick={()=>run(async()=>{await mailClient.unblock(b);await load()})}>Unblock</button></div>{/each}</details>
<KeyBackup {address}/></div></div></div>
