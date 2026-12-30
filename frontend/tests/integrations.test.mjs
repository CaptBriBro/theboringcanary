import test from 'node:test';import assert from 'node:assert/strict';
import {recipientFrom} from '../src/lib/integrations/recipient.ts';
test('normalizes public wallet, never uses arbitrary URL',()=>{assert.deepEqual(recipientFrom('0x'+'AB'.repeat(20)),{recipient:'0x'+'ab'.repeat(20),invalid:false});});
test('empty inbox distinct from invalid supplied recipient',()=>{assert.deepEqual(recipientFrom(null),{recipient:'',invalid:false});for(const value of ['', '0x'+'0'.repeat(40),'https://evil.example','0x'+'1'.repeat(40)+'&message=hello'])assert.deepEqual(recipientFrom(value),{recipient:'',invalid:true});});

import {resolveMessenger} from '../src/lib/integrations/connect.ts';
const connectId='a'.repeat(32),connectWallet='0x'+'22'.repeat(20);
test('registered target is returned only by resolver',async()=>{
 let seen;const r=await resolveMessenger(new URLSearchParams('integration='+connectId),async id=>{seen=id;return {recipient:connectWallet,domain:'example.com',label:'Studio'}});
 assert.equal(seen,connectId);assert.deepEqual(r,{recipient:connectWallet,invalid:false,partner:{domain:'example.com',label:'Studio'}});
});
test('ambiguous and malformed integration links fail without lookup',async()=>{
 for(const query of ['integration='+connectId+'&to='+connectWallet,'integration='+connectId+'&integration='+connectId,'integration=https://evil.example','integration=']){
  const r=await resolveMessenger(new URLSearchParams(query),async()=>{throw Error('unexpected lookup')});assert.equal(r.invalid,true);assert.equal(r.recipient,'');
 }
});
test('disabled, malformed and unavailable partner never fall back to inbox',async()=>{
 for(const lookup of [async()=>{throw Error('404')},async()=>null,async()=>({recipient:'https://evil.example',domain:'example.com',label:'Studio'})]){
  const r=await resolveMessenger(new URLSearchParams('integration='+connectId),lookup);assert.equal(r.invalid,true);assert.equal(r.recipient,'');
 }
});
