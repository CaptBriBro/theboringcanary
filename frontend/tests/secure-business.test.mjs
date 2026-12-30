import {test} from 'node:test';import assert from 'node:assert/strict';
import {canonical,statement,encryptBody,decryptBody,sha} from '../src/lib/secure-business/protocol.ts';
import {createHash} from 'node:crypto';
const meta={id:'a'.repeat(32),workspace:'b'.repeat(32),version:1,sender:'0x'+'1'.repeat(40),peer:'0x'+'2'.repeat(40)};
test('canonical signature interoperable with sorted Python JSON',async()=>{
 const roster={workspace:'a'.repeat(32),owner:'0x'+'1'.repeat(40),version:2,keys:{'0x222':'xyz','0x111':'abc'}};
 const expected='{"keys":{"0x111":"abc","0x222":"xyz"},"owner":"0x'+'1'.repeat(40)+'","version":2,"workspace":"'+'a'.repeat(32)+'"}';
 assert.equal(canonical(roster),expected);assert.equal(await statement('roster',roster),'theboringcanary business mail roster v1\n'+createHash('sha256').update(expected).digest('hex'));
});
test('AES-GCM roundtrip and distinct IVs',async()=>{const key=crypto.getRandomValues(new Uint8Array(32));const m={...meta,wraps:{},ciphertext:'',key_hash:await sha(key)};const a=await encryptBody(key,meta,'Hello 🐤'),b=await encryptBody(key,meta,'Hello 🐤');assert.notDeepEqual(a,b);assert.equal(await decryptBody(key,m,a),'Hello 🐤');});
test('wrong key, context and corrupted ciphertext fail',async()=>{const key=crypto.getRandomValues(new Uint8Array(32)),cipher=await encryptBody(key,meta,'private');const m={...meta,wraps:{},ciphertext:'',key_hash:await sha(key)};await assert.rejects(decryptBody(crypto.getRandomValues(new Uint8Array(32)),m,cipher));await assert.rejects(decryptBody(key,{...m,version:2},cipher));cipher[cipher.length-1]^=1;await assert.rejects(decryptBody(key,m,cipher));});
test('UTF-8 limit and blank messages rejected',async()=>{const key=new Uint8Array(32);await assert.rejects(encryptBody(key,meta,' '));await assert.rejects(encryptBody(key,meta,'🐤'.repeat(1025)));});
