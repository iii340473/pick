/* Count dedicated catalog-media matches for added Smart Engine slots, not fallback art. */
import {readFileSync, writeFileSync} from "node:fs";
import {resolve} from "node:path";
import vm from "node:vm";

const [audit, output] = process.argv.slice(2);
if (!audit || !output) throw new Error("Usage: node tools/smart-image-coverage.mjs IMAGE_MAP OUTPUT");
const home = new URL("..", import.meta.url);
const source = readFileSync(new URL("smart-engine.js", home), "utf8");
const marker = source.indexOf("})(function makeEngine");
if (marker < 0) throw new Error("Smart Engine group definitions not found");
let added;
vm.runInNewContext("capture" + source.slice(marker + 2), {
 capture: (_factory, data) => { added = data; }
}, {timeout: 1500});
if (!Array.isArray(added) || !added.length) throw new Error("Empty Smart Engine catalog");
const {entries} = JSON.parse(readFileSync(resolve(audit), "utf8"));
const key = v => v.normalize("NFKC").trim().toLocaleLowerCase().replace(/[\p{P}\p{Z}\s]/gu, "");
const food = new Map();
for (const row of Object.values(entries)) {
 if (row.topic !== "food") continue;
 const k = key(row.name);
 if (!food.has(k)) food.set(k, row);
}
const groups = added.map(group => {
 const names = new Set(group.blocks.flat().map(key));
 let matchedNative = 0, matchedRemoteChecked = 0;
 if (group.category === "美食") {
  for (const name of names) {
   const candidate = food.get(name);
   if (candidate?.kind === "illustration" || candidate?.kind === "flag") matchedNative++;
   else if (candidate?.url && candidate.http_check === "image_response_ok") matchedRemoteChecked++;
  }
 }
 return {id:group.id, category:group.category, options:names.size,
  exactCompatibleNative:matchedNative, exactCompatibleRemoteChecked:matchedRemoteChecked,
  withoutExactCompatibleCatalogMedia:names.size - matchedNative - matchedRemoteChecked};
});
const totals = Object.fromEntries(Object.keys(groups[0]).slice(2)
 .map(field=>[field,groups.reduce((sum,row)=>sum+row[field],0)]));
const result = {scope:"Smart Engine added groups only; counts are per-group option slots, excluding generic fallback art and old catalog presets", ...totals, groups};
writeFileSync(resolve(output), JSON.stringify(result,null,2)+"\n");
console.log(JSON.stringify({...totals, groups:groups.length}));
