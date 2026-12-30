<script lang="ts">
 import {onMount} from 'svelte'; import {api,session} from '$lib/api'; import {activityGroups,type ActivitySummary} from '$lib/experience/activity';
 let data:ActivitySummary|null=null, busy=false,error='';
 async function refresh(){if(busy||!$session)return;busy=true;error='';data=null;try{data=await api.request<ActivitySummary>('/me/activity')}catch{error='Activity could not be loaded. Try again.'}finally{busy=false}}
 onMount(()=>{void refresh()});
</script>
<svelte:head><title>My activity | theboringcanary</title><meta name="robots" content="noindex,nofollow"/></svelte:head>
<section class="launch-hero"><p class="eyebrow">010 / MY ACTIVITY</p><h1>Everything in one place.</h1><p>Current wallet activity, not a notification history. No message content is loaded.</p></section>
{#if !$session}<div class="empty-state"><h2>Connect your wallet.</h2><p>Use the header to sign in or read the <a href="/start">getting started guide</a>.</p></div>{:else}<div class="row"><button onclick={refresh} disabled={busy}>{busy?'Refreshing…':'Refresh activity'}</button>{#if data}<small>Updated {new Date(data.as_of*1000).toLocaleString()}</small>{/if}</div>{#if error}<p role="alert">{error}</p>{/if}{#if data}<div class="grid">{#each activityGroups(data) as group}<section class="panel activity-card"><h2>{group.title}</h2><dl>{#each group.rows as item}<div><dt>{item.label}</dt><dd>{item.value}</dd></div>{/each}</dl><a class="cta secondary" href={group.href}>Open workspace ↗</a></section>{/each}</div>{:else if busy}<p role="status">Loading your wallet activity…</p>{/if}{/if}
<p class="muted">For existing payments, verify the original transaction instead of sending again. <a href="/help">Help & safety</a>.</p>
