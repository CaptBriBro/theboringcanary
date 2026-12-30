<script lang="ts">
 import {page} from '$app/stores';
 import {guide,language,guideStep,type Language} from '$lib/experience/guide';
 let step=0;
 let lang:Language='en'; let copy:(typeof guide)[Language]=guide.en;
 $: lang=language($page.url.searchParams.get('lang'));
 $: copy=guide[lang];
 function move(index:number){step=guideStep(index)}
</script>
<svelte:head><title>Start here | theboringcanary</title><meta name="description" content="A step-by-step guide to wallets, pixel purchases and artwork."/><meta name="robots" content="noindex,follow"/></svelte:head>
<section class="launch-hero"><p class="eyebrow">008 / START HERE</p><h1>{copy.title}</h1><p>{copy.intro}</p></section>
<div class="experience-layout"><nav class="experience-steps" aria-label="Guide steps">{#each copy.steps as item,i}<button type="button" class="section-link" aria-current={step===i?'step':undefined} onclick={()=>move(i)}><span class="nav-index">0{i+1}</span>{item.title}</button>{/each}</nav>
<section class="panel guide-panel" aria-live="polite"><div class="row"><p class="eyebrow">{copy.step} 0{step+1} / 04</p><progress value={step+1} max="4" aria-label="Guide progress"></progress></div><h2>{copy.steps[step].title}</h2><p>{copy.steps[step].body}</p><p class="guide-note">{copy.steps[step].note}</p><div class="row"><button class="secondary" disabled={step===0} onclick={()=>move(step-1)}>{copy.back}</button>{#if step<3}<button onclick={()=>move(step+1)}>{copy.next} →</button>{:else}<a class="cta" href="/wall">{copy.explore} ↗</a><a class="cta secondary" href="/inbox">{copy.inbox}</a>{/if}</div></section></div>
<div class="row"><a href="/help?lang={lang}">{copy.help} →</a><a href="/start?lang=en" hreflang="en">EN</a><a href="/start?lang=it" hreflang="it">IT</a></div>
