/** Experimental 2-of-2 sealed shares; browser-only, not a pure E2EE mode. */
const utf8=new TextEncoder();
const ab=(v:Uint8Array)=>new Uint8Array(v).buffer;
const hex=(v:Uint8Array)=>Array.from(v,x=>x.toString(16).padStart(2,'0')).join('');
export const b64Offline=(v:Uint8Array)=>btoa(String.fromCharCode(...v));
function raw(v:string,min:number,max:number){if(typeof v!=='string'||v.length>4*Math.ceil(max/3))throw Error('Invalid base64 length');const r=Uint8Array.from(atob(v),x=>x.charCodeAt(0));if(r.length<min||r.length>max||b64Offline(r)!==v)throw Error('Invalid base64');return r}
const digest=async(v:Uint8Array)=>hex(new Uint8Array(await crypto.subtle.digest('SHA-256',ab(v))));
export type Authority={url:string,spki:string};
export type Share={kid:string,box:string};
export type OfflineCipher={id:string,iv:string,ciphertext:string,shares:Share[]};
export type ReleaseRequest={id:string,sender:string,recipient:string,kid:string,box:string,reply_key:string,expires:number,signature:string};
function context(id:string,sender:string,recipient:string){if(!/^[a-f0-9]{32}$/.test(id)||![sender,recipient].every(a=>/^0x[0-9a-f]{40}$/.test(a)&&!/^0x0{40}$/.test(a))||sender===recipient)throw Error('Invalid message context');return `canary-offline-v1\n${id}\n${sender}\n${recipient}`}
const xor=(a:Uint8Array,b:Uint8Array)=>{if(a.length!==32||b.length!==32)throw Error('Invalid share');return Uint8Array.from(a,(v,i)=>v^b[i])};
const rsaAlgorithm={name:'RSA-OAEP',hash:'SHA-256'};
async function keyFor(a:Authority){const der=raw(a.spki,250,650);const key=await crypto.subtle.importKey('spki',ab(der),rsaAlgorithm,false,['encrypt']);const alg=key.algorithm as RsaHashedKeyAlgorithm;if(alg.modulusLength!==3072||hex(alg.publicExponent)!=='010001')throw Error('Invalid authority key');return {key,kid:await digest(der),url:a.url}}
async function keys(authorities:Authority[]){if(authorities.length!==2||authorities[0].url===authorities[1].url)throw Error('Two separate authorities required');const k=await Promise.all(authorities.map(keyFor));if(k[0].kid===k[1].kid)throw Error('Distinct authority keys required');return k}
export async function sealOffline(authorities:Authority[],sender:string,recipient:string,data:Uint8Array):Promise<OfflineCipher>{
  if(data.length<1||data.length>4360)throw Error('Invalid payload size');
  const nodes=await keys(authorities), id=hex(crypto.getRandomValues(new Uint8Array(16))), ctx=context(id,sender,recipient), iv=crypto.getRandomValues(new Uint8Array(12));
  const secret=crypto.getRandomValues(new Uint8Array(32)), first=crypto.getRandomValues(new Uint8Array(32)), second=xor(secret,first);
  try {
    const aes=await crypto.subtle.importKey('raw',ab(secret),'AES-GCM',false,['encrypt']);
    const ciphertext=b64Offline(new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv:ab(iv),additionalData:ab(utf8.encode(ctx))},aes,ab(data))));
    const shares=await Promise.all(nodes.map(async(n,i)=>({kid:n.kid,box:b64Offline(new Uint8Array(await crypto.subtle.encrypt({name:'RSA-OAEP',label:ab(utf8.encode(ctx+'\n'+n.kid))},n.key,ab(i?second:first))))})));
    return {id,iv:b64Offline(iv),ciphertext,shares};
  }finally{secret.fill(0);first.fill(0);second.fill(0)}
}
export async function openOffline(authorities:Authority[],sender:string,recipient:string,cipher:OfflineCipher,sign:(s:string)=>Promise<string>,release:(url:string,r:ReleaseRequest)=>Promise<string>):Promise<Uint8Array>{
  const nodes=await keys(authorities),ctx=context(cipher.id,sender,recipient),iv=raw(cipher.iv,12,12),ct=raw(cipher.ciphertext,17,4376);
  if(cipher.shares.length!==2||new Set(cipher.shares.map(s=>s.kid)).size!==2||!nodes.every(n=>cipher.shares.some(s=>s.kid===n.kid)))throw Error('Unknown release authorities; restore the original configuration');
  const reply=await crypto.subtle.generateKey({name:'RSA-OAEP',modulusLength:3072,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},false,['encrypt','decrypt']);
  const replyDer=new Uint8Array(await crypto.subtle.exportKey('spki',reply.publicKey)), reply_key=b64Offline(replyDer), replyHash=await digest(replyDer);
  const shares:Uint8Array[]=[];
  try{
    // Sequential wallet prompts. Each statement is bound to the exact capsule and ephemeral reply key.
    for(const n of nodes){const capsule=cipher.shares.find(s=>s.kid===n.kid)!;const capsuleHash=await digest(raw(capsule.box,384,384));const expires=Math.floor(Date.now()/1000)+110;
      const statement=`theboringcanary experimental offline mail share release v1\n${ctx}\n${n.kid}\nCapsule SHA256: ${capsuleHash}\nReply key SHA256: ${replyHash}\nExpires: ${expires}`;
      const signature=await sign(statement);
      const wrapped=await release(n.url,{id:cipher.id,sender,recipient,kid:n.kid,box:capsule.box,reply_key,expires,signature});
      shares.push(new Uint8Array(await crypto.subtle.decrypt({name:'RSA-OAEP',label:ab(utf8.encode(ctx+'\n'+n.kid+'\nreply'))},reply.privateKey,ab(raw(wrapped,384,384)))));
    }
    const secret=xor(shares[0],shares[1]);try{const aes=await crypto.subtle.importKey('raw',ab(secret),'AES-GCM',false,['decrypt']);return new Uint8Array(await crypto.subtle.decrypt({name:'AES-GCM',iv:ab(iv),additionalData:ab(utf8.encode(ctx))},aes,ab(ct)))}finally{secret.fill(0)}
  }finally{shares.forEach(s=>s.fill(0))}
}

export async function senderStatement(sender:string,recipient:string,senderBox:string,off:OfflineCipher){
  const ctx=context(off.id,sender,recipient),shares=[...off.shares].sort((a,b)=>a.kid<b.kid?-1:a.kid>b.kid?1:0);
  const manifest=[ctx,senderBox,off.iv,off.ciphertext,...shares.flatMap(s=>[s.kid,s.box])].join('\n');
  return `theboringcanary experimental offline mail send v1\n${ctx}\nEnvelope SHA256: ${await digest(utf8.encode(manifest))}`;
}
