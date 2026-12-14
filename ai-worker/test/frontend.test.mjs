import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const html=readFileSync(new URL("../../index.html",import.meta.url),"utf8");
const sw=readFileSync(new URL("../../sw.js",import.meta.url),"utf8");
const config=JSON.parse(readFileSync(new URL("../../ai-config.json",import.meta.url),"utf8"));
const inline=html.match(/<script>([\s\S]*?)<\/script>/);
test("PICK full inline JavaScript and service worker parse",()=>{
 assert.ok(inline);
 new vm.Script(inline[1]);
 new vm.Script(sw);
 assert.ok(sw.includes("./ai-config.json"));
});
test("only configured official BYOK worker can receive a personal key",async()=>{
 const extract=name=>inline[1].split("\n").find(x=>x.startsWith(name));
 const lines=[extract("function validPersonalKey("),extract("async function callAI(c,prompt)")];
 assert.ok(lines.every(Boolean));
 const calls=[];
 const base="https://pick-ai.example.workers.dev";
 const sandbox={officialAIBase:base,apiError:code=>Object.assign(new Error(String(code)),{code}),apiJSON:async(...a)=>{calls.push(a);return {items:["OK"]}},parseAIItems:j=>j.items};
 vm.createContext(sandbox);
 vm.runInContext(lines.join("\n"),sandbox);
 const key="personal-test-key-123456";
 await assert.rejects(sandbox.callAI({provider:"openai",key:"",endpoint:base+"/openai/generate",model:"gpt-4.1-mini"},"test"),{code:401});
 await assert.rejects(sandbox.callAI({provider:"openai",key,endpoint:"https://evil.invalid/openai/generate",model:"gpt-4.1-mini"},"test"),{code:"AI_NOT_READY"});
 assert.equal(calls.length,0);
 for(const provider of ["openai","gemini"]){
  const endpoint=base+"/"+provider+"/generate";
  const model=provider==="openai"?"gpt-4.1-mini":"gemini-3.5-flash-lite";
  assert.deepEqual(await sandbox.callAI({provider,key,endpoint,model},"test"),["OK"]);
  const [u,o]=calls.at(-1);
  assert.equal(u,endpoint);assert.equal(o.headers.Authorization,"Bearer "+key);assert.deepEqual(JSON.parse(o.body),{prompt:"test",model});
 }
 assert.equal(config.version,2);
 assert.ok(config.workerBase===""||/^https:\/\/pick-ai\.[a-z0-9-]+\.workers\.dev$/i.test(config.workerBase));
 assert.ok(!html.includes("https://api.openai.com/v1/chat/completions"));
 assert.ok(!html.includes("https://generativelanguage.googleapis.com/v1beta/models/"));
 assert.ok(!html.includes('id="ai-token"'));
});
