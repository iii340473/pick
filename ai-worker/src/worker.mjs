import {DurableObject} from "cloudflare:workers";
import {handle,configuredLimit,quotaNext} from "./core.mjs";

export class PickQuota extends DurableObject {
  async fetch(request){
    if(request.method!=="POST"||new URL(request.url).pathname!=="/reserve")return new Response(null,{status:404});
    const storage=this.ctx.storage;
    const minuteLimit=configuredLimit(this.env.REQUESTS_PER_MINUTE,8,30);
    const dailyLimit=configuredLimit(this.env.REQUESTS_PER_DAY,100,1000);
    const result=storage.transactionSync(()=>{
      const previous=storage.kv.get("global-counter");
      const next=quotaNext(previous,Date.now(),minuteLimit,dailyLimit);
      if(next.ok)storage.kv.put("global-counter",next.next);
      return next.ok?{ok:true}:{ok:false,retryAfter:next.retryAfter};
    });
    return Response.json(result);
  }
}
export default {fetch: (req,env)=>handle(req,env)};
