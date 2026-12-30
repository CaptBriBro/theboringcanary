<script lang="ts">
 export let items:{id:string,label:string}[]; export let active:string; export let select:(id:string)=>void; export let label='Sections'; export let disabled=false;
</script>
<div class="section-nav" role="group" aria-label={label}>{#each items as item,i}<button type="button" class="section-link" aria-pressed={active===item.id} {disabled} onclick={()=>select(item.id)}><span class="nav-index">{String(i+1).padStart(2,'0')}</span>{item.label}</button>{/each}</div>
