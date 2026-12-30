<script lang="ts">
 export let index:string; export let title:string; export let description='';
</script>
<div class="page-heading"><p class="eyebrow">{index}</p><h1>{title}</h1>{#if description}<p class="page-description">{description}</p>{/if}</div>
