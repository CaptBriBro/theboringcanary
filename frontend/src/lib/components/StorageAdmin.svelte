<script lang="ts">
  import {api} from '$lib/api';
  let stats:any=null,users:any[]=[],walletMiB=100,totalMiB=10240,offset=0,busy=false,error='',result='';
  const MiB=1048576;
  async function load(){stats=await api.request('/admin/storage');walletMiB=stats.wallet_bytes/MiB;totalMiB=stats.total_bytes/MiB;users=(await api.request<any[]>(`/admin/storage/users?offset=${offset}&limit=50`)).map(u=>({...u,overrideMiB:u.override==null?undefined:u.override/MiB}))}
  async function run(fn:()=>Promise<void>){busy=true;error='';result='';try{await fn()}catch(e){error=String(e)}finally{busy=false}}
  async function save(){await api.request('/admin/storage','PATCH',{wallet_bytes:Math.round(walletMiB*MiB),total_bytes:Math.round(totalMiB*MiB)});await load()}
  async function override(u:any){await api.request('/admin/storage/users/'+u.wallet,'PATCH',{limit_bytes:u.overrideMiB==null?null:Math.round(u.overrideMiB*MiB)});await load()}
  async function maintenance(action:string){const r=await api.request('/admin/storage/'+action,'POST');await load();result=JSON.stringify(r)}
</script>
<section class="panel">
<h2>Artwork storage</h2><button disabled={busy} onclick={()=>run(load)}>Load storage metrics</button>
{#if stats}<p>Backend: {stats.backend} · Logical usage: {(stats.used_bytes/MiB).toFixed(2)} MiB</p><p class="muted">WebP objects: {(stats.external_bytes/MiB).toFixed(2)} MiB · Legacy base64: {(stats.legacy_bytes/MiB).toFixed(2)} MiB</p>
<div class="grid"><label>Default wallet quota (MiB)<input type="number" min="1" bind:value={walletMiB}/></label><label>Global quota (MiB)<input type="number" min="1" bind:value={totalMiB}/></label></div><button disabled={busy} onclick={()=>run(save)}>Save storage quotas</button>
<h3>Per-wallet usage</h3>{#each users as u (u.wallet)}<article class="panel"><p>{u.wallet}</p><p>{(u.used_bytes/MiB).toFixed(2)} / {(u.limit_bytes/MiB).toFixed(2)} MiB</p><progress value={Math.min(u.used_bytes,u.limit_bytes)} max={u.limit_bytes} aria-label="Wallet storage usage"></progress><label>Override (MiB; empty resets)<input type="number" min="1" bind:value={u.overrideMiB}/></label><button disabled={busy} onclick={()=>run(()=>override(u))}>Save override</button></article>{/each}
<div class="row"><button disabled={busy||offset===0} onclick={()=>run(async()=>{offset=Math.max(0,offset-50);await load()})}>Previous</button><button disabled={busy||users.length<50} onclick={()=>run(async()=>{offset+=50;await load()})}>Next</button></div>
<h3>Maintenance</h3><p class="muted">Migrate up to 20 legacy images per request. Cleanup removes up to 100 unreferenced objects older than the configured grace period. Back up SQL and media together first.</p><div class="row"><button disabled={busy} onclick={()=>run(()=>maintenance('migrate'))}>Migrate legacy images</button><button disabled={busy} onclick={()=>run(()=>maintenance('cleanup'))}>Clean orphan objects</button><button disabled={busy} onclick={()=>run(()=>maintenance('audit'))}>Audit physical storage</button></div>
{/if}{#if error}<p role="alert">{error}</p>{/if}{#if result}<pre>{result}</pre>{/if}
</section>
