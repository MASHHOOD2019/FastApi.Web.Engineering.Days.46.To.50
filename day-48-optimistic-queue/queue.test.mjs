import {test} from "node:test"; import assert from "node:assert/strict";
import {createQueue} from "./queue.mjs";
const noSleep=async()=>{};
test("optimistic value shows before confirmation, then settles",async()=>{
  let release; const q=createQueue({sleep:noSleep,send:()=>new Promise(r=>release=r)});
  q.seed("a",1); const p=q.mutate("a",2);
  assert.equal(q.snapshot().a.value,2); assert.equal(q.snapshot().a.confirmed,1);
  release(2); assert.equal(await p,2); assert.equal(q.snapshot().a.status,"idle");
});
test("transient failures retry with the same idempotency key",async()=>{
  const keys=[]; let n=0;
  const q=createQueue({sleep:noSleep,send:async({key})=>{keys.push(key); if(++n<3) throw new Error("503"); return 9;}});
  q.seed("a",1); assert.equal(await q.mutate("a",9),9);
  assert.equal(keys.length,3); assert.ok(keys.every(k=>k===keys[0]));
});
test("permanent failure rolls back and drops dependents",async()=>{
  const q=createQueue({sleep:noSleep,send:async()=>{const e=new Error("422"); e.permanent=true; throw e;}});
  q.seed("a",1);
  const p1=q.mutate("a",2), p2=q.mutate("a",3);
  await assert.rejects(p1,/permanently/); await assert.rejects(p2,/rolled back/);
  assert.deepEqual(q.snapshot().a,{confirmed:1,value:1,status:"idle"});
});
test("mutations for one entity are serialised in order",async()=>{
  const order=[]; const q=createQueue({sleep:noSleep,send:async({value})=>{await new Promise(r=>setTimeout(r,5)); order.push(value); return value;}});
  q.seed("a",0); await Promise.all([q.mutate("a",1),q.mutate("a",2),q.mutate("a",3)]);
  assert.deepEqual(order,[1,2,3]); assert.equal(q.snapshot().a.confirmed,3);
});
test("validation rejects bad construction and empty ids",()=>{
  assert.throws(()=>createQueue({}),TypeError);
  assert.throws(()=>createQueue({send:async()=>{},maxRetries:-1}),RangeError);
  const q=createQueue({send:async()=>{}}); assert.throws(()=>q.mutate("",1),TypeError);
});
test("retry budget exhaustion rolls back",async()=>{
  let calls=0; const q=createQueue({sleep:noSleep,maxRetries:2,send:async()=>{calls++; throw new Error("down");}});
  q.seed("a",5); await assert.rejects(q.mutate("a",6),/permanently/);
  assert.equal(calls,3); assert.equal(q.snapshot().a.value,5);
});
