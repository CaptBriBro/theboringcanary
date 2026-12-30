import {test} from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {sealOffline,openOffline,senderStatement} from '../src/lib/encryption/offline-crypto.ts';
const backend=fileURLToPath(new URL('../../backend/',import.meta.url));
const A='0x'+'11'.repeat(20), B='0x'+'22'.repeat(20), C='0x'+'33'.repeat(20);
const pair=()=>generateKeyPairSync('rsa',{modulusLength:3072,publicExponent:65537,publicKeyEncoding:{type:'spki',format:'der'},privateKeyEncoding:{type:'pkcs8',format:'pem'}});
const pairs=[pair(),pair()];
const authorities=pairs.map((p,i)=>({url:'https://authority-'+i+'.example',spki:p.publicKey.toString('base64')}));
// Actual Python cryptographic authority with injected signature verifier. No real EVM signature in this test.
const driver=`import sys,json,time
from cryptography.hazmat.primitives import serialization
from app.offline_mail.protocol import ReleaseAuthority
p=json.load(sys.stdin)
a=ReleaseAuthority(serialization.load_pem_private_key(p['key'].encode(),password=None),lambda w,m,s:w==p['wallet'] and m==p['signed'] and s=='0x'+'11'*65,time.time)
print(json.dumps({'box':a.release(**p['request'])}))`;
function callbacks(wallet=B){let signed='';return [async text=>{signed=text;return '0x'+'11'.repeat(65)},async(url,request)=>{const index=authorities.findIndex(n=>n.url===url);const p=spawnSync(process.env.PYTHON||'python3',['-c',driver],{cwd:backend,input:JSON.stringify({key:pairs[index].privateKey,wallet,signed,request}),encoding:'utf8'});if(p.status!==0)throw Error('Authority refused');return JSON.parse(p.stdout).box}]}
const text=new TextEncoder().encode('Hello 🐤 — private offline delivery');
test('browser WebCrypto to Python authority round-trip, without sender secret or device',async()=>{const cipher=await sealOffline(authorities,A,B,text);const result=await openOffline(authorities,A,B,JSON.parse(JSON.stringify(cipher)),...callbacks());assert.deepEqual(result,text)});
test('incorrect wallet and altered recipient cannot unlock a capsule',async()=>{const cipher=await sealOffline(authorities,A,B,text);await assert.rejects(openOffline(authorities,A,B,cipher,...callbacks(C)));await assert.rejects(openOffline(authorities,A,C,cipher,...callbacks(C)))});
test('one missing authority, duplicate keys and ciphertext tampering fail closed',async()=>{const cipher=await sealOffline(authorities,A,B,text);const [sign,release]=callbacks();await assert.rejects(openOffline(authorities,A,B,cipher,sign,async(url,r)=>{if(url===authorities[1].url)throw Error('Unavailable');return release(url,r)}));await assert.rejects(sealOffline([authorities[0],{...authorities[0],url:authorities[1].url}],A,B,text));const tampered=structuredClone(cipher);const bytes=Buffer.from(tampered.ciphertext,'base64');bytes[0]^=1;tampered.ciphertext=bytes.toString('base64');await assert.rejects(openOffline(authorities,A,B,tampered,...callbacks()))});

test('sender signature commitment is identical in Python and WebCrypto',async()=>{const cipher=await sealOffline(authorities,A,B,text),senderBox=Buffer.alloc(100,9).toString('base64');const expected=await senderStatement(A,B,senderBox,cipher);const p=spawnSync(process.env.PYTHON||'python3',['-c',`import sys,json
from app.offline_mail.protocol import sender_statement
p=json.load(sys.stdin);print(sender_statement(p['sender'],p['recipient'],p['envelope']))`],{cwd:backend,input:JSON.stringify({sender:A,recipient:B,envelope:{sender:senderBox,offline:cipher}}),encoding:'utf8'});assert.equal(p.status,0);assert.equal(p.stdout.trim(),expected);assert.notEqual(await senderStatement(A,C,senderBox,cipher),expected)});
