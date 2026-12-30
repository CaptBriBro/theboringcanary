import {test} from 'node:test';
import assert from 'node:assert/strict';
import {payload,readPayload,canonicalAddress,b64,bytes} from '../src/lib/encryption/codec.ts';
const A='0x'+'11'.repeat(20), B='0x'+'22'.repeat(20), C='0x'+'33'.repeat(20);
test('UTF-8 text roundtrip and address binding',()=>{
  const text='Hello 🐤\n"quoted"'; const data=payload(A,B,text);
  assert.equal(readPayload(A,B,data),text);
  assert.throws(()=>readPayload(A,C,data)); assert.throws(()=>readPayload(B,A,data));
});
test('byte limits, including emoji and non-ASCII',()=>{
  assert.equal(readPayload(A,B,payload(A,B,'🐤'.repeat(1024))),'🐤'.repeat(1024));
  assert.throws(()=>payload(A,B,'🐤'.repeat(1025)));assert.throws(()=>payload(A,B,'  '));
});
test('canonical wallet and binary base64',()=>{
  assert.equal(canonicalAddress('0x'+'AB'.repeat(20)),'0x'+'ab'.repeat(20));
  assert.throws(()=>canonicalAddress('0x'+'00'.repeat(20))); assert.throws(()=>canonicalAddress('not a wallet'));
  const binary=Uint8Array.from([0,255,1,100]);assert.deepEqual(bytes(b64(binary)),binary);
});
