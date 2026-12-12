import test from "node:test";
import assert from "node:assert/strict";
import {handle,quotaNext,configuredLimit,parseItems} from "../src/core.mjs";
const token="test-token-not-a-real-secret-123456";
const origin="https://iii340473.github.io";
let calls=0,reservations=0;
const env={PICK_ACCESS_TOKEN:token,OPENAI_API_KEY:"fake-o",GEMINI_API_KEY:"fake-g",QUOTA:{idFromName:n=>n,get:()=>({fetch:async()=>{reservations++;return Response.json({ok:true})}})}};
const req=(provider="openai",opts={})=>new Request("https://worker.invalid/"+provider+"/generate",{method:"POST",headers:{"Content-Type":"application/json",Origin:origin,Authorization:"Bearer "+token},body:JSON.stringify({prompt:"建立台灣偶像劇主題"}),...opts});
const mock=async (url,options)=>{
 calls++;const b=JSON.parse(options.body);
 if(url.includes("openai.com")){
  assert.equal(options.headers.Authorization,"Bearer fake-o");
  assert.equal(b.response_format.json_schema.strict,true);
  return Response.json({choices:[{finish_reason:"stop",message:{content:JSON.stringify({items:["R:主題建議","T:台灣偶像劇","O:惡作劇之吻"]})}}]});
 }
 assert.equal(options.headers["x-goog-api-key"],"fake-g");
 assert.equal(b.generationConfig.responseMimeType,"application/json");
 return Response.json({candidates:[{finishReason:"STOP",content:{parts:[{text:"not output",thought:true},{text:JSON.stringify({items:["測試成功"]})}]}}]});
};
test("both providers and compatible JSON",async()=>{
 const a=await handle(req(),env,mock);assert.equal(a.status,200);assert.equal(a.headers.get("Access-Control-Allow-Origin"),origin);assert.deepEqual((await a.json()).items,["R:主題建議","T:台灣偶像劇","O:惡作劇之吻"]);
 const g=await handle(req("gemini"),env,mock);assert.equal(g.status,200);assert.deepEqual((await g.json()).items,["測試成功"]);
});
test("reject unauthorized, wrong origin, wrong path and oversized prompt before upstream",async()=>{
 const count=calls,spent=reservations;
 const missing=await handle(req("openai",{headers:{"Content-Type":"application/json",Origin:origin}}),env,mock);assert.equal(missing.status,401);
 const wrong=await handle(req("openai",{headers:{"Content-Type":"application/json",Origin:"https://evil.invalid",Authorization:"Bearer "+token}}),env,mock);assert.equal(wrong.status,403);assert.equal(wrong.headers.get("Access-Control-Allow-Origin"),null);
 assert.equal((await handle(req("other"),env,mock)).status,404);
 assert.equal((await handle(req("openai",{body:JSON.stringify({prompt:"x".repeat(16001)})}),env,mock)).status,413);
 assert.equal((await handle(req("openai",{body:JSON.stringify({prompt:"x",model:"expensive"})}),env,mock)).status,400);
 assert.equal(calls,count);assert.equal(reservations,spent);
});
test("quota deny and fail closed",async()=>{
 const count=calls;
 const limit={...env,QUOTA:{idFromName:x=>x,get:()=>({fetch:async()=>Response.json({ok:false,retryAfter:15})})}};
 const r=await handle(req(),limit,mock);assert.equal(r.status,429);assert.equal(r.headers.get("Retry-After"),"15");
 assert.equal((await handle(req(),{...env,QUOTA:undefined},mock)).status,503);
 assert.equal(calls,count);
});
test("preflight and health",async()=>{
 const r=await handle(req("openai",{method:"OPTIONS",headers:{Origin:origin,"Access-Control-Request-Method":"POST"},body:undefined}),env,mock);
 assert.equal(r.status,204);assert.equal(r.headers.get("Access-Control-Allow-Origin"),origin);
 const h=await handle(new Request("https://worker.invalid/health"),env,mock);assert.deepEqual(await h.json(),{ok:true,service:"PICK AI",version:1});
});
test("provider status, refusal, malformed output",async()=>{
 assert.equal((await handle(req(),env,async()=>Response.json({error:"private"}, {status:429}))).status,429);
 assert.equal((await handle(req(),env,async()=>Response.json({choices:[{finish_reason:"stop",message:{content:"oops"}}]}))).status,502);
 assert.equal((await handle(req("gemini"),env,async()=>Response.json({promptFeedback:{blockReason:"SAFETY"}}))).status,422);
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
});
