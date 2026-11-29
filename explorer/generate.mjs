#!/usr/bin/env node
/**
 * Animated "file explorer" profile card → explorer.svg
 *
 * Renders a VS Code-style explorer tree as a self-contained SVG with pure-CSS
 * frame animation (GitHub READMEs don't run JS but do play CSS animations in
 * SVG images). Edit TREE / SCRIPT below, then run:  node explorer/generate.mjs
 */
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

/* ── Content ───────────────────────────────────────────────────────────── */

// kind: dir | file. dot: bullet color key. note: dim right-hand annotation.
// mod: shows an orange "M" and orange filename. info: status-bar text when selected.
const TREE = {
  name: "shaneso/",
  kind: "dir",
  children: [
    {
      name: "about/",
      kind: "dir",
      children: [
        { name: "whoami.txt", dot: "txt", note: "Shane So", info: "Shane So" },
        { name: "education.md", dot: "md", note: "CS @ SFU", mod: true, info: "Computing Science · Simon Fraser University" },
      ],
    },
    {
      name: "experience/",
      kind: "dir",
      children: [
        { name: "airob-lab.log", dot: "log", note: "AIRob Lab", info: "Research Assistant · AIRob Lab" },
        { name: "sfu-rocketry.log", dot: "log", note: "SFU Rocketry", info: "Software Developer · SFU Rocketry" },
        { name: "nrc.log", dot: "log", note: "National Research Council Canada", info: "SWE Intern · NRC Canada" },
      ],
    },
    {
      name: "interests/",
      kind: "dir",
      children: [
        { name: "systems-programming", dot: "bin", info: "interest" },
        { name: "software-security", dot: "bin", info: "interest" },
        { name: "networking", dot: "bin", info: "interest" },
        { name: "service-infrastructure", dot: "bin", info: "interest" },
      ],
    },
    {
      name: "languages/",
      kind: "dir",
      children: [
        { name: "main.c", dot: "c", note: "C", info: "C" },
        { name: "main.cpp", dot: "cpp", note: "C++", info: "C++" },
        { name: "boot.s", dot: "asm", note: "x86-asm", info: "x86 Assembly" },
      ],
    },
    { name: "README.md", dot: "md", mod: true, info: "Markdown" },
    { name: "website.url", dot: "url", note: "shaneso.com", mod: true, info: "https://shaneso.com" },
  ],
};

const HEADER = { title: "EXPLORER", project: "shaneso", branch: "main", changes: "3 changes" };

// Animation script: [action, arg, holdSeconds]
//   go <path>      move the cursor to a row
//   open <path>    expand a folder (cursor stays)
//   close <path>   collapse a folder (cursor stays)
const SCRIPT = [
  ["go", "shaneso/", 1.2],
  ["go", "about/", 0.6],
  ["go", "about/whoami.txt", 1.1],
  ["go", "about/education.md", 1.1],
  ["go", "experience/", 0.6],
  ["open", "experience/", 0.5],
  ["go", "experience/airob-lab.log", 0.8],
  ["go", "experience/sfu-rocketry.log", 0.8],
  ["go", "experience/nrc.log", 1.0],
  ["go", "interests/", 0.6],
  ["open", "interests/", 0.5],
  ["go", "interests/systems-programming", 0.45],
  ["go", "interests/software-security", 0.45],
  ["go", "interests/networking", 0.45],
  ["go", "interests/service-infrastructure", 0.7],
  ["go", "languages/", 0.6],
  ["open", "languages/", 0.5],
  ["go", "languages/main.c", 0.6],
  ["go", "languages/main.cpp", 0.6],
  ["go", "languages/boot.s", 0.9],
  ["go", "README.md", 0.6],
  ["go", "website.url", 4.5],
  ["go", "languages/", 0.45],
  ["close", "languages/", 0.4],
  ["go", "interests/", 0.4],
  ["close", "interests/", 0.4],
  ["go", "experience/", 0.4],
  ["close", "experience/", 0.4],
  ["go", "about/", 0.4],
];
const INITIAL_OPEN = ["shaneso/", "about/"];
const STATIC_FRAME = { open: ["shaneso/", "about/", "experience/", "interests/", "languages/"], cursor: "website.url" };

/* ── Look ──────────────────────────────────────────────────────────────── */

const COLORS = {
  bg: "#0a0c10",
  border: "#3d444d",
  rule: "#262c34",
  dim: "#7d8590",
  text: "#e6edf3",
  dir: "#79b8ff",
  orange: "#f0883e",
  purple: "#c297ff",
  cursor: "#79b8ff",
  line: "#3d444d",
  dot: { txt: "#e6edf3", md: "#e6edf3", log: "#8b949e", bin: "#56d4dd", c: "#79b8ff", cpp: "#f778ba", asm: "#d2a8ff", url: "#f0883e" },
};
const FS = 14; // font size
const CW = FS * 0.6; // monospace advance
const LH = 21; // row height
const PAD = 18;
const W = 760;
const TREE_ROWS = 20; // rows of space reserved for the tree
const FONT = `ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", "DejaVu Sans Mono", monospace`;

/* ── Tree model ────────────────────────────────────────────────────────── */

function index(node, prefix = "", depth = 0, parent = null, out = []) {
  const path = depth === 0 ? node.name : prefix + node.name;
  const n = { ...node, kind: node.kind ?? "file", path, depth, parent };
  out.push(n);
  n.kids = (node.children ?? []).map((c) => index(c, depth === 0 ? "" : path, depth + 1, n, out).self);
  return { self: n, all: out };
}
const { self: ROOT, all: ALL } = index(TREE);
const byPath = Object.fromEntries(ALL.map((n) => [n.path, n]));
for (const n of ALL) for (const [i, k] of n.kids.entries()) k.last = i === n.kids.length - 1;

function visible(open) {
  const rows = [];
  const walk = (n) => {
    rows.push(n);
    if (n.kind === "dir" && open.has(n.path)) n.kids.forEach(walk);
  };
  walk(ROOT);
  return rows;
}

/* ── Rendering ─────────────────────────────────────────────────────────── */

const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const TOP = 74; // y of first tree row baseline area
const FOOT_Y = TOP + TREE_ROWS * LH + 14;
const H = FOOT_Y + 46;
const X0 = PAD + 2 * CW + 6; // x of root glyph (room for cursor marker)
const IND = 3 * CW; // indent per depth
const MARKERS = ["::", ":•", "••", "•:"];

function text(x, y, s, fill, extra = "") {
  return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" fill="${fill}"${extra}>${esc(s)}</text>`;
}

function renderFrame(open, cursorPath, frameNo) {
  const rows = visible(open);
  const ci = rows.findIndex((r) => r.path === cursorPath);
  const out = [];
  const rowY = (i) => TOP + i * LH; // top of row i
  const base = (i) => rowY(i) + LH / 2 + FS * 0.35;
  const gx = (d) => X0 + d * IND; // glyph x for depth d

  // cursor highlight: dotted band + marker
  if (ci >= 0) {
    out.push(`<rect x="${PAD - 4}" y="${rowY(ci) + 1}" width="${W - 2 * PAD + 8}" height="${LH - 2}" fill="url(#dots)"/>`);
    out.push(text(PAD - 2, base(ci), MARKERS[frameNo % MARKERS.length], COLORS.cursor, ' font-weight="700"'));
  }

  // connectors
  rows.forEach((r, i) => {
    if (r.kind !== "dir" || !open.has(r.path) || !r.kids.length) return;
    const lastKid = r.kids[r.kids.length - 1];
    const li = rows.indexOf(lastKid);
    const vx = gx(r.depth) + CW * 0.5;
    out.push(`<path d="M${vx.toFixed(1)} ${rowY(i) + LH - 3}V${(rowY(li) + LH / 2).toFixed(1)}" stroke="${COLORS.line}" fill="none"/>`);
    r.kids.forEach((k) => {
      const ki = rows.indexOf(k);
      const y = rowY(ki) + LH / 2;
      out.push(`<path d="M${vx.toFixed(1)} ${y.toFixed(1)}H${(gx(k.depth) - 5).toFixed(1)}" stroke="${COLORS.line}" fill="none"/>`);
    });
  });

  // rows
  rows.forEach((r, i) => {
    const y = base(i);
    const x = gx(r.depth);
    const sel = i === ci;
    if (r.kind === "dir") {
      out.push(text(x, y, open.has(r.path) ? "▼" : "▶", sel ? COLORS.text : COLORS.dim, ' font-size="11"'));
      out.push(text(x + 2 * CW, y, r.name, sel ? COLORS.text : COLORS.dir));
    } else {
      out.push(text(x + CW * 0.15, y, "•", COLORS.dot[r.dot] ?? COLORS.text));
      out.push(text(x + 2 * CW, y, r.name, r.mod ? COLORS.orange : COLORS.text));
      if (r.mod) out.push(text(W - PAD - 2, y, "M", COLORS.orange, ' text-anchor="end"'));
    }
    if (r.note) out.push(text(W - PAD - (r.mod ? 3.5 * CW : 2), y, r.note, COLORS.dim, ' text-anchor="end"'));
  });

  // status bar
  const cur = rows[ci] ?? ROOT;
  const fy = FOOT_Y + 28;
  const glyph = cur.kind === "dir" ? (open.has(cur.path) ? "▼" : "▶") : "•";
  out.push(text(PAD, fy, glyph, cur.kind === "dir" ? COLORS.text : COLORS.dot[cur.dot] ?? COLORS.text, cur.kind === "dir" ? ' font-size="11"' : ""));
  out.push(text(PAD + 2 * CW, fy, cur.name, COLORS.text));
  const info = cur.kind === "dir" ? `${cur.kids.length} items` : cur.info ?? "";
  out.push(text(W - PAD, fy, `${info}   ${ci + 1}/${rows.length}`, COLORS.dim, ' text-anchor="end" xml:space="preserve"'));
  return out.join("");
}

function chrome() {
  const titleW = HEADER.title.length * CW;
  const branch = `◆ ${HEADER.branch}`;
  const branchW = branch.length * CW;
  return [
    `<rect x="0.5" y="0.5" width="${W - 1}" height="${H - 1}" rx="10" fill="${COLORS.bg}"/>`,
    // frame with gaps for the title and branch
    `<path d="M${PAD + 6} 16H${PAD - 6}Q${PAD - 10} 16 ${PAD - 10} 20V${H - 14}Q${PAD - 10} ${H - 10} ${PAD - 6} ${H - 10}H${W - PAD + 6}Q${W - PAD + 10} ${H - 10} ${W - PAD + 10} ${H - 14}V20Q${W - PAD + 10} 16 ${W - PAD + 6} 16H${W - PAD - 2}" stroke="${COLORS.border}" fill="none"/>`,
    `<path d="M${PAD + 14 + titleW} 16H${W - PAD - 10 - branchW}" stroke="${COLORS.border}" fill="none"/>`,
    text(PAD + 10, 20.5, HEADER.title, COLORS.dim),
    text(W - PAD - 6, 20.5, branch, COLORS.purple, ' text-anchor="end"'),
    text(PAD, 42, HEADER.project, COLORS.text),
    text(W - PAD, 42, HEADER.changes, COLORS.orange, ' text-anchor="end"'),
    `<path d="M${PAD - 4} 56H${W - PAD + 4}" stroke="${COLORS.rule}"/>`,
    `<path d="M${PAD - 4} ${FOOT_Y}H${W - PAD + 4}" stroke="${COLORS.rule}"/>`,
  ].join("");
}

/* ── Build frames + CSS ────────────────────────────────────────────────── */

const frames = [];
{
  const open = new Set(INITIAL_OPEN);
  let cursor = ROOT.path;
  for (const [act, path, hold] of SCRIPT) {
    if (!byPath[path]) throw new Error(`unknown path in SCRIPT: ${path}`);
    if (act === "go") cursor = path;
    else if (act === "open") open.add(path);
    else if (act === "close") open.delete(path);
    frames.push({ open: new Set(open), cursor, hold });
  }
}
const total = frames.reduce((s, f) => s + f.hold, 0);
const pct = (t) => ((t / total) * 100).toFixed(3);

let t = 0;
const css = [];
const groups = frames.map((f, i) => {
  const a = pct(t);
  t += f.hold;
  const b = pct(t);
  // visible only inside [a, b) of each cycle
  const kf =
    i === 0
      ? `@keyframes f${i}{0%,${b}%{opacity:1}${(+b + 0.001).toFixed(3)}%,100%{opacity:0}}`
      : `@keyframes f${i}{0%,${a}%{opacity:0}${(+a + 0.001).toFixed(3)}%,${b}%{opacity:1}${(+b + 0.001).toFixed(3)}%,100%{opacity:0}}`;
  css.push(`${kf}.f${i}{animation:f${i} ${total.toFixed(2)}s step-end infinite}`);
  return `<g class="fr f${i}">${renderFrame(f.open, f.cursor, i)}</g>`;
});
const staticFrame = `<g class="still">${renderFrame(new Set(STATIC_FRAME.open), STATIC_FRAME.cursor, 2)}</g>`;

const alt =
  "Shane So. Computing Science at Simon Fraser University. Previously at AIRob Lab, SFU Rocketry, and National Research Council Canada. " +
  "Interested in systems programming, software security, networking, and service infrastructure. Favorite languages: C, C++, x86 assembly. shaneso.com";

const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(alt)}">
<title>${esc(alt)}</title>
<defs><pattern id="dots" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="0.8" fill="${COLORS.cursor}" fill-opacity="0.35"/><circle cx="4.5" cy="4.5" r="0.8" fill="${COLORS.cursor}" fill-opacity="0.2"/></pattern></defs>
<style>
text{font-family:${FONT};font-size:${FS}px;white-space:pre}
.fr{opacity:0}.still{opacity:0}
${css.join("\n")}
@media (prefers-reduced-motion: reduce){.fr{animation:none!important;opacity:0!important}.still{opacity:1}}
</style>
${chrome()}
${groups.join("\n")}
${staticFrame}
</svg>
`;

const out = join(dirname(fileURLToPath(import.meta.url)), "explorer.svg");
writeFileSync(out, svg);
console.log(`wrote ${out}: ${frames.length} frames, ${total.toFixed(1)}s loop, ${(svg.length / 1024).toFixed(1)} KB`);
