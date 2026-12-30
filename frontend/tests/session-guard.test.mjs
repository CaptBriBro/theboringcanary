import test from 'node:test';import assert from 'node:assert/strict';import {SessionGuard} from '../src/lib/session-guard.ts';
test('current ticket accepted',()=>{const g=new SessionGuard();assert.doesNotThrow(()=>g.assert(g.snapshot()))});
test('account change invalidates old ticket',()=>{const g=new SessionGuard(),t=g.snapshot();g.invalidate();assert.throws(()=>g.assert(t),/Wallet changed/)});
test('switch away and back cannot reuse ticket',()=>{const g=new SessionGuard(),t=g.snapshot();g.invalidate();g.invalidate();assert.throws(()=>g.assert(t));assert.doesNotThrow(()=>g.assert(g.snapshot()))});
