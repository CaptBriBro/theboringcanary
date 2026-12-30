<script lang="ts">
  import {api} from '$lib/api';
  import {operations,type GenerationJob} from '$lib/operations/client';
  let overview:any=null, policy:any=null, jobs:GenerationJob[]=[],payments:any[]=[],events:any[]=[],reason:Record<string,string>={},error='',busy=false,readiness='Not checked';
  const controls=[['maintenance','Pause new activity'],['registrations','Allow new registrations'],['generation','Allow AI generation'],['checkout','Allow new checkout reservations'],['messaging','Allow sending and deferred delivery']];
  async function run(fn:()=>Promise<void>){busy=true;error='';try{await fn()}catch(e){error=String(e)}finally{busy=false}}
  async function load(){overview=await operations.overview();policy={...overview.policy};jobs=await operations.allJobs();payments=await operations.payments();events=await operations.events()}
  async function checkReady(){try{await api.request('/ready');readiness='Ready — database and rate limiter responded'}catch{readiness='Not ready or unreachable'}}
  async function save(){await operations.update(policy);await load()}
  async function refund(id:string){await operations.refund(id,reason[id]||'');await load()}
</script>
<section class="panel">
  <h2>Operations Center</h2><button disabled={busy} onclick={()=>run(load)}>Load operations</button>
  {#if overview && policy}
    <div class="grid"><article class="panel"><small>Estimated AI commitment today (USD)</small><h2>${(overview.estimated_committed_usd_micros/1e6).toFixed(2)}</h2></article><article class="panel"><small>Generation jobs</small><p>{JSON.stringify(overview.generation_counts)}</p></article></div>
    <h3>Service readiness</h3><button class="secondary" disabled={busy} onclick={()=>run(checkReady)}>Check database and rate limiter</button><p role="status">{readiness}</p><h3>Configuration</h3><p>AI: {overview.ai_configured?'Configured':'Not configured'} · Payments: {overview.payments_configured?'Configured':'Disabled'} · RPC: {overview.rpc_configured?'Configured':'Not configured'}</p><p>Storage: {overview.storage_backend} · Redis: {overview.redis_configured?'Configured':'Development fallback'}</p><p class="muted">Configuration is not a live connectivity test.</p>
    <h3>Worker heartbeats</h3>{#each overview.workers as w}<p>{w.name} — {w.status} · last update {w.age_seconds}s ago</p>{:else}<p>No worker heartbeat recorded.</p>{/each}
    <h3>Emergency controls</h3><p class="muted">Pause new activity without disabling login for existing wallets, reads, deletes, admin access or verification of previously sent payments.</p>
    {#each controls as [k,label]}<label><input type="checkbox" bind:checked={policy[k]}/>{label}</label>{/each}
    <div class="grid"><label>Daily estimated budget (USD micros)<input type="number" min="0" step="10000" bind:value={policy.ai_budget_units}/></label><label>Estimated cost per generation (USD micros)<input type="number" min="1" step="10000" bind:value={policy.ai_estimate_units}/></label></div>
    <p class="muted">1 USD = 1,000,000 micros. Estimated budget, not a provider billing cap. Changing the checkout switch cannot override PAYMENTS_ENABLED.</p><button disabled={busy} onclick={()=>run(save)}>Save operational settings</button>
    <h3>Generation reconciliation</h3>{#each jobs as j (j.id)}<article class="panel"><strong>{j.status} · {j.id.slice(0,8)}</strong><p>{j.owner} · {j.refunded?'Credit returned':'Credit reserved/used'}</p>{#if j.status==='uncertain'&&!j.refunded}<label>Reason for credit adjustment<input maxlength="250" bind:value={reason[j.id]}/></label><button disabled={busy||(reason[j.id]||'').trim().length<8} onclick={()=>run(()=>refund(j.id))}>Return one AI credit</button>{/if}</article>{:else}<p>No queue jobs.</p>{/each}
    <h3>Submitted payment watches</h3>{#each payments as p}<article class="panel"><strong>{p.status}</strong><p>{p.order_id} · {p.attempts} attempts</p><p style="overflow-wrap:anywhere">{p.tx_hash}</p></article>{:else}<p>No payment hashes registered.</p>{/each}
    <h3>Operational audit events</h3>{#each events as e}<article class="panel"><strong>{e.action}</strong><p>{new Date(e.created*1000).toLocaleString()} · {e.actor}</p><pre style="white-space:pre-wrap;overflow-wrap:anywhere">{JSON.stringify(e.details,null,2)}</pre></article>{:else}<p>No events.</p>{/each}
  {/if}{#if error}<p role="alert">{error}</p>{/if}
</section>
