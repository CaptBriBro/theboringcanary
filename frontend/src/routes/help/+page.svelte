<script lang="ts">
 import {page} from '$app/stores'; import {guide,language,type Language} from '$lib/experience/guide';
 let lang:Language='en'; let copy:(typeof guide)[Language]=guide.en;
 $: lang=language($page.url.searchParams.get('lang')); $: copy=guide[lang];
</script>
<svelte:head><title>Help & safety | theboringcanary</title><meta name="robots" content="noindex,follow"/></svelte:head>
<section class="launch-hero"><p class="eyebrow">009 / HELP DESK</p><h1>{copy.help}.</h1><p>{lang==='it'?'Risposte per navigare, pagare e comunicare in sicurezza.':'Answers for browsing, paying and messaging safely.'}</p></section>
<div class="row"><a class="cta" href="/start?lang={lang}">{lang==='it'?'Guida iniziale':'Start here'} ↗</a><a class="cta secondary" href="/content-policy">Content policy</a><a href="/help?lang=en">EN</a><a href="/help?lang=it">IT</a></div>
<div class="readable">{#each copy.faq as [question,answer]}<details class="panel"><summary>{question}</summary><p>{answer}</p></details>{/each}</div>
