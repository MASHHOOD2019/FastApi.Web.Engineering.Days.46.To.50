// Optimistic mutation queue: pure, framework-free core used by the React UI.
// Invariants: at most one in-flight mutation per entity; retries reuse the
// same idempotency key; a permanent failure rolls back to the last confirmed
// value and drops queued mutations that depended on the failed one.
export function createQueue({send, maxRetries=3, sleep=(ms)=>new Promise(r=>setTimeout(r,ms)), baseDelayMs=50}={}){
  if(typeof send!=="function") throw new TypeError("send must be a function");
  if(!Number.isInteger(maxRetries)||maxRetries<0) throw new RangeError("maxRetries must be a non-negative integer");
  const confirmed=new Map(), pending=new Map(), listeners=new Set();
  let seq=0;
  const emit=()=>{const s=snapshot(); for(const fn of listeners) fn(s);};
  function snapshot(){
    const entities={};
    for(const [id,v] of confirmed) entities[id]={confirmed:v,value:v,status:"idle"};
    for(const [id,list] of pending) if(list.length){
      const last=list[list.length-1];
      entities[id]={confirmed:confirmed.get(id),value:last.value,status:last.status,attempts:last.attempts,key:last.key};
    }
    return entities;
  }
  async function drain(id){
    const list=pending.get(id); if(!list||list.running) return; list.running=true;
    while(list.length){
      const m=list[0]; m.status="sending";
      try{
        const result=await send({id,value:m.value,key:m.key,attempt:m.attempts});
        confirmed.set(id, result===undefined?m.value:result); list.shift(); emit(); m.settle?.(true,confirmed.get(id));
      }catch(err){
        const permanent=err&&err.permanent===true;
        if(permanent||m.attempts>=maxRetries){
          // Rollback: drop this and every later mutation for the entity,
          // because they were computed on top of a value never confirmed.
          pending.delete(id); emit();
          m.settle?.(false,Object.assign(new Error("mutation failed permanently"),{cause:err,rolledBackTo:confirmed.get(id)}));
          for(const rest of list.slice(1)) rest.settle?.(false,new Error("dropped: dependency rolled back"));
          return;
        }
        m.attempts++; m.status="retrying"; emit();
        await sleep(Math.min(baseDelayMs*2**(m.attempts-1),1000));
      }
    }
    list.running=false; pending.delete(id); emit();
  }
  return {
    seed(id,value){confirmed.set(id,value); emit();},
    subscribe(fn){listeners.add(fn); return ()=>listeners.delete(fn);},
    snapshot,
    mutate(id,value){
      if(id===undefined||id===null||id==="") throw new TypeError("entity id is required");
      const key=`mut-${++seq}-${id}`; // stable across retries of this mutation
      return new Promise((resolve,reject)=>{
        const m={value,key,attempts:0,status:"queued",resolve,reject};
        if(!pending.has(id)) pending.set(id,[]);
        pending.get(id).push(m); emit();
        m.settle=(ok,val)=> ok?resolve(val):reject(val);
        drain(id);
      });
    }
  };
}
