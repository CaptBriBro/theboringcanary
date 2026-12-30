import test from 'node:test';import assert from 'node:assert/strict';
import {micros,reportQuery,partialContribution} from '../src/lib/finance/format.ts';
test('atomic values retain all digits',()=>{assert.equal(micros('9007199254740993'),'9007199254.740993');assert.equal(micros('10000003'),'10.000003')});
test('missing and negative values',()=>{assert.equal(micros(null),'Unavailable');assert.equal(micros('-1'),'-0.000001');assert.throws(()=>micros('1e6'))});
test('query arguments encoded',()=>{assert.equal(reportQuery('2026-01-01','2026-01-31'),'start=2026-01-01&end=2026-01-31');assert.equal(new URLSearchParams(reportQuery('x&end=fake','y')).get('start'),'x&end=fake')});

test('partial contribution requires explicit hypothetical rate',()=>{assert.equal(partialContribution('10000003','100000','1.00'),'9900003');assert.equal(partialContribution('10000000','100000','0.95'),'9400000');assert.equal(partialContribution('10000000','100000',''),null);assert.equal(partialContribution('10000000','100000','0'),null)});
