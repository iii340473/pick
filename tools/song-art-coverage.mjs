import { readFileSync, writeFileSync } from "node:fs";
import vm from "node:vm";
const [mapPath, output] = process.argv.slice(2);
if (!mapPath || !output) throw new Error("Usage: node tools/song-art-coverage.mjs IMAGE_MAP OUTPUT");
const src = readFileSync(new URL("../smart-engine.js", import.meta.url), "utf8");
const data = src.match(/\bconst originalSongArt=(\{[\s\S]*?\n \});/);
if (!data) throw new Error("No curated original song art data");
const images = vm.runInNewContext("(" + data[1] + ")", {}, {timeout:1000});
const {entries} = JSON.parse(readFileSync(mapPath, "utf8"));
const cards = Object.entries(images).flatMap(([topic, titles]) => Object.keys(titles).map(title => {
 const k = topic + "|" + title.normalize("NFKC").trim().toLowerCase();
 const row = entries[k];
 if (!row || row.topic !== topic) throw new Error("Unmatched dedicated artwork: " + k);
 return {id:row.id, topic, title, originalArt:true, officialCoverMissing:!row.url};
}));
const summary = {dedicatedOriginalSongArtwork:cards.length,
  withNoOfficialCoverUrl:cards.filter(x=>x.officialCoverMissing).length,
  scope:"Explicitly labeled original illustrations, counted separately from official cover URLs", cards};
writeFileSync(output, JSON.stringify(summary,null,2)+"\n");
console.log(JSON.stringify({...summary,cards:undefined}));
