import test from 'node:test';
import assert from 'node:assert/strict';
import {guide,language,guideStep} from '../src/lib/experience/guide.ts';
import {activityGroups} from '../src/lib/experience/activity.ts';
test('locale fallback and guide boundaries',()=>{assert.equal(language('it'),'it');assert.equal(language('fr'),'en');assert.equal(guideStep(-1),0);assert.equal(guideStep(4),3);assert.equal(guideStep(NaN),0)});
test('guide is complete in both languages',()=>{for(const locale of ['en','it']){assert.equal(guide[locale].steps.length,4);assert.equal(guide[locale].faq.length,7);assert.ok(guide[locale].steps.every(s=>s.title&&s.body&&s.note))}});
test('activity grouping preserves zeros and labels inbox count',()=>{const groups=activityGroups({as_of:0,inbox:0,pending_incoming:2,ready_outgoing:3,active_reservations:4,paid_orders:5,payment_review:6,payment_pending:7,ai_active:8,ai_uncertain:9,artwork_review:10,credits:11});assert.deepEqual(groups.map(g=>g.href),['/inbox','/wall','/studio']);assert.equal(groups[0].rows[0].value,0);assert.match(groups[0].rows[0].label,/not unread/);assert.equal(groups[2].rows[0].value,11)});
