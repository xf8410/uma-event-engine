#!/usr/bin/env node
// 自己从官方 CDN story 提取事件标题/选项/分支，不抄小黑板仓库。
// 链路：root manifest -> Android -> story 分类 manifest -> storytimeline_<story_id> bundle
//       -> 自研解密（uma-cdn-decrypt）-> 只解析带 ChoiceDataList 的文本对象与带 Title 的主对象。
// 注意：选项奖励效果不在 story timeline 里（服务端下发），本工具不编效果。
// 用法: node extract_story_cdn.mjs --ids ids.txt --out story-choices.jsonl [--concurrency 12] [--limit N]
// ids.txt 每行一个 story_id；out 已存在的 story_id 自动跳过（断点续跑，只追加不覆盖）。
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const CDN_TOOLS = process.env.UMA_CDN_TOOLS ||
  new URL('../../uma-cdn-decrypt/tools/uma-cdn-decrypt.mjs', import.meta.url).pathname;
const { parseManifest, decryptBundle, unityfsInfo, extractNodeData } = await import(CDN_TOOLS);
const { resolveName } = require(new URL('../../uma-cdn-decrypt/upstream/uma-offline/tools/typedread.js', import.meta.url).pathname);

// 快速 TypeTree 读取：子节点索引按类型预计算一次（通用 readObject 每对象重扫，慢数倍）
const BASIC = {
  SInt8: [b => b.readInt8, 1], char: [b => b.readInt8, 1], UInt8: [b => b.readUInt8, 1],
  bool: [null, 1], SInt16: [b => b.readInt16LE, 2], short: [b => b.readInt16LE, 2],
  UInt16: [b => b.readUInt16LE, 2], 'unsigned short': [b => b.readUInt16LE, 2],
  SInt32: [b => b.readInt32LE, 4], int: [b => b.readInt32LE, 4],
  UInt32: [b => b.readUInt32LE, 4], 'unsigned int': [b => b.readUInt32LE, 4],
  SInt64: [null, 8], UInt64: [null, 8], FileSize: [null, 8],
  float: [b => b.readFloatLE, 4], double: [b => b.readDoubleLE, 8],
};
const childrenCache = new WeakMap();
function childrenOf(type) {
  let ch = childrenCache.get(type);
  if (ch) return ch;
  const nodes = type.nodes;
  ch = nodes.map((n, i) => {
    const out = [];
    for (let j = i + 1; j < nodes.length; j++) {
      if (nodes[j].level <= n.level) break;
      if (nodes[j].level === n.level + 1) out.push(j);
    }
    return out;
  });
  // 类型名/字段名公共字符串先解析好，避免热路径重复查表
  type.resolved = nodes.map(n => ({ type: resolveName(n.type), name: resolveName(n.name) }));
  childrenCache.set(type, ch);
  return ch;
}
function readFast(buf, pos, type, idx) {
  const nodes = type.nodes, node = nodes[idx], t = type.resolved[idx].type;
  const ch = childrenCache.get(type);
  let p = pos, value;
  if (t === 'string') {
    const n = buf.readInt32LE(p); p += 4;
    value = buf.toString('utf8', p, p + n); p = (p + n + 3) & ~3;
  } else if (t === 'Array') {
    const n = buf.readInt32LE(p); p += 4;
    const kids = ch[idx];
    const elem = kids.length >= 2 ? kids[1] : kids[0];
    value = [];
    for (let i = 0; i < n; i++) { const r = readFast(buf, p, type, elem); value.push(r.value); p = r.pos; }
  } else if (BASIC[t]) {
    const [fn, sz] = BASIC[t];
    value = t === 'bool' ? buf.readUInt8(p) !== 0
      : sz === 8 ? Number(buf.readBigInt64LE(p)) : fn(buf).call(buf, p);
    p += sz;
  } else if (t === 'TypelessData') {
    const n = buf.readInt32LE(p); p += 4;
    value = buf.subarray(p, p + n); p = (p + n + 3) & ~3;
  } else {
    const kids = ch[idx];
    if (!kids.length) { const sz = node.size > 0 ? node.size : 0; value = buf.subarray(p, p + sz); p += sz; }
    else {
      value = {};
      for (const k of kids) { const r = readFast(buf, p, type, k); value[type.resolved[k].name] = r.value; p = r.pos; }
    }
  }
  if (node.meta & 0x4000) p = (p + 3) & ~3;
  return { value, pos: p };
}

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const idsFile = opt('--ids'), outFile = opt('--out');
const concurrency = Number(opt('--concurrency', '12'));
const limit = Number(opt('--limit', '0'));
if (!idsFile || !outFile) { console.error('需要 --ids 与 --out'); process.exit(2); }

const MANIFEST_BASE = 'https://prd-storage-app-umamusume.akamaized.net/dl/resources/Manifest';
const BUNDLE_BASE = 'https://prd-storage-game-umamusume.akamaized.net/dl/resources/Android/assetbundles';
const ROOT_HASH = 'ZQFWDCIVBSFX3CQRW6QLC2SY7BCYN6N5';
const UA = { 'User-Agent': 'UnityPlayer/2022.3.62f3' };

async function fetchBuf(url) {
  for (let a = 0; ; a++) {
    try {
      const r = await fetch(url, { headers: UA });
      if (r.status === 429) throw Object.assign(new Error('HTTP 429'), { fatal: true });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return Buffer.from(await r.arrayBuffer());
    } catch (e) {
      if (e.fatal || a >= 2) throw e;
      await new Promise(s => setTimeout(s, 1000 * (a + 1)));
    }
  }
}
const manifestUrl = h => `${MANIFEST_BASE}/${h.slice(0, 2)}/${h}`;

async function storyManifest() {
  const root = parseManifest(await fetchBuf(manifestUrl(ROOT_HASH)), { full: false }).rows;
  const android = root.find(r => r.name === 'Android');
  const cats = parseManifest(await fetchBuf(manifestUrl(android.hash)), { full: false }).rows;
  const story = cats.find(r => r.name === 'story');
  const rows = parseManifest(await fetchBuf(manifestUrl(story.hash))).rows;
  console.error(`story manifest rows=${rows.length}`);
  return new Map(rows.map(r => [r.name, r]));
}

// ---- SerializedFile 类型树/对象表（与 extract-param.mjs 同源自研解析）----
const align4 = p => (p + 3) & ~3;
function parseTypes(b) {
  let p = 48; while (p < b.length && b[p] !== 0) p++; p++;
  p += 4; const typeTreeEnabled = b[p++] !== 0;
  const typeCount = b.readUInt32LE(p); p += 4;
  const types = [];
  for (let t = 0; t < typeCount; t++) {
    const classId = b.readUInt32LE(p); p += 4; p += 1;
    const si = b.readInt16LE(p); p += 2; p += si >= 0 ? 32 : 16;
    const nc = b.readUInt32LE(p); p += 4;
    const ss = b.readUInt32LE(p); p += 4;
    const raw = [];
    for (let n = 0; n < nc; n++, p += 32)
      raw.push({ level: b[p + 2], typeOff: b.readUInt32LE(p + 4), nameOff: b.readUInt32LE(p + 8),
                 size: b.readInt32LE(p + 12), meta: b.readUInt32LE(p + 20) });
    const strBuf = b.subarray(p, p + ss); p += ss + 4;
    const getStr = off => {
      const v = off >>> 0;
      if (v & 0x80000000) return '#c' + (v & 0x7fffffff);
      if (v >= strBuf.length) return '?';
      let e = v; while (e < strBuf.length && strBuf[e] !== 0) e++;
      return strBuf.subarray(v, e).toString();
    };
    types.push({ classId, nodes: raw.map(n => ({ level: n.level, type: getStr(n.typeOff),
      name: getStr(n.nameOff), size: n.size, meta: n.meta })) });
  }
  return { typeTreeEnabled, types, treeEnd: p };
}
function parseObjects(b, treeEnd) {
  const count = b.readUInt32LE(treeEnd);
  const recs = []; let p = treeEnd + 4;
  for (let i = 0; i < count; i++) {
    p = align4(p);
    recs.push({ byteStart: Number(b.readBigInt64LE(p + 8)), byteSize: b.readUInt32LE(p + 16),
                typeID: b.readUInt32LE(p + 20) });
    p += 24;
  }
  const base = b.length - Math.max(...recs.map(r => r.byteStart + r.byteSize));
  for (const r of recs) r.off = base + r.byteStart;
  return recs;
}

function extractStory(decBuf) {
  const info = unityfsInfo(decBuf);
  const node = extractNodeData(decBuf, info).find(n => !n.path.endsWith('.resS'));
  const sf = Buffer.from(node.data);
  const { types, treeEnd } = parseTypes(sf);
  const recs = parseObjects(sf, treeEnd);
  let title = '', storyIdInBundle = '', lines = 0;
  const prompts = [];
  for (const r of recs) {
    const t = types[r.typeID];
    if (!t) continue;
    const names = t.nodes.map(n => n.name);
    const isText = names.includes('ChoiceDataList');
    const isMain = names.includes('Title') && names.includes('StoryId');
    if (!isText && !isMain) continue;
    childrenOf(t);
    const obj = readFast(sf, r.off, t, 0).value;
    if (isMain) { title = obj.Title || ''; storyIdInBundle = obj.StoryId || ''; continue; }
    lines++;
    const choices = (obj.ChoiceDataList?.Array || []).map(c => ({
      text: c.Text, next_block: c.NextBlock,
      difference_type: c.DifferenceType, difference_flag: c.DifferenceFlag,
    }));
    if (choices.length) prompts.push({
      speaker: obj.Name || '', prompt: obj.Text || '', next_block: obj.NextBlock,
      difference_type: obj.DifferenceType, difference_flag: obj.DifferenceFlag, choices,
    });
  }
  return { title, story_id_in_bundle: storyIdInBundle, text_lines: lines, prompts };
}

const man = await storyManifest();
const byId = new Map();
for (const r of man.values()) {
  const m = r.name.match(/\/storytimeline_(\d+)$/);
  if (m) byId.set(Number(m[1]), r);
}
let ids = fs.readFileSync(idsFile, 'utf8').split(/\s+/).filter(Boolean).map(Number);
const done = new Set();
if (fs.existsSync(outFile))
  for (const line of fs.readFileSync(outFile, 'utf8').split('\n'))
    if (line.trim()) { try { const r = JSON.parse(line); if (!r.error) done.add(r.story_id); } catch {} }
ids = ids.filter(id => !done.has(id));
if (limit) ids = ids.slice(0, limit);
console.error(`todo=${ids.length} done=${done.size} concurrency=${concurrency}`);

const out = fs.createWriteStream(outFile, { flags: 'a' });
let idx = 0, ok = 0, fail = 0, bytes = 0;
async function worker() {
  while (idx < ids.length) {
    const id = ids[idx++];
    const r = byId.get(id);
    try {
      if (!r) throw new Error('manifest 无此 storytimeline');
      const raw = await fetchBuf(`${BUNDLE_BASE}/${r.hash.slice(0, 2)}/${r.hash}`);
      if (raw.length !== r.size) throw new Error(`size ${raw.length} != ${r.size}`);
      bytes += raw.length;
      const { data } = decryptBundle(raw, r.key);
      const ex = extractStory(data);
      out.write(JSON.stringify({ story_id: id, bundle_name: r.name, bundle_size: r.size,
        source: 'CDN story timeline 自提取', ...ex }) + '\n');
      ok++;
    } catch (e) {
      fail++;
      out.write(JSON.stringify({ story_id: id, error: e.message }) + '\n');
      if (e.fatal) { console.error('429 硬停'); process.exit(3); }
    }
    if ((ok + fail) % 500 === 0) console.error(`progress ${ok + fail}/${ids.length} ok=${ok} fail=${fail} MB=${(bytes / 1048576).toFixed(1)}`);
  }
}
await Promise.all(Array.from({ length: concurrency }, worker));
out.end();
console.error(`done ok=${ok} fail=${fail} MB=${(bytes / 1048576).toFixed(1)}`);
