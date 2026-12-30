<script lang="ts">
 import {onMount} from 'svelte';
 import {api} from '$lib/api';
 import {encryption} from '$lib/crypto';
 import {assertSession} from '$lib/encryption/key-store';
 import type {MailMessage} from '$lib/encryption/types';
 export let address:string;
 export let compose:(peer:string)=>void;
 type Thread={peer:string;alias:string|null;latest_id:number;latest_created:number;count:number;unread:number};
 type Entry=MailMessage&{unread:boolean};
 let threads:Thread[]=[], entries:Entry[]=[], peer='', nextOffset:number|null=null, nextBefore:number|null=null;
 let unread=0,busy=false,error='',notificationError=false,alive=true,revision=0;
 let selected:Thread|undefined;
 $: selected=threads.find(t=>t.peer===peer);
 async function run(fn:()=>Promise<void>){if(busy)return;busy=true;error='';try{assertSession(address);await fn()}catch(e){if(alive)error=String(e)}finally{busy=false}}
 async function count(){const seq=++revision;try{const result=await api.request<{unread_messages:number}>('/mail/notifications');assertSession(address);if(alive&&seq===revision){unread=result.unread_messages;notificationError=false}}catch{if(alive&&seq===revision)notificationError=true}}
 async function loadThreads(more=false){const offset=more?nextOffset:0;if(offset===null)return;const d=await api.request<{items:Thread[];next_offset:number|null}>('/mail/conversations?offset='+offset);assertSession(address);if(!alive)return;threads=more?[...threads,...d.items.filter(x=>!threads.some(t=>t.peer===x.peer))]:d.items;nextOffset=d.next_offset;}
 async function loadMessages(target:string,more=false){const cursor=more?nextBefore:null;if(more&&cursor===null)return;const d=await api.request<{items:Entry[];next_before:number|null}>('/mail/conversations/'+encodeURIComponent(target)+(cursor?'?before='+cursor:''));assertSession(address);if(!alive)return;const old=new Map(entries.map(m=>[m.id,m]));const page=d.items.map(m=>({...m,plain:peer===target&&old.get(m.id)?.envelope===m.envelope?old.get(m.id)?.plain:undefined}));entries=more?[...entries,...page.filter(m=>!old.has(m.id))]:page;nextBefore=d.next_before;peer=target;}
 async function refresh(){await loadThreads();if(peer)await loadMessages(peer);await count()}
 async function decrypt(m:Entry){const plain=await encryption.decrypt(address,m);assertSession(address);if(!alive)return;entries=entries.map(e=>e.id===m.id?{...e,plain}:e);if(m.unread){await api.request('/mail/read/'+m.id,'POST');assertSession(address);if(!alive)return;entries=entries.map(e=>e.id===m.id?{...e,unread:false}:e);threads=threads.map(t=>t.peer===peer?{...t,unread:Math.max(0,t.unread-1)}:t);await count()}}
 async function remove(m:Entry){if(!confirm('Permanently remove your copy of this message?'))return;await api.request('/messages/delete','POST',{ids:[m.id]});await refresh()}
 onMount(()=>{void run(refresh);const timer=setInterval(()=>{if(!document.hidden&&!busy)void count()},30000);return()=>{alive=false;clearInterval(timer)}});
</script>
<section class="panel conversation-center" aria-busy={busy}>
 <div class="row conversation-toolbar"><div><p class="eyebrow">CANARY / CONVERSATIONS</p><h2>One wallet. One inbox.</h2><p role="status">{unread} unread message{unread===1?'':'s'}{notificationError?' · Count unavailable; refresh to retry.':''}</p></div><button class="secondary" disabled={busy} onclick={()=>run(refresh)}>Refresh</button></div>
 <p class="muted">Reading status is private to your wallet. Messages stay encrypted until you choose Decrypt. Existing messages start unread.</p>
 {#if error}<p role="alert">{error}</p>{/if}
 <div class="conversation-grid">
  <div class="conversation-list"><h3>Conversations</h3>
   {#each threads as t (t.peer)}<button class="conversation-peer secondary" aria-pressed={peer===t.peer} disabled={busy} onclick={()=>run(()=>loadMessages(t.peer))}><strong>{t.alias||`${t.peer.slice(0,8)}…${t.peer.slice(-6)}`}</strong><small>{t.count} messages · {t.unread} unread</small></button>{:else}<p class="muted">No conversations yet.</p>{/each}
   {#if nextOffset!==null}<button class="secondary" disabled={busy} onclick={()=>run(()=>loadThreads(true))}>More conversations</button>{/if}
  </div>
  <div class="conversation-messages">
   {#if peer}<div class="row"><div><h3>{selected?.alias||'Wallet conversation'}</h3><p class="wallet-address">{peer}</p></div><button disabled={busy} onclick={()=>compose(peer)}>Reply ↗</button></div>
   <p class="muted">Newest delivered messages first.</p>
   {#each entries as m (m.id)}<article class:own={m.sender===address} class="conversation-message"><div class="row"><strong>{m.sender===address?'You':'Received'}{m.unread?' · Unread':''}</strong><small>{new Date(m.created*1000).toLocaleString()}</small></div><p class="conversation-text">{m.plain??'Encrypted message'}</p><div class="row"><button class="secondary" disabled={busy} onclick={()=>run(()=>decrypt(m))}>{m.plain===undefined?'Decrypt':m.unread?'Retry mark as read':'Decrypt again'}</button><button class="secondary" disabled={busy} onclick={()=>run(()=>remove(m))}>Delete my copy</button></div></article>{:else}<p class="muted">No visible messages in this conversation.</p>{/each}
   {#if nextBefore!==null}<button class="secondary" disabled={busy} onclick={()=>run(()=>loadMessages(peer,true))}>Load older messages</button>{/if}
   {:else}<p class="muted">Select a conversation to view encrypted messages.</p>{/if}
  </div>
 </div>
</section>
<style>
 .conversation-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,2fr);gap:1rem}.conversation-list,.conversation-messages{min-width:0}.conversation-list{border-right:1px solid #111;padding-right:1rem}.conversation-peer{display:block;width:100%;text-align:left;margin-bottom:.5rem;overflow-wrap:anywhere}.conversation-peer small{display:block}.conversation-peer[aria-pressed=true]{background:#ffe000;color:#111}.conversation-message{border:1px solid #111;padding:.8rem;margin:.75rem 0;background:#fff}.conversation-message.own{background:#fff8ba}.conversation-text{white-space:pre-wrap;overflow-wrap:anywhere}.conversation-toolbar{justify-content:space-between}.conversation-center .wallet-address{overflow-wrap:anywhere}.conversation-message small{white-space:normal}@media(max-width:740px){.conversation-grid{grid-template-columns:1fr}.conversation-list{border-right:0;border-bottom:1px solid #111;padding:0 0 1rem}}
</style>
