<script lang="ts">export let title:string;export let description:string;export let href='';export let action='';</script>
<section class="empty-state"><span class="eyebrow">THE NEXT STEP / ↗</span><h2>{title}</h2><p>{description}</p>{#if href}<a class="cta" {href}>{action} ↗</a>{/if}</section>
