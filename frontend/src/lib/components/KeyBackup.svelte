<script lang="ts">
  import {keyBackup} from '$lib/encryption/backup';
  export let address:string;
  let passphrase='', backupFile:File|undefined, busy=false, error='', status='';
  async function run(fn:()=>Promise<void>){if(busy)return;busy=true;error='';status='';try{await fn()}catch(e){error=String(e)}finally{busy=false;passphrase=''}}
  function download(){return run(async()=>{
    const backup=await keyBackup.export(address,passphrase);
    const url=URL.createObjectURL(new Blob([backup],{type:'application/json'}));
    const a=document.createElement('a');a.href=url;a.download=`canary-key-${address}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    status='Encrypted backup exported. Store it separately from your passphrase.';
  })}
  function restore(){return run(async()=>{
    if(!backupFile||backupFile.size>2048)throw Error('Choose a valid backup file');
    await keyBackup.restore(address,passphrase,await backupFile.text());status='Wallet encryption key restored.';
  })}
</script>
<details class="panel"><summary>Encryption key backup</summary>
  <p class="muted">Your private encryption key stays on your device. MetaMask alone cannot recover it. The encrypted backup is a local file, not uploaded to our server.</p>
  <label>Backup passphrase<input type="password" autocomplete="new-password" bind:value={passphrase} minlength="12"/></label>
  <div class="row"><button disabled={busy||passphrase.length<12} onclick={download}>Export encrypted backup</button></div>
  <label>Restore backup<input type="file" accept="application/json,.json" onchange={(e)=>backupFile=e.currentTarget.files?.[0]}/></label>
  <button class="secondary" disabled={busy||!backupFile||passphrase.length<12} onclick={restore}>Restore key</button>
  {#if status}<p role="status">{status}</p>{/if}{#if error}<p role="alert">{error}</p>{/if}
</details>
