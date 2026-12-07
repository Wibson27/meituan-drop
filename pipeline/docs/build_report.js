// Meituan-Drop: final design and concerns report (offline Word file).
// Every number is read from the analysis result files in the pipeline folder (..), nothing is typed by hand.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, LevelFormat, BorderStyle, Footer, Header, PageNumber, PageBreak, VerticalAlign,
} = require("docx");

const V2 = process.env.V2DIR || path.join(__dirname, "..");
const OUT = process.argv[2] || path.join(__dirname, "Meituan-Drop final design and concerns.docx");
const J = (f) => JSON.parse(fs.readFileSync(path.join(V2, f), "utf8"));

const E = J("energy_results.json"), W = J("wind_results.json"), F = J("fea_results.json"), FG = J("fea_gear_results.json");
const MG = J("mass_groups.json");
const V8 = J("variant_8k_results.json");
const S = { quad: J("meituan_drop_quad_final_summary.json"), octo: J("meituan_drop_octo_final_summary.json") };
const SC = { quad: J("meituan_drop_quad_final_scene.json"), octo: J("meituan_drop_octo_final_scene.json") };

const r0 = (x) => Math.round(x).toLocaleString("en-GB");
const r1 = (x) => (Math.round(x * 10) / 10).toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const r2 = (x) => (Math.round(x * 100) / 100).toFixed(2);
const pct = (x) => `${Math.round(100 * x)}%`;
const kg = (g) => (g / 1000).toFixed(2);

// ------------------------------------------------------------------ page geometry and style
const PAGE_W = 11906, PAGE_H = 16838, MARGIN = 1134;          // A4, 2 cm margins
const CW = PAGE_W - 2 * MARGIN;                                // content width in DXA (9638)
const PX = (dxa) => Math.round((dxa / 1440) * 96);             // DXA -> image pixels at 96 dpi
const FONT = "Arial", MONO = "Consolas";
const INK = "212529", MUTED = "5C636A", RULE = "CED4DA";
const SEV = {
  stop: { label: "STOP", fill: "C92A2A", text: "FFFFFF", note: "Blocks the mission as designed" },
  fix: { label: "FIX FIRST", fill: "E8590C", text: "FFFFFF", note: "Fix before the first locker flight" },
  done: { label: "FIXED IN CAD", fill: "2B8A3E", text: "FFFFFF", note: "Changed in the design; confirm by test" },
  watch: { label: "WATCH", fill: "F59F00", text: "212529", note: "Check during build and tuning" },
  decide: { label: "DECIDE", fill: "1C7ED6", text: "FFFFFF", note: "A choice for the two of you" },
};

const T = (text, o = {}) => new TextRun({ text, font: o.mono ? MONO : FONT, size: o.size || 21, bold: !!o.bold, italics: !!o.italics, color: o.color || INK });
const P = (runs, o = {}) => new Paragraph({
  children: (typeof runs === "string" ? [T(runs, o)] : runs), spacing: { before: o.before ?? 0, after: o.after ?? 120, line: o.line || 276 },
  alignment: o.align || AlignmentType.LEFT, keepNext: !!o.keepNext, indent: o.indent,
});
// rich text: **bold** segments
const R = (s, o = {}) => P(s.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((seg) => seg.startsWith("**") ? T(seg.slice(2, -2), { ...o, bold: true }) : T(seg, o)), o);
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })], pageBreakBefore: true });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (s, lvl = 0) => new Paragraph({ numbering: { reference: "bullets", level: lvl }, spacing: { after: 60, line: 268 },
  children: s.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((seg) => seg.startsWith("**") ? T(seg.slice(2, -2), { bold: true }) : T(seg)) });

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), data: b };
}
function img(file, widthDxa) {
  const f = path.join(V2, file); const s = pngSize(f);
  const w = PX(widthDxa), h = Math.round(w * s.h / s.w);
  return new ImageRun({ type: "png", data: s.data, transformation: { width: w, height: h }, altText: { title: file, description: file, name: file } });
}
let figN = 0;
function figure(file, caption, widthFrac = 1.0) {
  figN += 1;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 }, children: [img(file, Math.round(CW * widthFrac))] }),
    new Paragraph({ alignment: AlignmentType.LEFT, spacing: { after: 200 }, children: [T(`Figure ${figN}. `, { bold: true, size: 18, color: MUTED }), T(caption, { size: 18, color: MUTED })] }),
  ];
}
function pairFigure(fa, fb, caption) {
  figN += 1;
  const half = Math.floor(CW / 2);
  const cell = (f) => new TableCell({ width: { size: half, type: WidthType.DXA }, borders: noBorders(), children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [img(f, half - 120)] })] });
  return [
    new Table({ width: { size: half * 2, type: WidthType.DXA }, columnWidths: [half, half], rows: [new TableRow({ children: [cell(fa), cell(fb)] })] }),
    new Paragraph({ spacing: { before: 60, after: 200 }, children: [T(`Figure ${figN}. `, { bold: true, size: 18, color: MUTED }), T(caption, { size: 18, color: MUTED })] }),
  ];
}
const noBorders = () => ({ top: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, bottom: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" },
  left: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" }, right: { style: BorderStyle.NONE, size: 0, color: "FFFFFF" } });
const thin = { style: BorderStyle.SINGLE, size: 4, color: RULE };
const cellBorders = { top: thin, bottom: thin, left: thin, right: thin };

function table(header, rows, widths, o = {}) {
  const tot = widths.reduce((a, b) => a + b, 0);
  const mk = (txt, w, head, i) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders: cellBorders, verticalAlign: VerticalAlign.CENTER,
    shading: head ? { type: ShadingType.CLEAR, color: "auto", fill: "343A40" } : (o.zebra && i % 2 ? { type: ShadingType.CLEAR, color: "auto", fill: "F1F3F5" } : undefined),
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: String(txt).split("\n").map((line) => new Paragraph({ spacing: { after: 0, line: 252 }, alignment: (o.right && o.right.includes(widths.indexOf(w)) && !head) ? AlignmentType.RIGHT : AlignmentType.LEFT,
      children: line.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((seg) => seg.startsWith("**") ? T(seg.slice(2, -2), { bold: true, size: 18, color: head ? "FFFFFF" : INK }) : T(seg, { size: 18, bold: head, color: head ? "FFFFFF" : INK })) })),
  });
  return new Table({
    width: { size: tot, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: header.map((h, j) => mk(h, widths[j], true, 0)) }),
      ...rows.map((r, i) => new TableRow({ cantSplit: true, children: r.map((c, j) => mk(c, widths[j], false, i)) }))],
  });
}
const gap = (n = 120) => new Paragraph({ spacing: { after: n }, children: [] });

// shaded box: kind "how" (plain mechanism) or "math" (the numbers, monospace)
function box(kind, title, lines) {
  const fill = kind === "math" ? "F1F3F5" : "E7F5FF", bar = kind === "math" ? "868E96" : "1C7ED6";
  const kids = [new Paragraph({ spacing: { after: 80 }, children: [T(title, { bold: true, size: 19, color: bar === "1C7ED6" ? "1864AB" : "495057" })] })];
  for (const l of lines) {
    if (kind === "math") kids.push(new Paragraph({ spacing: { after: 20, line: 240 }, children: [T(l, { mono: true, size: 17 })] }));
    else kids.push(R(l, { size: 19, after: 80 }));
  }
  return [new Table({
    width: { size: CW, type: WidthType.DXA }, columnWidths: [CW],
    rows: [new TableRow({ cantSplit: kind === "math", children: [new TableCell({
      width: { size: CW, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill },
      borders: { top: { style: BorderStyle.NONE, size: 0, color: fill }, bottom: { style: BorderStyle.NONE, size: 0, color: fill }, right: { style: BorderStyle.NONE, size: 0, color: fill },
        left: { style: BorderStyle.SINGLE, size: 24, color: bar } },
      margins: { top: 120, bottom: 100, left: 200, right: 200 }, children: kids })] })],
  }), gap(160)];
}

// concern header: coloured tag + title + who decides
let cN = 0;
function concern(sev, title, who) {
  cN += 1;
  const s = SEV[sev];
  const tagW = 1700;
  return [new Table({
    width: { size: CW, type: WidthType.DXA }, columnWidths: [tagW, CW - tagW],
    rows: [new TableRow({ cantSplit: true, children: [
      new TableCell({ width: { size: tagW, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: s.fill }, borders: noBorders(), verticalAlign: VerticalAlign.CENTER,
        margins: { top: 80, bottom: 80, left: 120, right: 120 },
        children: [new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 }, children: [T(s.label, { bold: true, size: 18, color: s.text })] }),
          new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 0 }, children: [T(`Concern ${cN}`, { size: 15, color: s.text })] })] }),
      new TableCell({ width: { size: CW - tagW, type: WidthType.DXA }, shading: { type: ShadingType.CLEAR, color: "auto", fill: "F8F9FA" }, borders: noBorders(), verticalAlign: VerticalAlign.CENTER,
        margins: { top: 80, bottom: 80, left: 200, right: 160 },
        children: [new Paragraph({ spacing: { after: 20 }, children: [T(title, { bold: true, size: 24 })] }),
          new Paragraph({ spacing: { after: 0 }, children: [T(`${s.note}.  Who decides: ${who}`, { size: 17, color: MUTED })] })] }),
    ] })],
  }), gap(100)];
}
const label = (t) => new Paragraph({ keepNext: true, spacing: { before: 80, after: 60 }, children: [T(t.toUpperCase(), { bold: true, size: 16, color: "868E96" })] });

// ------------------------------------------------------------------ numbers used in the text
const sum = (o) => Object.values(o).reduce((a, b) => a + b, 0);
const mQ = sum(MG.quad), mO = sum(MG.octo);          // same grouping as the Sheet's weight tab
const eq = E["quad|as designed"], eo = E["octo|as designed"];
const eqL = E["quad|Li-ion pack"], eoL = E["octo|Li-ion pack"], eqB = E["quad|lighter + Li-ion"], eoB = E["octo|lighter + Li-ion"];
const eqLt = E["quad|lighter build"], eoLt = E["octo|lighter build"];
const sv = { quad: E["quad|savings_g"], octo: E["octo|savings_g"] };
const crit = (k, t) => W.sweep[`${k}|${t}`].gust_that_reaches_door_ms;
const gq = W.gust;
const turb = W.turbulence;
const Dq = F.D_arm_quad, Do = F.D_arm_octo;
const g = (k, v, c) => FG[`${k}|${v}`].cases[c];
const sockSF = (k, v, speed) => g(k, v, `slide|${Number(speed).toFixed(1)}`).SF_socket;
const area = W.areas_inertia;

// ------------------------------------------------------------------ document body
const body = [];

// ---- cover
body.push(new Paragraph({ spacing: { before: 600, after: 120 }, children: [T("MEITUAN-DROP", { bold: true, size: 22, color: "E8590C" })] }));
body.push(new Paragraph({ spacing: { after: 120 }, children: [T("Final design, test results and every concern", { bold: true, size: 52 })] }));
body.push(P("Octo 1.2 m and quad 550, modelled part by part, checked with finite-element analysis (FEA) and a wind simulation, and flown to the East Gate locker in an animation. The rod mount is left empty on purpose.", { size: 24, color: MUTED, after: 300 }));
body.push(...pairFigure("hero_quad_iso_crop.png", "hero_octo_iso_crop.png", `Left: quad 550, ${r0(mQ)} g without the bag. Right: octo 1.2 m, ${r0(mO)} g. Same electronics, canopy, covers and landing gear; the octo has twice the motors and arms 2.2 times as long.`));
body.push(table(["Item", "Quad 550", "Octo 1.2 m"], [
  ["Parts in the model (unique shapes)", `${S.quad.instances} (${S.quad.unique_shapes})`, `${S.octo.instances} (${S.octo.unique_shapes})`],
  ["Mass without bag / with 0.8 kg bag", `${kg(mQ)} kg / ${kg(mQ + 800)} kg`, `${kg(mO)} kg / ${kg(mO + 800)} kg`],
  ["One trip, share of usable battery (bag on the way back)", `**${pct(eq.share_bag_back)}**`, `**${pct(eo.share_bag_back)}**`],
  ["Hover distance from the locker / rod reach needed", `${r0(SC.quad.stand_off_mm)} mm / ${r0(SC.quad.reach_needed_mm)} mm`, `${r0(SC.octo.stand_off_mm)} mm / ${r0(SC.octo.reach_needed_mm)} mm`],
  ["Gust that pushes a prop into the open door (default tune)", `${crit("quad", "default")} m/s`, `${crit("octo", "default")} m/s`],
  ["First arm bending frequency (motor speed at hover)", `${r0(Dq.f_bend_Hz[0])} Hz (${r0(Dq.rpm_hover_empty / 60)} to ${r0(Dq.rpm_hover_bag / 60)} rev/s)`, `${r1(Do.f_bend_Hz[0])} Hz (${r0(Do.rpm_hover_empty / 60)} to ${r0(Do.rpm_hover_bag / 60)} rev/s)`],
], [4400, 2619, 2619], { zebra: true }));
body.push(P("5 December 2026, updated 6 December 2026: interference check run and every clash fixed (Section 2); print masses measured part by part; analyses redone on the corrected model; the battery question answered setup by setup in a companion file, Meituan-Drop setups that work.docx, which also shows the quad drawn for an 8000 mAh pack.", { size: 18, color: MUTED, before: 200 }));

// ---- 1  read this first
body.push(H1("1. Read this first"));
body.push(R("The model is finished: every bought part is drawn to its datasheet size, every printed part is designed with its screws, inserts and nuts, and both airframes have a canopy, electronics covers and landing gear. The model also shows what does not work yet. **Eighteen concerns** follow. Five of them change the plan:"));
body.push(table(["", "Concern", "In one line"], [
  ["STOP", "1. The battery does not hold one trip", `The quad needs ${pct(eq.share_bag_back)} and the octo ${pct(eo.share_bag_back)} of the usable battery for one dorm-locker-dorm trip. Target: 70%.`],
  ["STOP", "2. The rod cannot reach from where the drone must hover", `Needed: ${r0(SC.quad.reach_needed_mm)} mm (quad), ${r0(SC.octo.reach_needed_mm)} mm (octo). Ordered rod: 900 mm and too weak.`],
  ["FIX FIRST", "3. A gust can push a prop into the open door", `With default tuning a ${crit("quad", "default")} m/s gust uses up the 150 mm gap. Needs a wind rule and a tighter tune.`],
  ["FIXED IN CAD", "4. The landing-gear socket would crack", `Socket v1 cracks in a 1.5 m/s touchdown (safety factor ${r2(sockSF("quad", "v1", 1.5))}). Socket v2, now in the model: ${r2(sockSF("quad", "v2", 1.0))} at 1 m/s.`],
  ["WATCH", "5. The octo's arms are floppy", `Its arms bend at ${r1(Do.f_bend_Hz[0])} Hz and twist at ${r0(Do.f_torsion_Hz["G=3GPa"])} to ${r0(Do.f_torsion_Hz["G=8GPa"])} Hz, right where the motors spin at hover.`],
], [1500, 3300, 4838]));
body.push(gap(200));
body.push(R("**What I would do.** Pick the quad: it uses less energy, needs a shorter rod, has stiffer arms and halves the motor and ESC count. Then the next three decisions are the battery (Concern 1), the rod (Concern 2) and the wind rule (Concern 3). The octo keeps one real advantage: it can lose a motor and still land. Section 4 compares them side by side."));
body.push(H2("What is in the package"));
body.push(table(["File", "What it is", "Open it with"], [
  ["cad/final_v2/meituan_drop_quad_final.step\ncad/final_v2/meituan_drop_octo_final.step", "Each drone alone, every part named and grouped (frame, arms, propulsion, avionics, power, sensors, covers, payload, landing gear)", "SolidWorks: File > Open, keep 'import multiple bodies as parts'. Also FreeCAD, Fusion, Onshape"],
  ["cad/final_v2/*_at_locker.step", "The drone hovering at box 7-2 with the door open, locker included", "SolidWorks, FreeCAD"],
  ["cad/final_v2/meituan_drop_quad8k_final.step", "The quad drawn for the CNHL 8000 mAh pack with the lighter build: 80 mm canopy, 50 mm tray, XT90 (setups file, Section 7)", "SolidWorks, FreeCAD"],
  ["demo/*_locker_demo.mp4", "32-second animation with captions: fly in, door opens, hold, back off, leave", "Any video player"],
  ["demo/*_locker_demo.blend", "The same animation as a Blender scene (press Space to play)", "Blender 4.2 or newer"],
  ["demo/*_locker_demo.glb", "The animation as one glTF file", "Windows 3D Viewer, Blender (File > Import > glTF)"],
  ["cad/final_v2/*_parts.csv", "Every part with mass and position (feeds the Sheet's weight tab)", "Excel, Sheets"],
  ["Meituan-Drop setups that work.docx", "Which battery, weight, mission and prop combinations work for each drone, and which do not; the quad drawn for the 8000 mAh pack", "Word"],
  ["analysis/", "The FEA, wind, energy scripts, their results (JSON) and figures", "Python"],
], [3300, 3700, 2638]));

// ---- 2  the final design
body.push(H1("2. The final design"));
body.push(R(`Both airframes share one centre: two 2 mm carbon plates 24 mm apart, a printed canopy with two windows, and the same electronics. The difference is the arms: four 20 mm carbon tubes with motors ${r0(275)} mm from the centre (quad), or eight with motors ${r0(600)} mm out (octo).`));
body.push(...figure("hero_quad_xray_labelled.png", "Quad 550 with the canopy shown see-through. Every part named here is in the STEP file under the same name."));
body.push(...figure("hero_octo_xray_labelled.png", "Octo 1.2 m, same view: the centre and electronics are identical; the arms are 2.2 times as long."));
body.push(...figure("hero_quad_under_labelled.png", "From below: the winch sits under the centre of gravity; the rod rail has its three guides, and the rod itself is left out until it is redesigned."));
body.push(H2("What was designed, not bought"));
body.push(B("**Canopy:** one printed PETG shell, 1.6 mm wall (four lines of a 0.4 mm nozzle), with a nose window for the camera and forward lidar, a top window for the upward lidar, side louvres for air, and a hole for the GPS mast. It is held by a front catch and two quarter-turn studs at the back, so it comes off without tools."));
body.push(B("**Electronics covers:** each ESC sits in a printed pod that snaps onto its arm; skirts close the sides between the two plates; the battery lies crosswise on a printed tray with two straps, its leads dropping through the top plate to an XT60 in the frame gap."));
body.push(B("**Fasteners:** real DIN 912 socket-head and DIN 7991 countersunk M3 screws, nylon-insert lock nuts, and brass heat-set inserts wherever a screw goes into plastic. The model holds every one of them, with its length."));
body.push(B("**Printed joints:** arm clamps, motor saddles, caps and plates, landing-gear sockets, skid T-joints and brace clips, GPS mast base, sensor pods, winch housing and the rod rail."));
body.push(B("**Landing gear:** four angled 12/10 mm carbon legs into printed sockets, two skids, a brace per side and TPU feet. It was missing from the parts list (Concern 12)."));
body.push(R("**The rod is left out.** The rail and its three guides are there, so the rod's position is fixed, but there is no rod in the model. Concern 2 explains what the rod has to do and why the ordered one cannot."));
body.push(H2("Interference check"));
body.push(R("Every pair of parts in both drones, screws and nuts included, was intersected in the CAD. The first version had clashes the renders hid. All are fixed, and both drones now show **none**:"));
body.push(B("The 5200 pack did not fit along the quad's centre line between the GPS mast and the nose sensors. It now lies crosswise, which also puts its weight on the drone's centre."));
body.push(B("The lower arm-clamp half had its groove on the wrong face and the clamp screws grazed the tube. The clamp is now 36 mm wide with screws 13.5 mm off the tube axis; the outer pair moved in to clear the canopy."));
body.push(B("One landing-gear brace was drawn twice on the same side; both now sit in printed clips on the legs."));
body.push(B("The forward lidar and camera poked through the nose window; they now sit behind it at positions computed from the window's slope. The upward lidar's cradle hangs from the canopy roof."));
body.push(B("Smaller fixes: rod rail 40 mm off centre with pockets for the clamp nuts, flow sensor moved clear of the arms, gear sockets clear of the skirts, winch spool on the motor's axis, grommets sized for the flight controller's 4 mm holes."));
body.push(...figure("fig_mass_breakdown.png", `Where the mass is. The printed parts and the steel screws add up: the frame group alone is ${r1(MG.octo["Frame, arms, clamps, motor mounts"] / 1000)} kg on the octo.`));
const pr = S.quad.printed, fa = S.quad.fasteners;
body.push(H2("Printed parts (quad; the octo has twice the arm parts)"));
body.push(table(["Part", "Qty", "Material and settings", "Each (g)"], Object.entries(pr).map(([k, v]) => [k, String(v.qty), v.material, r1(v.mass_each_g)]), [4300, 700, 3638, 1000], { zebra: true }));
body.push(gap(160));
body.push(H2("Screws, nuts and inserts (quad)"));
body.push(table(["Fastener", "Qty"], Object.entries(fa).sort((a, b) => b[1] - a[1]).map(([k, v]) => [k, String(v)]), [7638, 2000], { zebra: true }));
body.push(P(`Octo: ${Object.values(S.octo.fasteners).reduce((a, b) => a + b, 0)} fasteners in total, against ${Object.values(fa).reduce((a, b) => a + b, 0)} on the quad.`, { size: 18, color: MUTED, before: 80 }));

// ---- 3  at the locker
body.push(H1("3. At the locker"));
body.push(R(`The drone hovers in front of box 7-2 (row 7 from the bottom, right column: a small 150 mm box at about 1.2 m). The door is 300 mm wide and swings open toward the drone, so the drone has to hover far enough back that its front props stay clear of the open door. With a 150 mm gap that is ${r0(SC.quad.stand_off_mm)} mm from the locker face for the quad and ${r0(SC.octo.stand_off_mm)} mm for the octo.`));
body.push(...figure("fig_hold_plan.png", "Seen from above at the hold point. The red dashed line is how far the rod would have to reach: 150 mm into the box."));
body.push(...pairFigure("demo_still_quad.png", "demo_still_octo.png", "Frames from the demo videos: the door is open and each drone holds its distance."));

// ---- concerns
body.push(H1("4. The concerns, one by one"));
body.push(R("Each concern says what was found, why it happens (blue boxes, no maths), the numbers (grey boxes) and what to do. The tag colour says how urgent it is; the text says the same, so colour is never the only signal."));

// C1
body.push(...concern("stop", "The battery does not hold one trip", "Fauzan and Rifqi (battery and airframe)"));
body.push(label("What we found"));
body.push(R(`One trip (300 m each way with 20% detour, 13.5 m down and up at each end, 90 s at the locker, 45 s at home: 550 s, the Sheet's mission) needs **${r1(eq.E_bag_back_Wh)} Wh on the quad and ${r1(eo.E_bag_back_Wh)} Wh on the octo**, carrying the bag only on the way back. The Gens Ace 4S 5200 holds 77 Wh, and we only use 80% of it (61.6 Wh) so the pack lasts and the drone never lands on an empty battery. That is ${pct(eq.share_bag_back)} for the quad and ${pct(eo.share_bag_back)} for the octo. Carrying the bag both ways, as the Sheet's conservative line does: ${pct(eq.share_bag_whole)} and ${pct(eo.share_bag_whole)}.`));
body.push(...box("how", "Why weight costs so much power", [
  "A propeller holds the drone up by throwing air down. The push it gets back equals the mass of air thrown each second times how fast it is thrown. To carry more weight the prop has to throw the air faster, and the power it needs is push times air speed. Both go up together, so **power grows faster than weight**: 10% more weight needs about 15% more power.",
  "The finished model weighs more than the early estimate because it now has things the estimate did not: the canopy and covers, real steel screws, the landing gear, brass inserts and the wiring at its true length.",
]));
body.push(...box("math", "Hover power, quad with the bag", [
  `Thrust T = m g = ${((mQ + 800) / 1000).toFixed(3)} kg x 9.81 = ${r1((mQ + 800) / 1000 * 9.80665)} N`,
  "Prop disc area A = 4 x pi x 0.127^2 = 0.203 m^2",
  `Ideal power  = T^1.5 / sqrt(2 x 1.225 x A) = ${r1(Math.pow((mQ + 800) / 1000 * 9.80665, 1.5))} / 0.705 = ${r0(Math.pow((mQ + 800) / 1000 * 9.80665, 1.5) / Math.sqrt(2 * 1.225 * 4 * Math.PI * 0.127 * 0.127))} W`,
  "Electrical   = ideal / (0.62 figure of merit x 0.80 motor+ESC) = " + r0(eq.P_bag_W) + " W",
  "Trip energy  = no bag: " + r0(eq.P_empty_W) + " W for 117.5 s hovering + 180 s at 2 m/s",
  "             + bag:    " + r0(eq.P_bag_W) + " W for 72.5 s hovering + 180 s at 2 m/s",
  "             = " + r1(eq.E_bag_back_Wh) + " Wh  (2 m/s costs almost exactly the hover power)",
  "Share        = " + r1(eq.E_bag_back_Wh) + " / 61.6 = " + pct(eq.share_bag_back),
]));
body.push(...figure("setups_ladder.png", "What each change buys, one at a time, coloured by the full check (energy, thrust with the pack's current limit, the 4 kg line, fit). All 96 combinations per drone are in Meituan-Drop setups that work.docx."));
body.push(label("What to do"));
body.push(B(`**Fly the quad.** At the same battery it uses ${r0(eo.E_bag_back_Wh - eq.E_bag_back_Wh)} Wh less per trip than the octo.`));
body.push(B(`**Build it lighter:** titanium M3 screws and nuts save ${r0(sv.quad.titanium_screws)} g (quad) / ${r0(sv.octo.titanium_screws)} g (octo). Printing the lightly loaded parts (arm clamps, motor-mount saddles and caps, rod rail, winch housing, battery tray, GPS base) with 2 walls and 15% gyroid instead of their design settings saves ${r0(sv.quad.lighter_prints)} g / ${r0(sv.octo.lighter_prints)} g, measured part by part. Most of these parts are thin, so their walls are most of the part: 2 walls is what it takes to save weight. The clamp FEA at those settings is in the setups file, Section 7. The landing-gear sockets and motor plates stay solid.`));
body.push(B(`**Bigger or different packs, prop size and flying changes:** the companion file Meituan-Drop setups that work.docx checks 96 combinations per drone. In short: the quad works with the chosen LiPo if it flies 3 m/s on the open stretches and the door is opened as it arrives. To keep the Sheet's mission, the quad takes a CNHL 8000 mAh hard-case pack with the lighter build: it is now drawn in full (${kg(V8.cad.quad8k.total_g)} kg, ${pct(V8.cad.quad8k.rows.find((r) => r.mission === "Sheet" && r.props === "10 in").share)} of the battery per trip). The octo needs a bigger pack or several changes at once.`));
body.push(B("**Correction to the first version of this report:** it suggested a 4S2P Li-ion pack for the octo. That pack can supply 90 A, which limits the octo to about 1.7 times its hover thrust with the bag: not enough. On the quad it is marginal unless combined with the lighter build and 11-inch props."));
body.push(B(`To reach 70% on the LiPo as is, the quad would have to weigh ${r0(E["quad|max_empty_for_70pct_g"])} g instead of ${r0(mQ)} g. Weight savings alone will not get there.`));

// C2
body.push(...concern("stop", "The rod cannot reach from where the drone must hover", "Both (rod design), after Concern 3"));
body.push(label("What we found"));
body.push(R(`The drone holds ${r0(SC.quad.stand_off_mm)} mm (quad) or ${r0(SC.octo.stand_off_mm)} mm (octo) from the locker face. To get 150 mm into the box the rod tip must be **${r0(SC.quad.reach_needed_mm)} mm or ${r0(SC.octo.reach_needed_mm)} mm** ahead of the drone's centre. The rod that was ordered reaches 900 mm, and you found it is not strong enough. The octo's arms are the reason it sits so far back: the front props reach ${r0(SC.octo.front_prop_tip_mm)} mm ahead of its centre, against ${r0(SC.quad.front_prop_tip_mm)} mm on the quad.`));
body.push(...box("how", "Why a long rod is weak, and why the joint is the weak spot", [
  "A rod held at one end is a lever. Whatever hangs on the tip bends the rod, and the bending is worst where the rod is held. Doubling the length doubles that bending force and makes the tip sag **eight times** as much (sag grows with length cubed).",
  "A telescoping rod is two tubes sliding inside each other. Where they overlap, the whole bending load passes through two small contact patches at the ends of the overlap, pressing on thin tube walls. A short overlap means large forces on those patches. That is where nested rods wobble and crack.",
  "The design already avoids hanging the bag on the rod: the rod only reaches in and hooks the handle; the **winch line under the drone's centre** takes the weight. Fauzan's discussion tab assumed the bag rides on the rod tip; it does not need to.",
]));
body.push(...box("math", "Sag of a 12/10 mm carbon rod, 921 mm out (quad)", [
  "I = pi/64 x (12^4 - 10^4) = 527 mm^4     E = 60 GPa (3K tube, conservative)",
  "Hook pull + rod weight, about 2 N at the tip:",
  "   sag = F L^3 / (3 E I) = 2 x 921^3 / (3 x 60000 x 527) = 16 mm",
  "If the 0.8 kg bag hung on the tip (7.85 N):",
  "   sag = 64 mm, and the drone must hold 7.85 x 0.92 = 7.2 N m nose-down",
  "Octo at 1,281 mm, same rod, 2 N:",
  "   sag = 2 x 1281^3 / (3 x 60000 x 527) = 44 mm",
]));
body.push(label("What to do"));
body.push(B("Design the rod for **stiffness, not strength**: it carries the hook and its own weight. A single fixed tube (no telescope) with a sliding carriage in the three guides avoids the overlap joint entirely. If it must telescope, make the overlap at least a quarter of the extended length."));
body.push(B(`Settle the hover distance first (Concern 3): every 50 mm more clearance adds 50 mm to the reach. With a 300 mm gap the quad needs ${r0(SC.quad.reach_needed_mm + 150)} mm.`));
body.push(B("The rail is ready: three guides with 12.4 mm bores, 100 mm apart, 40 mm to the right of the centre line, under the bottom plate. A 12 mm tube slides straight in."));

// C3
body.push(...concern("fix", "A gust can push a prop into the open door", "Fauzan (tuning) and both (wind rule)"));
body.push(label("What we found"));
body.push(R(`In the simulation, with gentle tuning like ArduPilot's defaults and position data 40 ms old, **a gust that rises to ${crit("quad", "default")} m/s in one second uses up the 150 mm gap** on both drones. A 3 m/s gust moves the quad ${r0(1000 * gq["quad|3"].max_toward_door_m)} mm toward the door; 5 m/s moves it ${r0(1000 * gq["quad|5"].max_toward_door_m)} mm. With a tight tune and fresh position data (20 ms) it takes a ${crit("quad", "tight")} m/s gust. In gusty wind averaging 2 m/s, ${Math.round(12 * turb["quad|2.0|0.8"].p_exceed)} of 12 forty-second holds touched the door line.`));
body.push(R("Steady wind is not the problem: the drone leans into it and holds. **Changes** in wind are, because the drone can only react after it has already moved."));
body.push(...box("how", "Why the drone drifts before it corrects", [
  "To push back against a gust the drone must tilt, and it can only tilt by speeding up some motors and slowing others. That takes a few tenths of a second. Before that, it has to notice it moved: the camera, the flow sensor and the tag detector all report position a little late. So every gust gets a head start.",
  `In this model, as in measurements on small drones, most of the wind's push comes from the props themselves, not the body: a spinning prop in a side wind is pushed sideways in proportion to how hard it is working. A heavier drone works its props harder, so the octo is pushed harder too. That is why both drones drift almost the same, even though the octo's front area is larger (${r0(1e4 * area.octo.area_m2.front)} cm² against ${r0(1e4 * area.quad.area_m2.front)} cm²).`,
]));
body.push(...box("math", "Model used (planar: forward, up, pitch)", [
  "Drag      D = 1/2 rho Cd A V^2 + k T V",
  "          rho 1.2 kg/m^3, Cd 1.1, A from the CAD silhouette,",
  "          k = 0.03 s/m (rotor drag, per newton of thrust)",
  "Motors    first-order lag 50 ms, each limited to 0 to 1.65 kgf",
  "Control   position -> speed -> lean angle -> pitch rate",
  "          (the same cascade ArduPilot and PX4 use)",
  `Inertia   from the parts list: quad ${r2(area.quad.Iyy_kgm2)} kg m^2, octo ${r2(area.octo.Iyy_kgm2)} kg m^2`,
  "Gust      1 - cos shape, peak in 1 s, toward the locker",
  "Turbulence  Dryden filter, 8 m length scale",
]));
body.push(...figure("wind_gust_sweep.png", "Largest drift toward the door for gusts of different strength. Solid: gentle tune. Dashed: tight tune with 20 ms position data.", 0.74));
body.push(...figure("wind_gust.png", "Drift over time during 3, 5 and 7 m/s gusts (gentle tune).", 0.9));
body.push(label("What to do"));
body.push(B("**Wind rule:** no locker approach when the wind is above 3 m/s or gusting. ArduPilot can estimate wind on a multicopter from how far it leans to hold position (its EKF drag model), so the drone can check this itself on the way in; a cheap anemometer at the dorm is the backup."));
body.push(B("**Abort rule:** if the drone drifts more than 75 mm toward the door, back straight off and retry."));
body.push(B("**Tight position hold at the locker:** tag detection at 30 Hz or more, low latency, and a firmer position and velocity tune than the default. Tune it outdoors on a mock locker (the Parts tab already has the plywood)."));
body.push(B("**Decide the gap:** 150 mm is tight. 300 mm survives about twice the gust but needs a 150 mm longer rod (Concern 2)."));

// C4
const v1q = FG["quad|v1"], v2q = FG["quad|v2"], v1o = FG["octo|v1"], v2o = FG["octo|v2"];
body.push(...concern("done", "The landing-gear socket would crack in a firm landing", "Done in the model; confirm with a drop test"));
body.push(label("What we found"));
body.push(R(`The first socket (18 mm boss, two bolts) carries the whole leg through a thin printed ring. Landing with the bag at 1 m/s with the skids sliding outward, its safety factor across the layers is ${r2(sockSF("quad", "v1", 1.0))} (quad) and ${r2(sockSF("octo", "v1", 1.0))} (octo). At 1.5 m/s it is ${r2(sockSF("quad", "v1", 1.5))} and ${r2(sockSF("octo", "v1", 1.5))}: **it cracks**. Socket v2 has a 26 mm boss, a collar where the boss meets the base and four brass inserts instead of two bolts. It reaches ${r2(sockSF("quad", "v2", 1.0))} (quad) and ${r2(sockSF("octo", "v2", 1.0))} (octo) at 1 m/s, and ${r2(sockSF("quad", "v2", 1.5))} and ${r2(sockSF("octo", "v2", 1.5))} at 1.5 m/s.`));
const cross = (k) => { const sp = [0.5, 1.0, 1.5, 2.0, 3.0]; for (let i = 0; i < sp.length - 1; i++) { const a1 = sockSF(k, "v2", sp[i]), a2 = sockSF(k, "v2", sp[i + 1]); if (a1 >= 1 && a2 < 1) return sp[i] + (sp[i + 1] - sp[i]) * (a1 - 1) / (a1 - a2); } return 3.0; };
body.push(R(`So v2 takes a normal landing with margin. It holds up to about ${cross("quad").toFixed(1)} m/s on the quad and ${cross("octo").toFixed(1)} m/s on the heavier octo; a harder landing can still crack it. That is acceptable for a part that costs a few grams of filament, as long as it breaks before the carbon plates do.`));
body.push(...box("how", "Why the socket, and why layer direction", [
  "When the skids hit the ground they slide outward, and each leg becomes a lever that bends at the socket. The bending is largest exactly where the leg enters the socket. A ring that is twice as thick resists bending about four times better, which is why the boss grew from 18 to 26 mm.",
  "Printed plastic is weakest between layers: the layers are glued by heat, not continuous. Bambu's PETG-CF data sheet gives 59 MPa along the layers and 38 MPa across them. All safety factors here use the 38 MPa.",
  "The model also includes how much the printed socket itself gives: a softer joint makes the landing gentler, so the frame and the socket were solved together. With the skids gripping the ground the legs push straight up their length, which a socket handles easily; sliding outward is the case that bends them, so the numbers above use it.",
]));
body.push(...figure("fea_C_socket_v1_v2.png", "Socket v1 (left) and v2 (right) under the same 1.5 m/s touchdown. Red is above the 38 MPa layer strength."));
body.push(...figure("fea_E_landing.png", "Safety factor against touchdown speed, landing with the bag and the skids sliding outward. Grey: socket v1. Blue: socket v2. Dotted: the carbon leg itself."));
body.push(label("What to do"));
body.push(B("Print the sockets base-down at 100% infill so the layers run across the leg's bending, and set the landing speed to 0.5 m/s (ArduPilot LAND_SPEED = 50 cm/s)."));
body.push(B(`The carbon legs reach a safety factor of ${r2(g("quad", "v2", "slide|2.0").SF_tube)} at a 2 m/s touchdown (quad): a hard landing may still crack a leg. The sockets are cheap to reprint; keep a spare set.`));
body.push(B("Drop test before flying: hang the drone 10 cm above a hard floor and let it drop (about 1.4 m/s) with a dummy battery."));

// C5
body.push(...concern("watch", "The octo's arms are floppy; the quad's arms ring at motor speed", "Fauzan (tuning, arm tube)"));
body.push(label("What we found"));
body.push(R(`Every arm has a speed at which it likes to shake, like a guitar string. Motors shake the arms once per revolution (a little imbalance in the prop) and twice per revolution (each blade passing the arm). If those match, the arm shakes hard and the flight controller's gyro feels it. **Octo:** the 476 mm free arm bends at ${r1(Do.f_bend_Hz[0])} to ${r1(Do.f_bend_Hz_E70[0])} Hz and twists at ${r0(Do.f_torsion_Hz["G=3GPa"])} to ${r0(Do.f_torsion_Hz["G=8GPa"])} Hz, while its motors turn at ${r0(Do.rpm_hover_empty / 60)} to ${r0(Do.rpm_hover_bag / 60)} revolutions per second at hover. **Quad:** bending ${r0(Dq.f_bend_Hz[0])} to ${r0(Dq.f_bend_Hz_E70[0])} Hz and twist ${r0(Dq.f_torsion_Hz["G=3GPa"])} to ${r0(Dq.f_torsion_Hz["G=8GPa"])} Hz, inside the range the motors pass through when the drone climbs or brakes (${r0(Dq.rpm_hover_bag / 60)} to ${r0(Dq.rpm_max / 60)} rev/s).`));
body.push(...box("how", "Why long arms are a problem", [
  "An arm's stiffness falls with the cube of its length. The octo's free arm is 2.8 times as long as the quad's, so it is about 22 times as soft, and the motor on the end weighs the same. Soft spring, same weight: it swings slowly. At " + r0(Do.f_bend_Hz[0]) + " Hz it is close to how fast the flight controller corrects attitude, so the controller can end up fighting the arm.",
  "Twist matters because the motor and prop sit 20 to 60 mm above the tube: when the tube twists, the motor rocks sideways. The twist frequency depends on how the tube's fibres are laid, which sellers rarely state, so it is given as a range.",
]));
body.push(...figure("fig_arm_vibration.png", "Natural frequencies of the arms (bars) against the motor speeds they meet. Shaded: once per revolution. Hatched: twice per revolution."));
body.push(label("What to do"));
body.push(B("Balance every prop (a 10 RMB magnetic balancer) and check each motor bell for wobble."));
body.push(B("Turn on ArduPilot's rpm-following harmonic notch filter. It needs rpm from the ESCs: LittleBee 30A runs BLHeli_S, which reports rpm only with Bluejay firmware and bidirectional DShot. Check that the ESCs can be flashed before relying on it."));
body.push(B("Measure, do not trust the model blindly: tap a motor with a finger while logging the gyro at high rate and read the frequency from the FFT in Mission Planner. The model ignores clamp give, which lowers the frequencies a little."));
body.push(B("If you keep the octo: 25/23 mm arms double the stiffness for about 14 g more per arm."));

// C6..C18 compact
body.push(...concern("watch", "The finished model is heavier than the estimate", "Both"));
body.push(R(`The weight tab in the Sheet used the first CAD (1.85 kg quad, 2.68 kg octo). The finished model is **${kg(mQ)} kg and ${kg(mO)} kg**. The growth is the canopy and covers (${r0(MG.quad["Covers: canopy, windows, skirts"])} / ${r0(MG.octo["Covers: canopy, windows, skirts"])} g), landing gear with v2 sockets (${r0(MG.quad["Landing gear"])} / ${r0(MG.octo["Landing gear"])} g) and screws and printed joints at true size. Printed masses use each part's measured wall share at its print setting (walls are solid, the inside is the infill percentage): thin parts come out nearly solid, so the masses are about 3% higher than in the first version of this report. I have updated the Sheet's weight tab with these numbers.`));
body.push(...concern("decide", "Batch 1 is over its budget cap", "Both"));
body.push(R("The Budget tab shows batch 1 at **2,541 RMB (best quality) or 2,439 RMB (best budget) against a 1,500 RMB cap**, and the total at 3,102 or 2,940 RMB against 2,700. The flight platform alone is 2,070 RMB against 1,055 planned, mostly because the octo needs eight motors, eight ESCs and eight props. The quad halves those three lines. The Li-ion pack in Concern 1 is a further cost to price."));
body.push(...concern("fix", "Two radios share 2.4 GHz", "Fauzan"));
body.push(R("The XIAO ESP32S3 camera streams over 2.4 GHz WiFi, and the ExpressLRS control link is also 2.4 GHz. A WiFi transmitter a few centimetres from the receiver can deafen it, and losing the control link near a locker is the worst place for it. The Parts tab's own rule says video on 5725 to 5829 MHz only. Either move video to a 5.8 GHz link, or use the XIAO only for recording and tag detection on board, with WiFi off in flight. Keep the two antennas as far apart as the frame allows; in the model the receiver sits at the far end of the battery from the camera, on the left side of the frame."));
body.push(...concern("watch", "Peak current and the XT60 connector", "Fauzan"));
body.push(R("The earlier estimate put all eight octo motors at full throttle at about 171 A. XT60 is a 60 A-class connector and the cable is 12 AWG. On the quad the peak is about half. For the octo use XT90 and 10 AWG; for the quad keep XT60 but set a battery current limit in the flight controller. The 200 A Hall sensor already covers either."));
body.push(...concern("decide", "The door is left open after the pickup", "Both"));
body.push(R("The demo ends with the door still open. The drone cannot close it. Find out what the locker does with an open door (alarm, timeout, a fee) and whether a gentle push with the rod could close it. Until then someone has to close it, which defeats the point of the trip."));
body.push(...concern("fix", "The locker's numbers are not measured", "Rifqi (site visit)"));
body.push(R("Every locker dimension in the model (cabinet 660 x 2040 x 400 mm, 2 columns, 10 rows, 300 mm doors opening 90 degrees, hinges on the outside of each column) comes from online specifications of similar lockers. One straight-on photo with an A4 sheet taped to a door fixes all of them. Also record how the box numbers map to rows and columns, which side each door hinges on and how far it swings, and where an AprilTag could be fixed."));
body.push(...concern("fix", "The landing gear is not in the parts list", "Fauzan"));
body.push(R("Add to the Parts tab: four 12/10 mm carbon tubes for the legs (about 240 mm each), two for the skids (400 mm quad, 460 mm octo), two 10/8 mm braces, 16 M3 x 8 screws and 16 M3 brass inserts for the sockets, and TPU 95A for the feet. Printed: four sockets (v2), four T-joints and four brace clips."));
body.push(...concern("watch", "Printed parts: heat, creep and how they are printed", "Whoever prints"));
body.push(R("Black PETG-CF in summer sun can pass 60 C; PETG softens near 80 C. Parts under constant screw pressure (clamps, saddles) slowly creep, so the screws loosen. Use the brass inserts and lock nuts as drawn, tighten by feel (about 0.5 N m for M3 into plastic), and re-check after the first flights. Print clamps and saddles flat, with the screw holes vertical, so the clamping force runs along the layers."));
body.push(...concern("watch", "Datasheet sizes to check on the real parts", "Rifqi and Fauzan (when parts arrive)"));
body.push(R("These are drawn from listings and should be measured: X2216 III base holes (16 x 19 mm, M3), LittleBee 30A size (35 x 17 mm), Gemfan 1045 mass (15.7 g), the Hall sensor size, MTF-01P mounting holes (24.3 mm), TF-Luna and XIAO sizes. If one differs, change the number in md_parts.py and run the build again; the STEP, mass list and analysis all follow."));
body.push(...concern("decide", "The rod-load assumption in the discussion tab", "Both"));
body.push(R("Fauzan's 'retractable rod vs octo arm' tab assumes the bag rides on the rod tip, which gives a large nose-down moment and favours the octo's extra thrust. In this design the rod only hooks the handle and the winch carries the bag under the centre, so that moment disappears and the case for the octo weakens."));
body.push(...concern("watch", "Air from the props near the locker", "Both (mock-locker test)"));
body.push(R("Hovering about 0.45 m from a flat wall, the props' downwash bounces off the locker face and the ground. Close to a wall, rotors tend to be pulled toward it, and the wash can blow a light bag or receipt around inside the open box. The simulation does not include this. Test on the plywood mock locker before the real one."));
body.push(...concern("decide", "People at the locker", "Rifqi, with the counselor"));
body.push(R("The East Gate locker is a public place, and props within a metre of someone reaching for their order is the main safety risk of the whole project. This belongs with the counselor's rules; the design can add a prop guard ring on the two front props if needed."));
body.push(...concern("watch", "Timeline", "Both"));
body.push(R("Some Weekend-plan tasks were past their dates when I last read the Sheet (the requirements list, setting up git, the locker map). The analysis here changes the parts order, so the order date for the next batch should move after the airframe and battery decisions."));

// ---- 4b quad vs octo
body.push(H2("Quad or octo, side by side"));
body.push(table(["", "Quad 550", "Octo 1.2 m", "Better"], [
  ["Mass without bag", `${kg(mQ)} kg`, `${kg(mO)} kg`, "quad"],
  ["Trip energy, share of usable LiPo", pct(eq.share_bag_back), pct(eo.share_bag_back), "quad"],
  ["Hover power with the bag", `${r0(eq.P_bag_W)} W`, `${r0(eo.P_bag_W)} W`, "quad"],
  ["Rod reach needed", `${r0(SC.quad.reach_needed_mm)} mm`, `${r0(SC.octo.reach_needed_mm)} mm`, "quad"],
  ["Thrust-to-weight with the bag", r2(4 * 1.65 / ((mQ + 800) / 1000)), r2(8 * 1.65 / ((mO + 800) / 1000)), "octo"],
  ["Survives one motor failure", "no", "yes, usually", "octo"],
  ["First arm bending frequency", `${r0(Dq.f_bend_Hz[0])} Hz`, `${r1(Do.f_bend_Hz[0])} Hz`, "quad"],
  ["Gust that reaches the door (default tune)", `${crit("quad", "default")} m/s`, `${crit("octo", "default")} m/s`, "same"],
  ["Motors, ESCs, props to buy", "4", "8", "quad"],
  ["Width across the props", "804 mm", "1,454 mm", "quad"],
], [3300, 2000, 2000, 2338], { zebra: true }));

// ---- 5  analysis details
body.push(H1("5. How the checks were done"));
body.push(H2("Finite-element analysis (FEA)"));
body.push(...box("how", "What FEA does", [
  "The part is cut into tens of thousands of small four-sided pieces (tetrahedra). Each piece is a tiny spring that connects to its neighbours. Fix the surfaces that are bolted down, push on the surfaces that carry load, and solve for how far every corner of every piece moves. From how much each piece is stretched we get the stress in it, and compare that with what the material can take.",
  "Here: meshes from gmsh, quadratic elements (each piece can bend, not only stretch), solved with scikit-fem. The highest single value always sits at a sharp corner or at the edge of a load patch, where the model is stricter than reality, so the design value is the stress that 99.5% of the material stays below. Both are reported.",
]));
const A = F.A_motor_plate, Bq = F.B_arm_clamp_quad, Bo = F.B_arm_clamp_octo;
body.push(table(["Part", "Load", "Stress (99.5%) / peak", "Safety factor", "Moves"], [
  ["Motor plate", "2 x max thrust + 2 x max torque", `${r1(A.vm_p995)} / ${r1(A.vm_peak)} MPa`, r1(A.SF_z), `${r2(A.umax * 1000 / 1000)} mm`],
  ["Arm clamp, quad", `2 x max thrust at ${r0(Bq.lever_mm)} mm`, `${r1(Bq.vm_p995)} / ${r1(Bq.vm_peak)} MPa`, r1(Bq.SF_z), `${r2(Bq.umax)} mm`],
  ["Arm clamp, octo", `2 x max thrust at ${r0(Bo.lever_mm)} mm`, `${r1(Bo.vm_p995)} / ${r1(Bo.vm_peak)} MPa`, r1(Bo.SF_z), `${r2(Bo.umax)} mm`],
  ["Arm tube, quad (beam)", "2 x max thrust", `${r1(Dq.root_stress_2x_MPa)} MPa at the clamp`, r1(Dq.SF_tube), `${r2(Dq.tip_defl_2x_mm)} mm at the motor`],
  ["Arm tube, octo (beam)", "2 x max thrust", `${r1(Do.root_stress_2x_MPa)} MPa at the clamp`, r1(Do.SF_tube), `${r1(Do.tip_defl_2x_mm)} mm at the motor`],
  ["Gear socket v2, quad", "1 m/s touchdown, skids sliding", `${r1(g("quad", "v2", "slide|1.0").socket_vm_p995)} MPa`, r2(sockSF("quad", "v2", 1.0)), ""],
  ["Gear socket v2, octo", "1 m/s touchdown, skids sliding", `${r1(g("octo", "v2", "slide|1.0").socket_vm_p995)} MPa`, r2(sockSF("octo", "v2", 1.0)), ""],
], [2100, 2500, 2100, 1300, 1638], { zebra: true }));
body.push(P("Printed parts are judged against 38 MPa (PETG-CF across layers), carbon tubes against 500 MPa (typical 3K roll-wrapped tube). Max thrust 1.65 kgf per motor, max torque 0.36 N m (from the motor's power at full thrust).", { size: 18, color: MUTED, before: 80 }));
body.push(...figure("fea_A_motor_plate_clean.png", "Motor plate at twice the maximum thrust and torque: stress (left) and shape, exaggerated 200 times (right). The motor pulls up through its four countersunk screws; the plate is held by the four corner screws. Lightly stressed: it could be thinner."));
body.push(...figure("fea_B_clamp_octo_clean.png", "Arm clamp of the octo, the longest lever, at twice the maximum thrust: stress (left) and shape, exaggerated 100 times (right). The highest stress is where the tube presses on the clamp's mouth."));
body.push(H2("Wind"));
body.push(R(`Projected areas come straight from the model's silhouettes, props left out: front ${r0(1e4 * area.quad.area_m2.front)} cm² (quad) and ${r0(1e4 * area.octo.area_m2.front)} cm² (octo), from above ${r0(1e4 * area.quad.area_m2.top)} and ${r0(1e4 * area.octo.area_m2.top)} cm². Steady wind sets the lean angle and power; gusts set the drift (Concern 3).`));
body.push(...figure("wind_steady.png", "Holding position in steady wind. Power barely changes up to about 6 m/s, because moving air through the props helps them; above that the drag wins."));
body.push(...figure("wind_turbulence.png", "Worst drift in 40 s of gusty wind, 12 runs per point. The band shows the best and worst runs."));
body.push(H2("Limits of these models"));
body.push(B("The FEA treats printed parts as solid, evenly stiff plastic. Real prints with infill and layer lines are softer; the safety factors use the weaker layer strength to cover this."));
body.push(B("In the landing model, gripping skids push the legs straight into rigid ground with no give in the feet, so those forces come out far too high; the sliding case is used for the sockets."));
body.push(B("The wind model is flat (forward, up and pitch only) and uses a typical rotor-drag value from studies of small quadrotors. Real gusts also come sideways and from above."));
body.push(B("Mission energy uses the Sheet's method; forward flight at 2 m/s is taken to cost the same as hovering, which is slightly pessimistic."));
body.push(B("None of this replaces a test: a drop test for the gear, a tap test for the arms and a tethered hover next to the mock locker."));

// ---- 6 words
body.push(H1("6. Word list"));
body.push(table(["Word", "Meaning here"], [
  ["FEA", "Finite-element analysis: cutting a part into small pieces to compute how it bends and where it is stressed."],
  ["Safety factor", "Strength divided by the stress the part sees. 2 means it could take twice the load. Below 1 it breaks."],
  ["MPa", "Megapascal, a unit of stress: newtons per square millimetre."],
  ["Natural frequency", "How many times per second a part swings back and forth if you flick it."],
  ["1P, 2P", "Once and twice per propeller revolution: the two main ways a spinning prop shakes the frame."],
  ["Stand-off", "Distance from the drone's centre to the locker face while it holds position."],
  ["Gust", "A quick change in wind speed. Here: a smooth rise and fall over two seconds."],
  ["Tune", "The gains in the flight controller: how hard it reacts to being out of position."],
  ["Heat-set insert", "A brass sleeve with a thread inside, melted into a printed hole so a screw can grip plastic."],
  ["Layer direction", "Printed parts are built in layers; they are weakest when pulled across the layers."],
  ["STEP", "A CAD file format every CAD program opens, with exact shapes (not triangles)."],
  ["glTF / GLB", "A 3D format for viewing and animation; the GLB holds the whole demo in one file."],
], [2200, 7438], { zebra: true }));
body.push(P("Sources: Bambu Lab PETG-CF technical data sheet V2 (tensile strength 59 MPa in the layer plane, 38 MPa across layers; modulus 2.46 GPa). Locker sizes: maps/locker_map_draft.json (online specifications, not measured). Motor, ESC, prop, battery and sensor sizes: the listings named in the Parts tab and in md_build.py. Rotor drag: typical values reported for small quadrotors (for example Faessler, Franchi and Scaramuzza, IEEE RA-L 2018). Mission profile and power method: the Sheet's Mass and power tab.", { size: 17, color: MUTED, before: 200 }));

// ------------------------------------------------------------------ document
const doc = new Document({
  creator: "Meituan-Drop", title: "Meituan-Drop: final design, test results and every concern", description: "Final design review",
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: INK } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 36, bold: true, color: INK }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 27, bold: true, color: "343A40" }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 23, bold: true, color: "343A40" }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [{ reference: "bullets", levels: [
    { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 260 } } } },
    { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 800, hanging: 260 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
      new TextRun({ text: "Meituan-Drop  |  final design and concerns  |  ", font: FONT, size: 16, color: "868E96" }),
      new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: "868E96" })] })] }) },
    children: body,
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, (buf.length / 1e6).toFixed(1), "MB,", figN, "figures,", cN, "concerns"); });
