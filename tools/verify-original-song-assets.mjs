/** Validate exact, independently drawn art in the website being packaged. */
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import vm from "node:vm";
const [mapPath, siteDir, manifestPath] = process.argv.slice(2);
const read = file => readFileSync(file, "utf8");
const html = read(join(siteDir, "index.html"));
const sw = read(join(siteDir, "sw.js"));
if (!html.includes('<script src="./smart-engine.js"></script>') ||
    !sw.includes("'./smart-engine.js'")) throw Error("Site is missing the offline artwork script.");
const src = read(join(siteDir, "smart-engine.js"));
const exactRenderer = src.match(/\bconst originalSongArt=(\{[\s\S]*?\n \});[\s\S]*?(?=\n const oldArt)/);
if (!exactRenderer || !src.includes("const original=pickOriginalSongImage(t,name,topic);if(original)return original;")) {
  throw Error("Site does not render the dedicated original artwork.");
}
const norm = value => String(value).normalize("NFKC").trim().toLowerCase();
const sandbox = {
  norm, artType: t => t.id, mediaLocal: {}, mediaKey: (t,n) => t.id + "|" + norm(n),
  safeData: () => false, escSmart: value => String(value).replaceAll("&","&amp;")
    .replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;")
};
vm.runInNewContext(exactRenderer[0], sandbox, {timeout: 500});
const {entries} = JSON.parse(read(mapPath));
const catalog = JSON.parse(read(new URL("./image-plan.json", import.meta.url)));
const manifest = JSON.parse(read(manifestPath));
if (!manifest || Array.isArray(manifest) || !Object.keys(manifest).length) throw Error("No reviewed original art.");
const seen = new Set(), output = [];
for (const [key, review] of Object.entries(manifest)) {
  const row = entries[key];
  const option = catalog.find(r => r.key === key);
  const evidence = new URL(review.trackEvidence);
  if (option?.type !== "song" || option.disabled || !row || row.id !== option.id || row.topic !== option.topic ||
      key !== row.topic + "|" + norm(row.name) || review.catalogId !== row.id ||
      review.credit !== "PICK 原創插圖" || !["www.youtube.com","www.alin920.com"].includes(evidence.hostname) ||
      evidence.protocol !== "https:" || evidence.username || evidence.password || evidence.port) {
    throw Error("Unmatched original art evidence: " + key);
  }
  const svg = sandbox.pickOriginalSongImage({id: row.topic}, row.name, false);
  if (!svg.startsWith('<svg data-pick-art="original-song"') || !svg.includes("原創插圖，非官方封面") ||
      !svg.includes(">原創插圖</text>") || /(?:href\s*=|src\s*=|url\(|<\s*(?:image|script|foreignObject|style)\b|\bon\w+\s*=)/i.test(svg) ||
      createHash("sha256").update(svg).digest("hex") !== review.artSha256 ||
      seen.has(review.artSha256)) {
    throw Error("Original artwork missing, changed, mislabeled, duplicated or not offline: " + key);
  }
  seen.add(review.artSha256);
  // The presence of an unreviewed external image still blocks release. Local art never grants it permission.
  if (!row.url) output.push(key);
}
console.log(JSON.stringify(output));
