<script lang="ts">
  import type {GenerationJob} from '$lib/operations/client';
  export let jobs:GenerationJob[]=[];
  export let busy=false;
  export let refresh:()=>void;
  export let cancel:(id:string)=>void;
</script>
<section class="panel">
  <h2>Generation queue</h2><p class="muted">A credit is reserved when a job is queued. You can leave this page and return later.</p>
  <button class="secondary" disabled={busy} onclick={refresh}>Refresh generation status</button>
  {#each jobs as job (job.id)}
    <article class="panel"><strong>{job.status}</strong> · {job.id.slice(0,8)}<p class="muted">{new Date(job.created*1000).toLocaleString()}</p>
      {#if job.status==='queued'}<button class="secondary" disabled={busy} onclick={()=>cancel(job.id)}>Cancel and return credit</button>{/if}
      {#if job.status==='uncertain'}<p>{job.refunded?'Credit returned by administrator.':'Generation could not be confirmed. Contact support; no automatic retry.'}</p>{/if}
    </article>
  {:else}<p>No generation jobs yet.</p>{/each}
</section>
