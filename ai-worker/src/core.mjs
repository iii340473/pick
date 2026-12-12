// No API keys, prompts or tokens are written to logs or persistent storage.
const ORIGIN = "https://iii340473.github.io";
const MAX_BODY = 65536;
const MAX_PROMPT = 16000;
const SYSTEM = 'You are PICK, a Traditional Chinese preference-game assistant. Return a JSON object with one key "items" (an array of strings). Follow the requested format including R:, T:, O: prefixes for conversations. Do not invent factual claims. No markdown wrapper.';
const SCHEMA = {type:"object",properties:{items:{type:"array",items:{type:"string"}}},required:["items"],additionalProperties:false};

function response(status, data, cors=false, extra={}) {
  return new Response(JSON.stringify(data), {status, headers:{"Content-Type":"application/json; charset=utf-8","Cache-Control":"no-store","X-Content-Type-Options":"nosniff","Vary":"Origin",...(cors?{"Access-Control-Allow-Origin":ORIGIN}:{}),...extra}});
}
function error(status, code, cors=true, extra={}) {return response(status,{error:code,status},cors,extra);}
export function configuredLimit(value, fallback, ceiling) {
  const n=Number(value??fallback);
  return Number.isSafeInteger(n)&&n>=1&&n<=ceiling?n:fallback;
}
export function quotaNext(previous, now, minuteLimit, dailyLimit) {
  const minute=Math.floor(now/60000),day=Math.floor(now/86400000);
  const minCount=previous?.minute===minute?previous.minCount:0;
  const dayCount=previous?.day===day?previous.dayCount:0;
  if(dayCount>=dailyLimit)return {ok:false,retryAfter:Math.ceil(((day+1)*86400000-now)/1000)};
  if(minCount>=minuteLimit)return {ok:false,retryAfter:Math.ceil(((minute+1)*60000-now)/1000)};
  return {ok:true,next:{minute,day,minCount:minCount+1,dayCount:dayCount+1}};
}
function userKey(req){
  const header=req.headers.get("Authorization")||"";
  if(!header.startsWith("Bearer "))return "";
  const key=header.slice(7);
  return /^[\x21-\x7e]{16,512}$/.test(key)?key:"";
}
export function validModel(provider,model){
  if(typeof model!=="string"||!/^[-a-zA-Z0-9._]{1,100}$/.test(model))return false;
  if(/audio|image|realtime|transcri|tts|embedding|moderation|robotics|computer-use|deep-research/i.test(model))return false;
  return provider==="openai"?/^(gpt-|o[134](?:-|$))/.test(model):/^gemini-/.test(model);
}
async function readJson(req){
  if(!/^application\/json(?:\s*;|$)/i.test(req.headers.get("content-type")||""))throw {status:415,code:"JSON_REQUIRED"};
  const declared=Number(req.headers.get("content-length")||0);
  if(declared>MAX_BODY)throw {status:413,code:"BODY_TOO_LARGE"};
  if(!req.body)throw {status:400,code:"BODY_REQUIRED"};
  const reader=req.body.getReader(), chunks=[];let total=0;
  try {
    while(true){
      const {done,value}=await reader.read();if(done)break;
      total+=value.byteLength;
      if(total>MAX_BODY){await reader.cancel();throw {status:413,code:"BODY_TOO_LARGE"};}
      chunks.push(value);
    }
    const bytes=new Uint8Array(total);let offset=0;
    for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.byteLength;}
    return JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
  } catch(e) {if(e?.status)throw e;throw {status:400,code:"INVALID_JSON"};}
  finally {reader.releaseLock();}
}
export function parseItems(text){
  if(typeof text!=="string"||text.length>64000)throw {status:502,code:"INVALID_AI_OUTPUT"};
  let value;
  try{value=JSON.parse(text.trim().replace(/^```(?:json)?\s*/i,"").replace(/\s*```$/,""));}catch{throw {status:502,code:"INVALID_AI_OUTPUT"};}
  const items=Array.isArray(value)?value:value?.items;
  if(!Array.isArray(items)||!items.length||items.length>64||items.some(x=>typeof x!=="string"||x.length>4000))throw {status:502,code:"INVALID_AI_OUTPUT"};
  const clean=[...new Set(items.map(x=>x.trim()).filter(Boolean))].slice(0,32);
  if(!clean.length)throw {status:502,code:"EMPTY_AI_OUTPUT"};
  return clean;
}
function providerRequest(provider,key,model,prompt){
  if(provider==="openai"){
    return {url:"https://api.openai.com/v1/chat/completions",headers:{Authorization:"Bearer "+key},body:{model,store:false,messages:[{role:"system",content:SYSTEM},{role:"user",content:prompt}],max_completion_tokens:4096,response_format:{type:"json_schema",json_schema:{name:"pick_items",strict:true,schema:SCHEMA}}}};
  }
  return {url:"https://generativelanguage.googleapis.com/v1beta/models/"+encodeURIComponent(model)+":generateContent",headers:{"x-goog-api-key":key},body:{systemInstruction:{parts:[{text:SYSTEM}]},contents:[{role:"user",parts:[{text:prompt}]}],generationConfig:{maxOutputTokens:4096,responseMimeType:"application/json",responseSchema:{type:"OBJECT",properties:{items:{type:"ARRAY",items:{type:"STRING"}}},required:["items"]},...(model.startsWith("gemini-2.5-flash")?{thinkingConfig:{thinkingBudget:0}}:{})}}};
}
function extract(provider,j){
  if(provider==="openai"){
    const c=j?.choices?.[0];
    if(c?.message?.refusal||c?.finish_reason==="content_filter")throw {status:422,code:"BLOCKED"};
    if(c?.finish_reason!=="stop")throw {status:502,code:"INCOMPLETE_AI_OUTPUT"};
    return parseItems(c?.message?.content);
  }
  const c=j?.candidates?.[0];
  if(j?.promptFeedback?.blockReason||["SAFETY","PROHIBITED_CONTENT","RECITATION","BLOCKLIST"].includes(c?.finishReason))throw {status:422,code:"BLOCKED"};
  if(c?.finishReason!=="STOP")throw {status:502,code:"INCOMPLETE_AI_OUTPUT"};
  return parseItems(c?.content?.parts?.filter(p=>!p.thought).map(p=>p.text||"").join(""));
}
export async function handle(request,env,upstream=fetch){
  const origin=request.headers.get("Origin");
  const cors=origin===ORIGIN;
  if(origin&&!cors)return error(403,"ORIGIN_DENIED",false);
  const url=new URL(request.url);
  if(url.search)return error(400,"QUERY_NOT_ALLOWED",cors);
  if(request.method==="GET"&&url.pathname==="/health")return response(200,{ok:true,service:"PICK AI",version:2,mode:"byok"},cors);
  const match=/^\/(openai|gemini)\/(generate|models)$/.exec(url.pathname);
  if(!match)return error(404,"NOT_FOUND",cors);
  if(request.method==="OPTIONS"){
    if(!cors||!["POST","GET"].includes(request.headers.get("Access-Control-Request-Method")))return error(403,"PREFLIGHT_DENIED",cors);
    return new Response(null,{status:204,headers:{"Access-Control-Allow-Origin":ORIGIN,"Access-Control-Allow-Methods":"GET, POST, OPTIONS","Access-Control-Allow-Headers":"Authorization, Content-Type","Access-Control-Max-Age":"600","Vary":"Origin","Cache-Control":"no-store"}});
  }
  if(!cors)return error(403,"ORIGIN_REQUIRED",false);
  const provider=match[1], action=match[2];
  if(request.method!==(action==="models"?"GET":"POST"))return error(405,"METHOD_NOT_ALLOWED",cors);
  try{
    // Never use an operator key, even if an old deployment still has secrets.
    const key=userKey(request);
    if(!key)return error(401,"PERSONAL_KEY_REQUIRED",cors);
    if(!env.QUOTA)return error(503,"PROXY_NOT_CONFIGURED",cors);
    let config;
    if(action==="models"){
      config=provider==="openai"?
        {url:"https://api.openai.com/v1/models",headers:{Authorization:"Bearer "+key}}:
        {url:"https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",headers:{"x-goog-api-key":key}};
    }else{
      const data=await readJson(request);
      if(!data||typeof data!=="object"||Array.isArray(data)||Object.keys(data).length!==2||typeof data.prompt!=="string"||!data.prompt.trim()||!validModel(provider,data.model))return error(400,"INVALID_PROMPT_OR_MODEL",cors);
      if(data.prompt.length>MAX_PROMPT)return error(413,"PROMPT_TOO_LONG",cors);
      config=providerRequest(provider,key,data.model,data.prompt);
    }
    // Single persistent global budget across both providers. Fail closed if unavailable.
    let budget;
    try{
      const stub=env.QUOTA.get(env.QUOTA.idFromName("pick-global-v1"));
      const r=await stub.fetch("https://quota.internal/reserve",{method:"POST"});
      if(!r.ok)throw Error();
      budget=await r.json();
    }catch{return error(503,"QUOTA_UNAVAILABLE",cors);}
    if(budget?.ok!==true){
      if(budget?.ok!==false)return error(503,"QUOTA_UNAVAILABLE",cors);
      return error(429,"PICK_LIMIT",cors,{"Retry-After":String(Math.max(1,Math.min(86400,Number(budget.retryAfter)||60)))});
    }
    const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),60000);
    try{
      const r=await upstream(config.url,{method:action==="models"?"GET":"POST",headers:{"Content-Type":"application/json",...config.headers},...(action==="generate"?{body:JSON.stringify(config.body)}:{}),signal:controller.signal,redirect:"error",cache:"no-store"});
      if(!r.ok){const status=[400,401,402,403,404,429,503].includes(r.status)?r.status:502;return error(status,"UPSTREAM_"+r.status,cors);}
      const j=await r.json();
      if(action==="models"){
        const models=provider==="openai"?(j.data||[]).map(x=>x.id):
          (j.models||[]).filter(x=>x.supportedGenerationMethods?.includes("generateContent")).map(x=>String(x.name||"").replace(/^models\//,""));
        return response(200,{models:[...new Set(models.filter(m=>validModel(provider,m)))].sort().slice(0,200)},cors);
      }
      return response(200,{items:extract(provider,j)},cors);
    }catch(e){if(controller.signal.aborted)return error(504,"UPSTREAM_TIMEOUT",cors);return error(e?.status||502,e?.code||"UPSTREAM_FAILED",cors);}
    finally{clearTimeout(timer);}
  }catch(e){return error(e?.status||503,e?.code||"PROXY_FAILED",cors);}
}
