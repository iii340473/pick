import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const read = p => readFileSync(new URL('../'+p, import.meta.url), 'utf8');
const source = read('smart-engine.js');
const html = read('index.html');
const marker = source.indexOf('})(function makeEngine');
assert.ok(marker >= 0);
let args;
vm.runInNewContext('capture'+source.slice(marker+2), {capture: (...v)=>{args=v}});
const [factory, added, info] = args;
const presets = JSON.parse(html.match(/^const PRESETS=(.*);$/m)[1]);
const groups = [...info.map(([id,category,label,titles])=>({id,category,label,titles:titles.split('|'),blocks:[presets.find(p=>p.id===id).pool]})), ...added];
const seeded = () => {let x=12345;return ()=>((x=(Math.imul(x,1664525)+1013904223)>>>0)/4294967296)};
test('all topic groups generate valid, distinct 16-option drafts', ()=>{
 const engine=factory(groups,seeded());
 let recent=[], n=0;
 for(const g of groups) for(let j=0;j<130;j++){
  const d=engine.generate({groupId:g.id,recent});
  assert.ok(d,g.id);assert.equal(d.groupId,g.id);assert.equal(d.category,g.category);
  assert.ok(g.titles.includes(d.title));assert.equal(d.options.length,16);
  assert.equal(new Set(d.options.map(v=>v.normalize('NFKC').trim().toLowerCase())).size,16);
  assert.ok(d.options.every(v=>g.blocks.flat().includes(v)));
  assert.ok(!recent.some(a=>a.signature===d.signature));
  recent=[d,...recent].slice(0,40);n++;
 }
 assert.equal(n,groups.length*130);
 assert.ok(groups.length>=48);
});
test('category filter and invalid group handling',()=>{
 const engine=factory(groups,seeded());
 for(const category of new Set(groups.map(g=>g.category)))for(let i=0;i<20;i++)assert.equal(engine.generate({category}).category,category);
 assert.equal(engine.generate({groupId:'__invalid__'}),null);
});
test('random exploration excludes the three most recent groups',()=>{
 const engine=factory(groups,seeded());let recent=[];
 for(let i=0;i<150;i++){const d=engine.generate({recent});assert.ok(!recent.slice(0,3).some(r=>r.groupId===d.groupId));recent=[d,...recent].slice(0,40)}
});
test('HTML, service worker and Pages package include the smart engine',()=>{
 assert.match(html,/<script src="\.\/smart-engine\.js"><\/script>/);
 assert.ok(read('sw.js').includes("'./smart-engine.js'"));
 assert.match(read('.github/workflows/pick-pages.yml'),/cp index\.html[^\n]*smart-engine\.js[^\n]*_site\//);
});
test('repeated requests favor a different lineup instead of just a different order',()=>{
 const group=added.find(g=>g.id==='drinks');
 const rng=seeded();
 const engine=factory([group],rng);
 let recent=[];
 for(let i=0;i<25;i++){
  const draft=engine.generate({groupId:group.id,recent});
  if(recent.length){
   const overlap=draft.options.filter(x=>recent[0].options.includes(x)).length;
   assert.ok(overlap<=12, 'four or more distinct options versus the last lineup');
  }
  recent=[draft,...recent];
 }
});
test('dedicated song illustrations are offline, labeled and preserve a user-uploaded image',()=>{
 const matched=source.match(/\bconst originalSongArt=(\{[\s\S]*?\n \});[\s\S]*?(?=\n const oldArt)/);
 assert.ok(matched);
 const sandbox={
  norm:x=>String(x).normalize('NFKC').trim().toLowerCase(),
  artType:t=>t.id, findGroup:t=>({id:t.group}),
  safeData:x=>x==='custom', mediaLocal:{}, mediaKey:(t,n)=>t.id+'|'+n,
  escSmart:x=>String(x).replace(/&/g,'&amp;').replace(/"/g,'&quot;')
 };
 vm.runInNewContext(matched[0],sandbox);
 const direct=sandbox.pickOriginalSongImage({id:'jay'},'發如雪',false);
 assert.match(direct,/data-pick-art="original-song"/);
 assert.match(direct,/原創插圖，非官方封面：發如雪/);
 assert.doesNotMatch(direct,/href=|src=|https?:\/\//);
 assert.notEqual(direct,sandbox.pickOriginalSongImage({id:'jay'},'軌跡',false));
 assert.equal(sandbox.pickOriginalSongImage({id:'smart-jay-0-example',group:'jay'},'發如雪',false),direct);
 assert.equal(sandbox.pickOriginalSongImage({id:'jay'},'不在題庫',false),'');
 assert.equal(sandbox.pickOriginalSongImage({id:'jay'},'發如雪',true),'');
 sandbox.mediaLocal['jay|發如雪']='custom';
 assert.equal(sandbox.pickOriginalSongImage({id:'jay'},'發如雪',false),'');
});
test('family scenarios preserve concrete, varied choices',()=>{
 const family=added.filter(g=>g.category==='親友神選擇');
 assert.equal(family.length,6);
 const e=factory(groups,seeded()), rng=factory(family,seeded());
 assert.deepEqual([...new Set(family.flatMap(g=>g.blocks.flat()))].length,192);
 for(const g of family){
  assert.equal(g.titles.length,2);
  assert.ok(g.titles.every(t=>t.endsWith('？')));
  assert.deepEqual(Array.from(g.blocks,b=>b.length),[8,8,8,8]);
  assert.ok(g.blocks.flat().every(x=>x.length>=4&&x.length<=26));
  const first=e.generate({groupId:g.id}), next=e.generate({groupId:g.id,recent:[first]});
  assert.ok(first.options.every(x=>g.blocks.flat().includes(x)));
  assert.notEqual(first.signature,next.signature);
  assert.ok(g.blocks.every(b=>b.some(x=>first.options.includes(x))));
 }
 const first=rng.generate({category:'親友神選擇'});
 assert.equal(first.category,'親友神選擇');
 assert.ok(!family.some(g=>g.id==='hotpot'));
 assert.equal(e.generate({groupId:'hotpot'}).category,'美食');
});

test('life topics are the default: same-size pools, concrete choices, explicit tradeoffs',()=>{
 assert.match(source,/const defaultCategory="生活有梗"/);
 const life=added.filter(g=>g.category==='生活有梗');
 assert.deepEqual(Array.from(life,g=>g.label),[
  '職場上最討厭的同事行為','超能力二選一','超強能力但有副作用','男友加分特質'
 ]);
 assert.equal(new Set(life.flatMap(g=>g.blocks.flat())).size,128);
 const e=factory(groups,seeded());
 for(const g of life){
  assert.deepEqual(Array.from(g.blocks,b=>b.length),[8,8,8,8]);
  assert.ok(g.blocks.flat().every(x=>x.length>=4&&x.length<=23));
  if(g.id==='life-power-cost')assert.ok(g.blocks.flat().every(x=>x.split('｜').length===2 && x.split('｜').every(Boolean)));
  const d=e.generate({groupId:g.id}),another=e.generate({groupId:g.id,recent:[d]});
  assert.equal(d.options.length,16);
  assert.ok(d.options.every(x=>g.blocks.flat().includes(x)));
  assert.notEqual(d.signature,another.signature);
  assert.ok(d.options.filter(x=>another.options.includes(x)).length<=10);
 }
});
