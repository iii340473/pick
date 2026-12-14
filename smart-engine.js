/* PICK Smart Engine v1. No network or API key. */
;(function bootSmart(makeEngine,newGroups,presetInfo){
 "use strict";
 const STORE="pick-smart-engine-v1";
 const presets=presetInfo.flatMap(([id,category,label,titles])=>{const t=PRESETS.find(x=>x.id===id);return t?[{id,category,label,titles:titles.split("|"),blocks:[t.pool]}]:[]});
 const groups=[...presets,...newGroups], engine=makeEngine(groups);
 const escSmart=esc;
 let recent=[];try{const raw=JSON.parse(localStorage.getItem(STORE)||"[]");if(Array.isArray(raw))recent=raw.filter(x=>x&&typeof x.groupId==="string"&&typeof x.signature==="string").slice(0,40)}catch{}
 const defaultCategory="親友神選擇";
 let target="home";
 function remember(d){recent=[{groupId:d.groupId,template:d.template,signature:d.signature},...recent].slice(0,40);try{localStorage.setItem(STORE,JSON.stringify(recent))}catch{}}
 function findGroup(t){if(!t)return null;const id=String(t.topicId||t.id||"");return groups.find(g=>id===g.id||id.startsWith("smart-"+g.id+"-")||g.titles.some(x=>norm(x)===norm(t.title)))||null}
 function groupOptions(category){return '<option value="">全部主題・智慧隨機</option>'+groups.filter(g=>!category||g.category===category).map(g=>`<option value="${escSmart(g.id)}">${escSmart(g.label)}</option>`).join("")}
 window.pickSmartCategory=function(){const c=document.getElementById("smart-category"),g=document.getElementById("smart-group");if(!c||!g)return;g.innerHTML=groupOptions(c.value)};
 window.pickSmartOpen=function(from="home"){
  if(busy||!["home","topics","create"].includes(screen))return;
  target=from==="create"&&screen==="create"?"create":"home";
  openModal(`<div class="panelhead"><h2>✦ 智慧生成</h2><button class="close" onclick="closeModal()" aria-label="關閉">×</button></div><label class="fieldlabel" for="smart-category">類型</label><select class="field" id="smart-category" onchange="pickSmartCategory()"><option value="">不限類型</option>${[...new Set(groups.map(g=>g.category))].map(x=>`<option value="${escSmart(x)}"${x===defaultCategory?" selected":""}>${escSmart(x)}</option>`).join("")}</select><label class="fieldlabel" for="smart-group">主題</label><select class="field" id="smart-group">${groupOptions(defaultCategory)}</select><p class="helper">先從有情境的親友題開始，也能切換原本的類型。生成後可調整 16 個選項。</p><div class="actions"><button class="primary" id="smart-apply" onclick="pickSmartApply()">生成題庫</button></div>`);
 };
 window.pickSmartApply=function(){
  if(busy)return;
  const c=document.getElementById("smart-category"),g=document.getElementById("smart-group");if(!c||!g)return;
  const creating=target==="create"&&screen==="create";
  if(!creating&&!["home","topics"].includes(screen))return;
  const title=creating?document.getElementById("newtitle"):null,opts=creating?document.getElementById("newopts"):null,desc=creating?document.getElementById("newdesc"):null;
  if(creating&&(!title||!opts))return;
  if(!creating&&!confirmLeave())return;
  const d=engine.generate({category:c.value,groupId:g.value,recent,history:state.history});
  if(!d){toast("無法生成題庫，請重新選擇主題");return}
  remember(d);
  if(creating){
   title.value=d.title;opts.value=d.options.join("\n");opts.dataset.presentation="text";if(desc)desc.value="智慧生成 · "+d.category;closeModal();toast("已套用主題與 16 個選項");return;
  }
  const id="smart-"+d.groupId+"-"+d.template+"-"+uid();
  const topic={id,title:d.title,category:d.category,description:"智慧生成 · 選出心中的第一名。",icon:"✦",active:d.options,pool:d.pool,presentation:"text",color:groups.findIndex(g=>g.id===d.groupId)%5,builtin:false};
  closeModal();game=null;
  edit={topic,slots:[...d.options],suggestions:[],seenSuggestions:[],target:-1};
  editGeneration++;setScreen("edit");renderEditor();toast("已生成 16 個相關選項");
 };
 window.pickSmartRefill=function(){
  if(!edit||screen!=="edit"||busy)return;readSlots();const g=findGroup(edit.topic);if(!g)return;
  const d=engine.generate({groupId:g.id,recent:[{groupId:g.id,template:-1,signature:engine.signature(g.id,edit.slots)},...recent],history:state.history});if(!d)return;
  remember(d);edit.slots=[...d.options];edit.topic.pool=unique([...edit.topic.pool,...d.pool]);edit.target=-1;renderEditor();toast("已更新 16 個相關選項");
 };
 const oldMatch=matchOption;
 matchOption=function(t,value,fuzzy=false){
  const g=findGroup(t);if(!g||!newGroups.some(x=>x.id===g.id))return oldMatch(t,value,fuzzy);
  // Only reuse an existing catalog entry from a compatible source; do not match life values to song titles, etc.
  if(g.category==="美食"){const key=matchKey(value);return catalogRows.find(r=>r.t.id==="food"&&r.key===key)||null;}
  return null;
 };
 // Original illustrations inspired by song titles, never replicas of album art.
 const originalSongArt={
  jay:{
   "發如雪":["#152740","#deefff","<path fill='#6582a8' d='M0 84 34 43l20 26 20-34 46 49v36H0Z'/><path fill='#e7f4ff' d='m20 60 14-17 16 22-16-6-6 6zm40-7 14-18 18 22-16-4-6 4z'/><g fill='#fff'><circle cx='15' cy='28' r='2'/><circle cx='89' cy='21' r='3'/><circle cx='54' cy='33' r='2'/><circle cx='104' cy='57' r='3'/><circle cx='37' cy='74' r='2'/></g>"],
   "軌跡":["#251942","#f1c1ff","<ellipse cx='60' cy='50' rx='47' ry='23' transform='rotate(-24 60 50)' fill='none' stroke='#a884da' stroke-width='3'/><ellipse cx='60' cy='51' rx='45' ry='13' transform='rotate(20 60 51)' fill='none' stroke='#fc93bb' stroke-width='2'/><circle cx='65' cy='50' r='13' fill='#dac4ff'/><circle cx='20' cy='62' r='4' fill='#fff'/><circle cx='101' cy='56' r='5' fill='#ffbfdb'/>"],
   "我落淚 情緒零碎":["#172d37","#bdeaff","<path fill='#62bac9' d='M54 22C41 45 31 55 31 68a23 23 0 0 0 46 0C77 55 67 43 54 22Z'/><path fill='#d5f7ff' d='m52 43-8 24 10-5 8-21z'/><path fill='#a2dce8' d='m73 58 19-15 7 12-21 12zm-7 27 16-9 8 13-18 5z'/><circle cx='102' cy='32' r='3' fill='#abe3f1'/>"],
   "當年勇":["#392118","#ffd5a7","<circle cx='63' cy='51' r='33' fill='#b35e38'/><path fill='#ffd088' d='M0 83 36 65l15 5 14-17 16 18 39 11v25H0Z'/><path fill='#4b2a24' d='M0 93 39 79l18 3 12-12 12 12 39 7v14H0Z'/><path stroke='#ffe2b9' stroke-width='2' stroke-dasharray='3 4' d='M68 65 64 85'/>"]
  },
  jolin:{
   "Stars Align":["#222650","#efe1ff","<path d='m18 67 20-34 26 19 18-24 21 27' fill='none' stroke='#9fa6ec' stroke-width='2'/><g fill='#ffe3a8'><circle cx='18' cy='67' r='3'/><circle cx='38' cy='33' r='4'/><circle cx='64' cy='52' r='4'/><path d='m82 17 3 8 8 3-8 3-3 8-3-8-8-3 8-3z'/><circle cx='103' cy='55' r='3'/></g><path d='M0 93q31-17 60-7t60-2v22H0Z' fill='#3f4378'/>"],
   "海市蜃樓":["#3e233e","#ffe2be","<circle cx='61' cy='51' r='28' fill='#ffc78d'/><g fill='#e79a84'><path d='M30 74V52h9V40h7v34zm23 0V47h9v-8h6v35zm22 0V42h9V34h5v40z'/></g><path d='M0 78q30-7 60 0t60-1M10 91q32-6 61-1t42-1' stroke='#f7b28c' stroke-width='3' fill='none'/>"]
  },
  alin:{
   "海洋之心":["#153d51","#c9fbf4","<path d='M0 73q27-23 53-6t67-7v43H0Z' fill='#207e89'/><path d='M0 86q26-22 58-5t62-6v29H0Z' fill='#62c7b7'/><path d='M60 59C50 54 36 44 40 34c4-10 17-11 20-1 7-11 21-8 23 2 4 10-12 20-23 24Z' fill='#c2fae5'/><path d='m22 29 3 6 6 3-6 3-3 6-3-6-6-3 6-3z' fill='#93e4db'/>"],
   "月亮代表我的心":["#24294a","#fae5c8","<path d='M81 24a28 28 0 1 0 11 45A31 31 0 0 1 81 24Z' fill='#ffe6ac'/><path d='M60 84C49 78 36 72 38 65c2-8 15-8 22 0 6-8 19-8 22 0 2 7-12 13-22 19Z' fill='#e9a6ac'/><g fill='#dcdbff'><circle cx='32' cy='30' r='2'/><circle cx='106' cy='44' r='2'/><circle cx='22' cy='58' r='3'/></g>"]
  }
 };
 function pickOriginalSongImage(t,name,topic){
  if(topic||!name)return "";
  const group=artType(t),id=String(group).startsWith("smart-")?findGroup(t)?.id:group;
  const canonical=Object.keys(originalSongArt[id]||{}).find(value=>norm(value)===norm(name));
  if(!canonical||safeData(mediaLocal[mediaKey(t,name)])||safeData(mediaLocal[id+"|"+norm(canonical)]))return "";
  const [bg,ink,motif]=originalSongArt[id][canonical];
  const label="原創插圖，非官方封面："+canonical;
  return `<svg data-pick-art="original-song" role="img" aria-label="${escSmart(label)}" width="120" height="112" viewBox="0 0 120 112"><title>${escSmart(label)}</title><rect width="120" height="112" rx="15" fill="${bg}"/>${motif}<rect y="94" width="120" height="18" rx="7" fill="${bg}"/><text x="60" y="107" font-family="system-ui,sans-serif" font-size="10" text-anchor="middle" fill="${ink}">原創插圖</text></svg>`;
 }
 const oldArt=illustration;
 illustration=function(t,name="",topic=false){
  const original=pickOriginalSongImage(t,name,topic);if(original)return original;
  const g=findGroup(t);if(!g||!newGroups.some(x=>x.id===g.id))return oldArt(t,name,topic);
  const local=!topic&&safeData(mediaLocal[mediaKey(t,name)]);
  const row=topic?null:matchOption(t,name,false);
  const base=g.category==="美食"?baseIllustration({...t,id:"food",topicId:"food"},name,topic):baseIllustration(t,name,topic);
  if(local)return mediaImage(t,name,base);
  if(row)return mediaImage(row.t,row.name,base);
  return base;
 };
 const oldHome=renderHome;renderHome=function(){oldHome();const el=app.querySelector(".landingactions");if(el&&!el.querySelector("[data-smart]"))el.insertAdjacentHTML("beforeend",'<button class="homeaction" data-smart onclick="pickSmartOpen()"><span class="actionicon">✦</span><b>智慧生成</b><span class="arrow">→</span></button>')};
 const oldTopics=renderTopics;renderTopics=function(){oldTopics();const el=app.querySelector(".pagebar");if(el&&!el.querySelector("[data-smart]"))el.insertAdjacentHTML("beforeend",'<button class="secondary small" data-smart onclick="pickSmartOpen()">✦ 智慧生成</button>')};
 const oldCreate=newTopic;newTopic=function(){oldCreate();if(screen!=="create")return;const el=document.getElementById("newtitle");if(el&&!app.querySelector("[data-smart]"))el.insertAdjacentHTML("afterend",'<div class="actions" data-smart style="margin-top:8px"><button class="secondary small" onclick="pickSmartOpen(\'create\')">✦ 智慧靈感（免費）</button></div>')};
 const oldResetSlots=resetSlots;
 resetSlots=function(){
  if(!edit||get(edit.topic.id)||!edit.topic.id.startsWith("smart-"))return oldResetSlots();
  if(!confirm("還原為最初生成的參賽名單？"))return;
  edit.slots=[...edit.topic.active];edit.target=-1;renderEditor();
 };
 const oldEditor=renderEditor;renderEditor=function(){oldEditor();if(!edit||!findGroup(edit.topic))return;const el=app.querySelector(".editoractions");if(el&&!app.querySelector("[data-smart]"))el.insertAdjacentHTML("beforebegin",'<button class="secondary small" data-smart style="margin-top:10px" onclick="pickSmartRefill()">✦ 智慧換一組</button>')};
 if(screen==="home")renderHome();
})(function makeEngine(groups,rng=Math.random){
 const norm=x=>String(x??"").normalize("NFKC").trim().toLowerCase();
 const unique=a=>[...new Map(a.map(x=>[norm(x),x]).filter(([k])=>k)).values()];
 const shuffle=a=>{a=[...a];for(let i=a.length-1;i>0;i--){const j=Math.floor(rng()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a};
 const signature=(id,options)=>id+"|"+options.map(norm).sort().join("|");
 function generate({groupId="",category="",personal=false,recent=[],history=[]}={}){
  let eligible=groups.filter(g=>(!groupId||g.id===groupId)&&(!category||g.category===category)&&unique(g.blocks.flat()).length>=16);
  if(!eligible.length)return null;
  let previous=recent.slice(0,40), recentGroups=new Set(previous.slice(0,3).map(r=>r.groupId));
  if(!groupId){let other=eligible.filter(g=>!recentGroups.has(g.id));if(other.length)eligible=other;}
  const weight=g=>1+(personal?Math.min(4,history.slice(0,30).filter(r=>r.topicId===g.id||String(r.topicId||"").startsWith("smart-"+g.id+"-")||g.titles.includes(r.title)).length)*0.65:0);
  let total=eligible.reduce((n,g)=>n+weight(g),0),u=rng()*total,g=eligible[eligible.length-1];for(const v of eligible){u-=weight(v);if(u<0){g=v;break}}
  let templates=g.titles.map((title,i)=>({title,i})),unused=templates.filter(t=>!previous.slice(0,12).some(r=>r.groupId===g.id&&r.template===t.i));if(unused.length)templates=unused;
  const t=templates[Math.floor(rng()*templates.length)], usedSets=new Set(previous.map(r=>r.signature));
  // Keep the same subject but prefer lineups with fewer recent repeats.
  const recentSets=previous.filter(r=>r.groupId===g.id&&typeof r.signature==="string")
   .slice(0,3).map(r=>new Set(r.signature.slice(g.id.length+1).split("|")));
  let best=null;
  for(let tries=0;tries<(recentSets.length?36:1);tries++){
   const blocks=shuffle(g.blocks).map(b=>shuffle(unique(b))), chosen=[], keys=new Set();
   while(chosen.length<16&&blocks.some(b=>b.length)){
    for(const block of blocks){while(block.length){const value=block.shift(),key=norm(value);if(!keys.has(key)){keys.add(key);chosen.push(value);break}}if(chosen.length===16)break}
   }
   const sig=signature(g.id,chosen);
   const overlap=recentSets.map(set=>chosen.reduce((n,v)=>n+Number(set.has(norm(v))),0));
   const score=(usedSets.has(sig)?1000:0)+overlap.reduce((n,count,i)=>n+count*(3-i),0);
   if(!best||score<best.score)best={chosen,sig,score};
   if(score===0)break;
  }
  if(best?.chosen.length!==16)return null;
  return {groupId:g.id,category:g.category,template:t.i,title:t.title,options:shuffle(best.chosen),pool:unique(g.blocks.flat()),signature:best.sig};
 }
 return {generate,signature,unique};
},[{"id":"family-micro-power","category":"親友神選擇","label":"日常小超能力","titles":["如果只能挑一個日常超能力，你要哪個？","這些小超能力，你最想每天用哪一個？"],"blocks":[["躺下就睡著","醒來就有精神","永遠不會睡過頭","午睡十分鐘就滿血","每天多一小時自由時間","出門永遠剛好趕上車","塞車時能直接跳到抵達","每次都找到離門口最近的車位"],["衣服一穿就剛好合身","吹一下頭髮就乾","衣服永遠不沾油漬","白鞋永遠洗得像新的一樣","衣櫃自動搭好一套","出門時穿的永遠剛好冷暖","拉鍊拉壞能一秒修好","襪子永遠湊得成一雙"],["煮完飯廚房自己變乾淨","每次切水果都剛好最甜","冰箱永遠有一份好吃宵夜","一口就知道食譜少了什麼","外送每次都熱騰騰","泡麵永遠煮得剛剛好","隔夜炸物一秒恢復酥脆","第一次煮新菜就成功"],["永遠找得到鑰匙","手機用到睡前還有電","忘了回的訊息會適時提醒","每次拍合照大家都沒閉眼","每次抽獎都抽到用得上的","帶傘就剛好不會下雨","每次排隊都選到最快那排","打包行李一次就放得下"]]},{"id":"family-free-perk","category":"親友神選擇","label":"一輩子免費一樣","titles":["只能選一項終身免費，你要哪一個？","哪一項免費福利最能改變你的日常？"],"blocks":[["日常咖啡","每週一頓火鍋","便利商店早餐","夜市宵夜","生日蛋糕","下午茶甜點","每週一袋水果","每月一次雙人吃到飽"],["上班通勤","平日開車的停車費","每年一趟台灣離島來回機票","每年兩晚溫泉旅館","國內火車票","每週一次計程車","每年一次露營裝備租借","每月一次自行車維修"],["每月兩張電影票","電子書訂閱","串流音樂","桌遊租借","健身房月費","每年一場演唱會","線上語言課","週末展覽門票"],["每月一次剪髮","每週一次居家清潔","每月一次全身按摩","手機網路費","每季一次衣服修改","每月一次洗車","眼鏡換鏡片","下雨天的洗衣烘衣"]]},{"id":"family-childhood","category":"親友神選擇","label":"回到童年一天","titles":["只借你一天回到童年，最想重溫什麼？","長大後你最想重播哪個童年片段？"],"blocks":[["巷口等朋友下樓玩","暑假睡到自然醒","用棉被在客廳蓋城堡","打電動到大人叫吃飯","下課鐘響衝去操場","跟鄰居玩到路燈亮","下雨穿雨鞋踩水窪","放風箏跑到手痠"],["等媽媽端出熟悉的晚餐","校門口買一份炸雞排","跟家人一人挖一口冰","去阿嬤家吃剛煮好的飯","用零用錢買第一杯珍奶","生日分到有糖花的蛋糕","吃宵夜時不用想明天幾點起床","去雜貨店盯著零食選半天"],["跟手足看卡通搶遙控器","錄下最愛的電台歌曲","等電視下一集播出的那一週","跟朋友交換貼紙","偷偷寫完一整本日記","在書局蹲著翻漫畫","收到手寫生日卡","翻開剛洗出來的相片"],["畢業旅行在遊覽車上唱歌","第一次自己搭公車出門","過年跟表兄弟姊妹守歲","去海邊撿一口袋貝殼","夏天在游泳池泡一下午","跟家人去夜市套圈圈","颱風天全家一起吃泡麵","週末坐摩托車後座去兜風"]]},{"id":"family-trip-moment","category":"親友神選擇","label":"旅行只留一個畫面","titles":["旅程只能留下一個畫面，你想留下哪個？","如果只能把一段旅途帶回家，你會選哪一幕？"],"blocks":[["海邊醒來就聽到浪聲","走到夕陽剛好沉下去","凌晨在海堤看到第一道光","下船時迎面吹來的海風","雨後港口映出彩色招牌","夜裡躺在沙灘上看星星","跳進清到看得見腳的海水","下雨了還在海邊喝熱茶"],["搭慢車一路看稻田","彎過山路第一眼看到雲海","霧散時山稜線突然出現","在陌生小站買到熱便當","在森林等到整片林子安靜","快速列車駛出隧道的海景","山間溫泉泡到肩膀","雪地裡走出自己一排腳印"],["迷路時找到最好吃的小店","終於吃到惦記很久的那碗麵","雨中衝進一間只坐五人的咖啡店","在異國市場試到沒吃過的水果","旅館早餐可以慢慢吃一小時","在夜市走到手裡都是點心","從麵包店帶回剛出爐的麵包","深夜跟朋友分最後一塊蛋糕"],["路上有人停下來幫全團拍照","跟陌生人交換生活故事","旅伴在你不注意時拍到最自然的笑","全車人在回程一起唱歌","大家在房間聊到忘記時間","隔壁桌請你喝了一口家鄉的酒","突然聽見街頭樂手唱熟悉的歌","朋友特地規劃你想去的地方"]]},{"id":"family-long-evening","category":"親友神選擇","label":"親友聚會救場","titles":["聚會冷場了，只能選一個活動救場，你選？","想讓親友笑到停不下來，你會先玩哪個？"],"blocks":[["用三個提示猜在場的人","猜舊照片裡的小孩是誰","大家寫匿名糗事再猜作者","每人一句合寫超荒唐故事","猜每個人童年最愛的卡通","看到照片就模仿表情","猜誰年輕時偷偷做過這件事","輪流說一個真的離譜故事"],["盲喝手搖猜口味","夾娃娃三分鐘接力","只用食材名字玩接龍","全桌各做一個最怪的飯糰","猜哪包洋芋片最便宜","只用味道猜是哪一種水果","用家裡現有的材料做小點心","三樣料煮出一道菜讓大家盲評"],["用嘴哼十秒讓大家猜歌","一人播五秒童年廣告","把台詞演得像在播新聞","一組人即興拍十秒短片","拿杯子筷子當樂器合奏","猜手機相簿裡哪張照片最新","用三個字介紹一部電影","一起重新配音沒聲音的影片"],["比誰用一張紙造的塔最高","蒙眼摸物猜日用品","比手畫腳演台灣夜市","用便條紙畫出全桌的人","用非慣用手畫寵物讓人猜","用一捲膠帶和一張紙做橋","輪流投票選最荒謬的超能力","抽到什麼角色就演三十秒"]]},{"id":"family-magic-shop","category":"親友神選擇","label":"只逛得了一間怪店","titles":["午夜只開一間怪店，你最想踏進哪間？","轉角出現這些店，你願意花一整晚逛哪間？"],"blocks":[["能重播記憶的二手唱片行","買明天夢境的睡衣店","收藏曾經忘掉的歌的小書店","只賣童年味道的香水店","會寄來十年前來信的郵局","讓你跟老照片聊天的相館","能找回遺失物的便利商店","替忘記的記憶上色的畫具行"],["門一開就通往異國早餐店的咖啡館","桌邊天氣可以自己選的茶館","每口都像在不同城市的麵攤","喝一口就會想起一個人的酒館","能決定夢會飛去哪的烘焙店","跟未來的自己同桌吃飯的食堂","坐下就會出現故鄉菜的小館","用笑聲付錢的冰店"],["租半小時不同人生的影視出租店","把尷尬瞬間剪掉的理髮店","讓你暫停世界十分鐘的鐘錶行","出售某一天好運的抽屜店","可預借下週週末的旅行社","以一個煩惱換一盆花的花店","買兩句好建議的文具店","可以借未來自己聲音的錄音室"],["貓咪會幫你選一本書的租書店","一幅畫背後有整座花園的藝廊","可代替你吹生日蠟燭的雜貨店","只在雨停前五分鐘才出現的電影院","跟雲朵借高度的風箏店","讓所有合照的人同時笑的照相亭","會把自己的故事寫上標籤的衣帽店","用一個回憶換一個夜空的天文館"]]},
{"id":"drinks","category":"美食","label":"飲品","titles":["最想喝的飲品","如果今天只能點一杯飲料","最值得回購的飲品"],"blocks":[["無糖綠茶","烏龍茶","紅茶","茉莉花茶","玄米茶","鐵觀音"],["美式咖啡","拿鐵","卡布奇諾","摩卡","冷萃咖啡","燕麥拿鐵"],["珍珠奶茶","黑糖鮮奶","抹茶拿鐵","可可鮮奶","泰式奶茶","伯爵奶茶"],["檸檬氣泡水","柳橙汁","西瓜汁","芒果冰沙","蘋果汁","葡萄柚汁"]]},{"id":"dessert","category":"美食","label":"甜點","titles":["最喜歡的甜點","下午茶甜點只能選一款","最想與朋友分享的甜點"],"blocks":[["提拉米蘇","巴斯克乳酪蛋糕","草莓蛋糕","千層蛋糕","巧克力蛋糕","戚風蛋糕"],["可麗露","瑪德蓮","費南雪","肉桂捲","泡芙","司康"],["布丁","奶酪","烤布蕾","冰淇淋","雪酪","聖代"],["芋圓","豆花","紅豆餅","車輪餅","雞蛋糕","銅鑼燒"]]},{"id":"breakfast","category":"美食","label":"早餐","titles":["最喜歡的早餐","理想的週末早餐","最想天天吃的早餐"],"blocks":[["蛋餅","飯糰","蘿蔔糕","燒餅油條","小籠包","肉包"],["火腿蛋吐司","起司三明治","鮪魚三明治","貝果","可頌","法式吐司"],["歐姆蛋","班尼迪克蛋","酪梨吐司","炒蛋培根","英式早餐","鬆餅"],["燕麥粥","優格水果碗","地瓜","清粥小菜","蔬菜粥","日式飯糰"]]},{"id":"taiwanfood","category":"美食","label":"台灣小吃","titles":["台灣小吃心中第一名","夜市必吃小吃","最想推薦給外國朋友的台灣小吃"],"blocks":[["鹽酥雞","雞排","臭豆腐","地瓜球","炸花枝丸","炸魷魚"],["蚵仔煎","大腸包小腸","刈包","胡椒餅","蔥油餅","水煎包"],["滷肉飯","雞肉飯","肉圓","碗粿","蚵仔麵線","肉羹"],["米血糕","甜不辣","滷味","烤玉米","烤地瓜","筒仔米糕"]]},{"id":"fruit","category":"美食","label":"水果","titles":["最喜歡的水果","水果拼盤最想留下哪一種","最想每天吃的水果"],"blocks":[["芒果","鳳梨","香蕉","木瓜","芭樂","火龍果"],["蘋果","水梨","葡萄","桃子","李子","櫻桃"],["草莓","藍莓","覆盆莓","奇異果","柑橘","柳橙"],["西瓜","哈密瓜","荔枝","龍眼","柚子","蓮霧"]]},{"id":"japan","category":"旅行","label":"日本城市","titles":["最想去的日本城市","日本自由行目的地","最想在日本住上一個月的城市"],"blocks":[["東京","橫濱","鎌倉","日光","箱根","川越"],["大阪","京都","奈良","神戶","姬路","和歌山"],["札幌","小樽","函館","旭川","仙台","盛岡"],["福岡","長崎","熊本","鹿兒島","廣島","那霸"]]},{"id":"taiwantrip","category":"旅行","label":"台灣旅行","titles":["台灣週末旅行首選","最想安排兩天一夜的台灣目的地","最想帶朋友去的台灣景點"],"blocks":[["九份","淡水","北投","烏來","平溪","三峽"],["日月潭","清境農場","阿里山","溪頭","鹿港","谷關"],["安平","旗津","墾丁","小琉球","東港","美濃"],["太魯閣","七星潭","池上","鹿野","綠島","蘭嶼"]]},{"id":"worldcity","category":"旅行","label":"世界城市","titles":["最想造訪的世界城市","夢想城市旅行","如果可以旅居一個月的城市"],"blocks":[["巴黎","倫敦","羅馬","佛羅倫斯","巴塞隆納","阿姆斯特丹"],["東京","首爾","曼谷","新加坡","京都","河內"],["紐約","洛杉磯","溫哥華","蒙特婁","墨西哥城","布宜諾斯艾利斯"],["雪梨","墨爾本","奧克蘭","伊斯坦堡","杜拜","開普敦"]]},{"id":"travelstyle","category":"旅行","label":"旅行體驗","titles":["旅行中最想體驗的活動","理想假期體驗","最想嘗試一次的旅行方式"],"blocks":[["逛當地市集","參觀美術館","探訪歷史古城","體驗傳統工藝","參加音樂節","走訪獨立書店"],["登山健行","森林露營","海邊浮潛","觀賞極光","沙漠看星星","搭熱氣球"],["搭觀光列車","自駕公路旅行","騎自行車環城","遊輪旅行","搭渡輪跳島","乘船遊河"],["入住溫泉旅館","住海景飯店","品嚐地方料理","參加料理課","咖啡館巡禮","在小鎮慢旅行"]]},{"id":"landscape","category":"旅行","label":"自然風景","titles":["最想親眼看見的自然景觀","最想拍攝的自然風景","最想前往放空的自然景觀"],"blocks":[["雪山山脈","冰川湖泊","高山草原","峽谷","火山地形","森林步道"],["熱帶海灘","珊瑚礁海域","海岸懸崖","黑沙灘","潟湖","離島海灣"],["極光夜空","滿天星斗","日出雲海","沙漠夕陽","月光海面","雨後彩虹"],["櫻花林","楓葉森林","竹林","瀑布","花海","濕地"]]},{"id":"pets","category":"生活","label":"寵物","titles":["最想陪伴的寵物","理想中的寵物夥伴","最喜歡的寵物動物"],"blocks":[["柴犬","黃金獵犬","柯基","米克斯犬","貴賓犬","邊境牧羊犬"],["英國短毛貓","美國短毛貓","布偶貓","米克斯貓","緬因貓","暹羅貓"],["兔子","天竺鼠","倉鼠","龍貓","沙鼠","雪貂"],["虎皮鸚鵡","玄鳳鸚鵡","文鳥","金魚","鬥魚","豹紋守宮"]]},{"id":"weekend","category":"生活","label":"週末活動","titles":["最理想的週末安排","放假最想做的事","最能讓你充電的休閒活動"],"blocks":[["睡到自然醒","在家看電影","閱讀小說","整理房間","做料理","泡澡"],["逛街購物","看展覽","咖啡館放空","逛市集","看現場表演","與朋友聚餐"],["去健身房","騎自行車","打羽球","散步","游泳","郊外健行"],["拍攝照片","畫畫","玩桌遊","做手作","練樂器","學新語言"]]},{"id":"home","category":"生活","label":"居家空間","titles":["理想居家最重要的空間","夢想家中最想擁有的設施","最能提升生活品質的居家空間"],"blocks":[["採光良好的客廳","寬敞臥室","步入式衣帽間","獨立書房","雙人工作室","開放式廚房"],["景觀陽台","屋頂花園","室內植栽區","戶外露台","庭院","日光室"],["家庭劇院","音樂聆聽室","遊戲室","健身空間","手作工作室","閱讀角落"],["浴缸","大餐桌","中島吧台","咖啡吧","大型收納室","獨立洗衣間"]]},{"id":"hobbies","category":"生活","label":"興趣","titles":["最想培養的新興趣","最值得長期投入的興趣","最想在下班後學習的興趣"],"blocks":[["攝影","繪畫","水彩","陶藝","書法","木工"],["吉他","鋼琴","唱歌","舞蹈","作曲","配音"],["跑步","瑜伽","攀岩","游泳","重訓","騎自行車"],["烘焙","料理","園藝","旅行寫作","語言學習","剪輯影片"]]},{"id":"clothing","category":"生活","label":"穿搭風格","titles":["最喜歡的穿搭風格","最想嘗試的日常穿搭","最能代表個人風格的穿搭"],"blocks":[["極簡風","日系簡約","韓系簡約","北歐風","都會休閒","無性別風"],["美式復古","工裝風","軍裝風","街頭風","滑板風","復古運動風"],["Smart Casual","英倫紳士風","學院風","老錢風","法式休閒","商務休閒"],["戶外機能風","山系風","運動休閒","海島度假風","亞麻休閒風","都市機能風"]]},{"id":"design","category":"生活","label":"室內設計","titles":["最喜歡的室內設計風格","理想住宅裝潢風格","最想打造的居家氛圍"],"blocks":[["日式侘寂","日式無印","北歐簡約","現代極簡","奶油風","自然木質風"],["工業風","現代都會風","粗獷主義","復古工業","黑白極簡","現代奢華"],["法式古典","英式鄉村","美式復古","中古現代","Art Deco","新古典風"],["南洋風","地中海風","波希米亞風","峇里島風","現代東方風","自然有機風"]]},{"id":"movie","category":"娛樂","label":"電影類型","titles":["最喜歡的電影類型","週末電影之夜首選","最值得重複看的電影類型"],"blocks":[["科幻片","奇幻片","冒險片","災難片","超級英雄片","太空探索片"],["推理片","懸疑片","心理驚悚片","鬼怪恐怖片","怪獸片","犯罪片"],["愛情片","浪漫喜劇","家庭片","青春成長片","公路電影","劇情片"],["動畫片","紀錄片","音樂電影","傳記片","歷史片","武俠片"]]},{"id":"games","category":"娛樂","label":"遊戲類型","titles":["最喜歡的遊戲類型","最想投入一百小時的遊戲類型","最適合週末遊玩的遊戲類型"],"blocks":[["開放世界","動作冒險","角色扮演","魂系遊戲","平台跳躍","生存遊戲"],["回合制策略","即時戰略","戰棋遊戲","城市建設","經營模擬","塔防遊戲"],["益智解謎","推理遊戲","互動小說","音樂節奏","農場模擬","生活模擬"],["賽車遊戲","格鬥遊戲","運動遊戲","派對遊戲","合作冒險","競技射擊"]]},{"id":"music","category":"娛樂","label":"音樂風格","titles":["最喜歡的音樂風格","最想去聽的音樂現場","最適合放進日常播放清單的音樂"],"blocks":[["華語流行","日語流行","韓語流行","西洋流行","獨立流行","民謠"],["搖滾","另類搖滾","龐克搖滾","金屬樂","英倫搖滾","後搖滾"],["爵士","藍調","靈魂樂","R&B","放克","嘻哈"],["古典音樂","電影配樂","電子舞曲","Lo-fi","環境音樂","世界音樂"]]},{"id":"sports","category":"娛樂","label":"運動項目","titles":["最喜歡的運動","最想學會的運動","最想固定練習的運動"],"blocks":[["籃球","足球","排球","棒球","羽球","網球"],["跑步","游泳","自行車","健身重訓","瑜伽","皮拉提斯"],["攀岩","滑雪","滑板","衝浪","划船","健行"],["拳擊","跆拳道","柔道","射箭","擊劍","桌球"]]},{"id":"superpower","category":"想像","label":"超能力","titles":["如果只能擁有一種超能力","最想帶進日常生活的超能力","最想掌握一輩子的超能力"],"blocks":[["瞬間移動","飛行","隱形","穿牆","縮小身體","水下呼吸"],["暫停時間","預知未來","回溯短暫時間","快速學習","過目不忘","完美記憶"],["治癒傷口","與動物溝通","操控植物","淨化水源","製造光芒","改變天氣"],["念力移物","心靈感應","操控重力","創造分身","操控夢境","自由變換外貌"]]},{"id":"fantasy","category":"想像","label":"奇幻能力","titles":["奇幻冒險最想學會的魔法","最想成為擅長哪種魔法的角色","最想在奇幻世界使用的技能"],"blocks":[["火焰魔法","冰霜魔法","雷電魔法","風之魔法","水之魔法","大地魔法"],["治癒魔法","守護結界","光之魔法","淨化魔法","時間魔法","空間魔法"],["召喚精靈","與龍溝通","操控影子","植物魔法","符文魔法","幻象魔法"],["傳送法陣","鍊金術","魔法附魔","變形術","預言術","夢境魔法"]]},{"id":"futuretech","category":"想像","label":"未來科技","titles":["最期待普及的未來科技","未來生活最想擁有的科技","最能改變你生活的未來發明"],"blocks":[["家務機器人","自動駕駛汽車","即時語音翻譯眼鏡","智慧衣櫃","全自動料理機","智慧健康鏡"],["全息通訊","沉浸式虛擬旅行","觸覺虛擬實境","腦機介面輸入","個人數位助理","立體顯示器"],["太陽能智慧住宅","超高效電池","海水淡化設備","室內垂直農場","空氣淨化建築","零廢棄材料"],["高速磁浮列車","太空觀光","個人飛行載具","月球研究基地","無人配送系統","遠距機器人"]]},{"id":"dreamjob","category":"想像","label":"夢想職業","titles":["如果可以重新選擇職業","最想體驗一年的職業","最想探索的理想工作"],"blocks":[["服裝設計師","攝影師","電影導演","插畫家","音樂製作人","遊戲設計師"],["咖啡店老闆","旅遊作家","甜點師","花藝師","室內設計師","主廚"],["動物保育員","天文研究員","海洋研究員","博物館策展人","園藝師","自然導覽員"],["軟體開發者","產品設計師","建築師","教師","語言翻譯","品牌創業者"]]},{"id":"lifevalues","category":"人生","label":"人生價值","titles":["人生最重要的價值","最不想失去的人生價值","最想堅持一輩子的信念"],"blocks":[["自由","安全感","健康","經濟獨立","自我實現","內心平靜"],["親情","友情","愛情","信任","陪伴","歸屬感"],["成就感","創造力","好奇心","學習成長","冒險精神","獨立思考"],["公平","誠實","善良","尊重","責任感","同理心"]]},{"id":"relationship","category":"人生","label":"關係特質","titles":["一段關係最重要的特質","最欣賞伴侶的特質","最想與另一半共同維持的關係品質"],"blocks":[["互相信任","坦誠溝通","尊重界線","情緒穩定","願意傾聽","承擔責任"],["幽默感","共同興趣","生活默契","彼此欣賞","懂得鼓勵","浪漫感"],["忠誠","同理心","包容差異","互相支持","願意道歉","共同成長"],["保有個人空間","價值觀相近","財務觀念相近","時間安排契合","生活習慣相容","願意一起規劃未來"]]},{"id":"skills","category":"人生","label":"實用技能","titles":["最想立刻精通的技能","最值得長期練習的能力","最想帶進未來工作的技能"],"blocks":[["公開演說","寫作","談判","簡報設計","外語會話","教學表達"],["程式設計","資料分析","平面設計","影片剪輯","攝影","網站製作"],["理財規劃","時間管理","專案管理","問題解決","批判思考","資訊查證"],["烹飪","急救","修繕","縫紉","園藝","基礎水電"]]},{"id":"gifts","category":"生活","label":"禮物","titles":["最想收到的禮物","最有心意的生日禮物","最適合送給自己的禮物"],"blocks":[["手寫信","相片集","客製插畫","手作卡片","親手烘焙點心","紀念小物"],["香水","手錶","皮夾","包包","耳機","手鍊"],["演唱會門票","旅行住宿券","料理體驗課","陶藝課","按摩體驗券","攝影體驗"],["書籍","咖啡禮盒","茶葉禮盒","花束","室內盆栽","香氛蠟燭"]]},{"id":"nature","category":"生活","label":"季節與天氣","titles":["最喜歡的自然天氣","最能讓人放鬆的天氣氛圍","最想每天看見的自然景象"],"blocks":[["春日微風","櫻花飄落","春雨","清晨薄霧","雨後陽光","雨後彩虹"],["夏日晴空","午後雷陣雨","海邊微風","夏夜星空","夕陽晚霞","晴朗日出"],["秋日涼風","楓葉飄落","秋日晴空","金色夕陽","秋夜月光","秋季細雨"],["冬日初雪","暖冬陽光","飄雪夜晚","山間雲海","霜白清晨","靜謐雨夜"]]},{"id":"boardgame","category":"娛樂","label":"聚會活動","titles":["朋友聚會最想玩的活動","多人聚會首選娛樂","最適合和朋友一起玩的活動"],"blocks":[["桌遊","撲克牌","麻將","象棋","圍棋","益智拼圖"],["卡拉OK","電影馬拉松","劇本殺","密室逃脫","實境解謎","角色扮演"],["烤肉","火鍋聚餐","料理競賽","交換禮物","下午茶","野餐"],["保齡球","飛鏢","撞球","羽球","室內攀岩","迷你高爾夫"]]},
{"id":"hotpot","category":"美食","label":"火鍋配料","titles":["週末火鍋局，你會先下哪一樣？","如果只能選一種火鍋配料當主角？","最值得在火鍋最後一口留下的配料？"],"blocks":[["牛五花","豬梅花","雞腿肉","羊肉片","鯛魚片","鮮蝦"],["大陸妹","茼蒿","高麗菜","水蓮","青江菜","玉米筍"],["金針菇","杏鮑菇","鮮香菇","白蘿蔔","芋頭","南瓜"],["凍豆腐","百頁豆腐","豆皮","魚餃","蛋餃","花枝丸"]]},
{"id":"rainyday","category":"生活","label":"雨天安排","titles":["週末臨時下雨，哪個備案最想做？","如果要一個人消磨雨天的下午？","大雨取消行程，跟朋友改做什麼最開心？"],"blocks":[["在家烤餅乾","拼一幅拼圖","用投影機看電影","整理旅行相簿","泡茶讀短篇小說","把衣櫃重新配色"],["預約室內攀岩","去保齡球館","打桌球","試抱石體驗課","逛室內溜冰場","去游泳池"],["逛小型書展","去獨立電影院","到陶藝教室拉坯","逛設計選物店","預約咖啡杯測","坐在畫廊慢慢看畫"],["聽一場室內爵士演出","玩雙人合作遊戲","在家煮一鍋湯","組一套積木","學一小段舞","練習手沖咖啡"]]},
{"id":"railtrip","category":"旅行","label":"火車小旅行","titles":["想搭火車放空一天，哪種行程最吸引你？","如果旅程重點不是抵達，你會選哪一種鐵道體驗？","想帶朋友一起坐火車旅行，最期待哪段行程？"],"blocks":[["坐靠窗位看海","清晨搭車穿山","搭慢車一路看稻田","穿過雪地森林","沿河谷搭觀光列車","坐火車跨海看夕陽"],["下車去看海邊市集","在小站吃便當","去站前老街喝咖啡","逛沿線的鐵道博物館","到終點小鎮住一晚","在老車站拍底片"],["坐夜車聽歌看窗外","坐臥鋪列車跨夜","搭採光好的景觀車廂","選復古車廂短程體驗","乘小火車上山","搭長途列車讀一本書"],["找一條路線沿站散步","從車站租單車出發","在途中停靠兩個小鎮","把同一條線搭到終點","搭車去看日出","選冷門支線隨興探索"]]},
{"id":"festival","category":"娛樂","label":"音樂節體驗","titles":["第一次去音樂節，最不能錯過哪個體驗？","音樂節只能排一個重點，你會選什麼？","如果和朋友一起去音樂節，最期待哪個片刻？"],"blocks":[["看開場樂團","聽壓軸歌手","找小舞台看新人","聽不插電演出","看日落時段演出","在後排靜靜聽完整場"],["買樂團紀念品","和朋友拍底片合照","找一個舒服的草地座位","寫下當天最喜歡的歌","蒐集演出手冊","逛手作攤位"],["和朋友交換事前歌單","臨時走去沒聽過的舞台","排好跨舞台路線","留空檔認識同好","自己去聽冷門場次","跟朋友聽彼此推薦的歌手"],["看第一首歌全場一起唱","體驗夜間燈光秀","聽主唱講創作故事","期待樂團臨時合作","聽觀眾點唱安可曲","在舞台旁看樂手即興"]]},
{"id":"clothingdetail","category":"生活","label":"穿搭配件","titles":["同一套簡約穿搭只加一件配件，你會選哪個？","如果只能留一樣常用配件？","哪個配件最能讓你的日常穿搭更有個人風格？"],"blocks":[["薄框眼鏡","粗框眼鏡","飛行員墨鏡","圓框墨鏡","軟頂棒球帽","素色針織帽"],["細銀鍊","皮革腕錶","金屬腕錶","編織手環","素面戒指","小圈耳環"],["帆布托特包","皮革公事包","迷你斜背包","尼龍郵差包","抽繩背包","小型相機包"],["素色領巾","細版皮帶","寬版腰帶","胸針","羊毛圍巾","棉質方巾"]]},
{"id":"cozyroom","category":"生活","label":"房間氛圍","titles":["想讓房間晚上更舒服，你會先加哪個細節？","週末想改造房間，最想動手的是哪一項？","如果房間只能做一個小改變？"],"blocks":[["暖光檯燈","紙罩落地燈","可調光壁燈","櫃底間接燈","床頭閱讀燈","磨砂玻璃小夜燈"],["亞麻窗簾","短毛地毯","厚織靠枕","薄針織毯","素色床套","棉麻坐墊"],["桌角小植栽","乾燥枝條","木色托盤","陶瓷花器","相框牆","小尺寸掛畫"],["桌上藍牙喇叭","小型書架","木質收納箱","窗前閱讀椅","折疊邊桌","牆面洞洞板"]]},
{"id":"timecapsule","category":"想像","label":"時光膠囊","titles":["如果要留給十年後的自己，你會放進哪一件？","只准留一件紀念品，你想讓未來的自己想起什麼？","要用一件物品記住今年，你會選哪個？"],"blocks":[["一封親手寫的信","當年常翻的書","這一年最愛的歌單","日常口頭禪清單","一張家庭合照","朋友手寫的小紙條"],["一張電影票根","第一次獨旅的車票","住處附近的手繪地圖","常去咖啡館的杯套","演唱會手環","一張有郵戳的明信片"],["一張衣櫃穿搭照","常戴的戒指","舊鑰匙圈","工作桌的照片","最喜歡的手帳貼紙","已經用完的香水空瓶"],["三個未完成的願望","一份當年的生活帳單","朋友的推薦清單","一段自己錄的語音","一份家裡的食譜","一天的生活紀錄"]]},
{"id":"coffeeshop","category":"美食","label":"咖啡館點單","titles":["午後只點一杯咖啡，你會怎麼選？","第一次去一間陌生咖啡館，最想點哪杯？","如果整個月只能喝一種咖啡飲品？"],"blocks":[["濃縮咖啡","長黑咖啡","美式咖啡","冰滴咖啡","冷萃咖啡","單品手沖"],["拿鐵","平白咖啡","卡布奇諾","馥列白燕麥奶版","瑪奇朵","義式短笛拿鐵"],["黑糖拿鐵","榛果拿鐵","海鹽奶蓋咖啡","焦糖瑪奇朵","巧克力摩卡","椰奶拿鐵"],["濃縮通寧","西西里咖啡","橙皮冷萃","蜂蜜拿鐵","香草冰咖啡","肉桂拿鐵"]]}],[["male","娛樂","男明星","最有魅力的男明星|心中最喜歡的男明星|最想在螢幕上看到的男明星"],["female","娛樂","女明星","最有魅力的女明星|心中最喜歡的女明星|最想在螢幕上看到的女明星"],["msinger","娛樂","男歌手","最喜歡的男歌手|最想聽現場的男歌手|最想加入播放清單的男歌手"],["fsinger","娛樂","女歌手","最喜歡的女歌手|最想聽現場的女歌手|最想加入播放清單的女歌手"],["jay","娛樂","周杰倫歌曲","最喜歡的周杰倫歌曲|最想重聽的周杰倫歌曲|周杰倫歌曲必聽排行"],["jolin","娛樂","蔡依林歌曲","最喜歡的蔡依林歌曲|最想重聽的蔡依林歌曲|蔡依林歌曲必聽排行"],["alin","娛樂","A-Lin 歌曲","最喜歡的 A-Lin 歌曲|最想重聽的 A-Lin 歌曲|A-Lin 歌曲必聽排行"],["food","美食","料理","最喜歡的料理|今天最想吃的料理|最想推薦給朋友的料理"],["country","旅行","國家","最想旅行的國家|最想旅居一個月的國家|最想探索的國家"],["anime","娛樂","動漫","最喜歡的動漫|最想重新追看的動漫|最想推薦給朋友的動漫"]]);
