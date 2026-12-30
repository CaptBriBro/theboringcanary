<script lang="ts">
 import {api,session} from '$lib/api';import {sessionGuard} from '$lib/session-guard';import {get} from 'svelte/store';
 let confirm=false,busy=false,error='';
 async function revoke(){if(!confirm||busy||!$session)return;busy=true;error='';const token=$session.token;try{await api.request('/auth/logout-all','POST');sessionGuard.invalidate();if(get(session)?.token===token)session.set(null)}catch{error='Revocation not confirmed. Reconnect and try again.'}finally{busy=false;confirm=false}}
</script>
<svelte:head><title>Wallet security | theboringcanary</title><meta name="robots" content="noindex,nofollow"/></svelte:head>
<section class="launch-hero"><p class="eyebrow">CANARY / WALLET SECURITY</p><h1>Your wallet.<br/>Your access.</h1><p>Manage sign-in sessions without sharing your wallet or encryption keys.</p></section>
{#if !$session}<section class="panel"><h2>Connect MetaMask.</h2><p>Use the header to sign in. If you have just revoked your sessions, sign in again when ready.</p></section>{:else}<section class="panel"><p class="eyebrow">SESSION CONTROL</p><h2>Sign out everywhere.</h2><p>Revoke all active session tokens and unused login challenges for this wallet, including this session. This does not revoke blockchain approvals, delete messages or erase encryption keys on other devices.</p><label class="security-confirm"><input type="checkbox" bind:checked={confirm}/> I understand that all sessions will be revoked.</label><div class="row"><button disabled={!confirm||busy} onclick={revoke}>{busy?'Revoking…':'Revoke all wallet sessions ↗'}</button></div>{#if error}<p role="alert">{error}</p>{/if}</section>{/if}
<section class="panel"><h2>Keep your encryption keys safe.</h2><p>Back up your message key using the encrypted export in your inbox. The server cannot restore your local private key.</p><a class="cta secondary" href="/inbox">Open inbox ↗</a></section>

<style>.security-confirm{display:flex;align-items:center;gap:.65rem;margin:1rem 0}.security-confirm input{width:auto;margin:0;flex:none}</style>
