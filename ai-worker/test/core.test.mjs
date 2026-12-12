import test from "node:test";
import assert from "node:assert/strict";
import {handle,quotaNext,configuredLimit,parseItems,validModel} from "../src/core.mjs";
const origin="https://iii340473.github.io";
const userA="user-a-test-key-00000001",userB="user-b-test-key-00000002";
let calls=0,reservations=0;
const env={OPENAI_API_KEY:"NEVER-USE-OWNER-OPENAI",GEMINI_API_KEY:"NEVER-USE-OWNER-GEMINI",PICK_ACCESS_TOKEN:"NEVER-USE-OWNER-TOKEN",QUOTA:{idFromName:n=>n,get:()=>({fetch:async()=>{reservations++;return Response.json({ok:true})}})}};
const req=(provider="openai",key=userA,opts={})=>new Request("https://worker.invalid/"+provider+"/generate",{method:"POST",headers:{"Content-Type":"application/json",Origin:origin,...(key?{Authorization:"Bearer "+key}:{})},body:JSON.stringify({prompt:"建立台灣偶像劇主題",model:provider==="openai"?"gpt-4.1-mini":"gemini-2.5-flash"}),...opts});
const mock=async (url,options)=>{
 calls++;const b=JSON.parse(options.body);
 if(url.includes("openai.com")){
  assert.equal(options.headers.Authorization,"Bearer "+userA);
  assert.equal(b.response_format.json_schema.strict,true);
  return Response.json({choices:[{finish_reason:"stop",message:{content:JSON.stringify({items:["R:主題建議","T:台灣偶像劇","O:惡作劇之吻"]})}}]});
 }
 assert.equal(options.headers["x-goog-api-key"],userB);
 assert.equal(b.generationConfig.responseMimeType,"application/json");
 return Response.json({candidates:[{finishReason:"STOP",content:{parts:[{text:"not output",thought:true},{text:JSON.stringify({items:["測試成功"]})}]}}]});
};
test("both providers forward exclusively each user's key; no owner credentials",async()=>{
 const a=await handle(req(),env,mock);assert.equal(a.status,200);assert.deepEqual((await a.json()).items,["R:主題建議","T:台灣偶像劇","O:惡作劇之吻"]);
 const g=await handle(req("gemini",userB),env,mock);assert.equal(g.status,200);assert.deepEqual((await g.json()).items,["測試成功"]);
});
test("missing and invalid personal key, wrong origin, wrong path, bad model and oversized prompt never call upstream",async()=>{
 const count=calls,spent=reservations;
 assert.equal((await handle(req("openai",""),env,mock)).status,401);
 assert.equal((await handle(req("openai","short"),env,mock)).status,401);
 assert.equal((await handle(req("openai",userA,{headers:{"Content-Type":"application/json",Authorization:"Bearer "+userA}}),env,mock)).status,403);
 assert.equal((await handle(req("openai",userA,{headers:{Origin:"https://evil.invalid",Authorization:"Bearer "+userA}}),env,mock)).status,403);
 assert.equal((await handle(req("other"),env,mock)).status,404);
 assert.equal((await handle(req("openai",userA,{body:JSON.stringify({prompt:"x".repeat(16001),model:"gpt-4.1-mini"})}),env,mock)).status,413);
 assert.equal((await handle(req("openai",userA,{body:JSON.stringify({prompt:"x",model:"https://evil.invalid"})}),env,mock)).status,400);
 assert.equal(calls,count);assert.equal(reservations,spent);
});
test("provider-specific model listing uses only personal key",async()=>{
 for(const provider of ["openai","gemini"]){
  const r=await handle(new Request("https://worker.invalid/"+provider+"/models",{headers:{Origin:origin,Authorization:"Bearer "+userB}}),env,async(url,o)=>{
   assert.equal(o.method,"GET");
   if(provider==="openai"){assert.equal(o.headers.Authorization,"Bearer "+userB);return Response.json({data:[{id:"gpt-4.1-mini"},{id:"gpt-image-1"}]});}
   assert.equal(o.headers["x-goog-api-key"],userB);return Response.json({models:[{name:"models/gemini-2.5-flash",supportedGenerationMethods:["generateContent"]},{name:"models/gemini-embedding",supportedGenerationMethods:["embedContent"]}]});
  });
  assert.equal(r.status,200);assert.deepEqual((await r.json()).models,[provider==="openai"?"gpt-4.1-mini":"gemini-2.5-flash"]);
 }
});
test("quota deny and fail closed",async()=>{
 const count=calls;
 const limit={...env,QUOTA:{idFromName:x=>x,get:()=>({fetch:async()=>Response.json({ok:false,retryAfter:15})})}};
 const r=await handle(req(),limit,mock);assert.equal(r.status,429);assert.equal(r.headers.get("Retry-After"),"15");
 assert.equal((await handle(req(),{...env,QUOTA:undefined},mock)).status,503);assert.equal(calls,count);
});
test("preflight and BYOK health",async()=>{
 const r=await handle(req("openai",userA,{method:"OPTIONS",headers:{Origin:origin,"Access-Control-Request-Method":"POST"},body:undefined}),env,mock);
 assert.equal(r.status,204);assert.equal(r.headers.get("Access-Control-Allow-Origin"),origin);
 const h=await handle(new Request("https://worker.invalid/health"),env,mock);assert.deepEqual(await h.json(),{ok:true,service:"PICK AI",version:2,mode:"byok"});
});
test("bad key or upstream quota never retries with owner key",async()=>{
 let n=0;
 const r=await handle(req(),env,async(url,o)=>{n++;assert.equal(o.headers.Authorization,"Bearer "+userA);return Response.json({error:"private"}, {status:401});});
 assert.equal(r.status,401);assert.equal(n,1);
 assert.equal((await handle(req(),env,async()=>Response.json({error:"private"},{status:429}))).status,429);
 assert.equal((await handle(req(),env,async()=>Response.json({choices:[{finish_reason:"stop",message:{content:"oops"}}]}))).status,502);
 assert.equal((await handle(req("gemini",userB),env,async()=>Response.json({promptFeedback:{blockReason:"SAFETY"}}))).status,422);
});
test("daily and minute caps across providers",()=>{
 const now=Date.UTC(2026,11,12,12,0,0);
 let x=quotaNext(undefined,now,2,3);assert.equal(x.ok,true);
 x=quotaNext(x.next,now,2,3);assert.equal(x.ok,true);
 assert.equal(quotaNext(x.next,now,2,3).ok,false);
 x=quotaNext(x.next,now+60000,2,3);assert.equal(x.ok,true);
 assert.equal(quotaNext(x.next,now+120000,2,3).ok,false);
 assert.equal(quotaNext(x.next,now+86400000,2,3).ok,true);
 assert.equal(configuredLimit("999999",100,1000),100);
 assert.deepEqual(parseItems('{"items":[" a ","a","b"]}'),["a","b"]);
 assert.equal(validModel("openai","gpt-image-1"),false);
});
