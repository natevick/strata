import fs from 'node:fs';
const [dir, tip, ...needles] = process.argv.slice(2);
const name = fs.readdirSync(`${dir}/objects/pack`).find(f => f.endsWith('.idx')).slice(0, -4);
const idx = fs.readFileSync(`${dir}/objects/pack/${name}.idx`), pack = fs.readFileSync(`${dir}/objects/pack/${name}.pack`);
const mod = await WebAssembly.compile(fs.readFileSync('strata.wasm'));
console.log('imports', WebAssembly.Module.imports(mod), 'exports', WebAssembly.Module.exports(mod).map(e => e.name).join(' '));
const e = (await WebAssembly.instantiate(mod, {})).exports;
e.__wasm_call_ctors?.();
const put = b => { const p = e.blood_alloc(b.length || 1, 16) >>> 0; if (!p) throw Error('memory'); new Uint8Array(e.memory.buffer).set(b, p); return [p, b.length]; };
const I = put(idx), P = put(pack), T = put(Buffer.from(tip, 'hex')), out = put(new Uint8Array(24e6)), none = put(new Uint8Array(1));
let t = performance.now();
const n = e.strata_call(0, ...I, ...P, ...T, ...none, ...out) >>> 0;
console.log('index', n, 'bytes', Math.round(performance.now() - t), 'ms', 'memory', e.memory.buffer.byteLength / 1e6);
const X = put(new Uint8Array(e.memory.buffer, out[0], n).slice());
for (const s of needles) {
  const q = put(Buffer.from(s));
  t = performance.now();
  const m = e.strata_call(1, ...I, ...P, ...X, ...q, ...out) >>> 0;
  const got = JSON.parse(Buffer.from(new Uint8Array(e.memory.buffer, out[0], m)).toString());
  console.log(s, got.length, 'commits', (performance.now() - t).toFixed(1), 'ms', got.at(-1)?.date, got.at(-1)?.subject, got.at(-1)?.files[0]?.lines);
}
