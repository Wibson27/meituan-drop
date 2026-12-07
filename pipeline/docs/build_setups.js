// Meituan-Drop: which setups work, quad vs octo (offline Word file). Every number comes from ../v2/setups_results.json.
const fs = require("fs");
const path = require("path");
const { Document, Packer, Paragraph, TextRun, AlignmentType, HeadingLevel, LevelFormat, Footer, PageNumber } = require("docx");
const H = require("./doc_helpers.js");
const { V2, CW, T, P, R, H1, H2, B, figure, table, gap, box, MUTED, FONT } = H;

const OUT = process.argv[2] || path.join(__dirname, "Meituan-Drop setups that work.docx");
const J = (f) => JSON.parse(fs.readFileSync(path.join(V2, f), "utf8"));
const S = J("setups_results.json"), F = J("fea_results.json");
const V8 = J("variant_8k_results.json"), BC = J("bay_clearance.json"), W8 = J("wind_results_8k.json"), G = J("fea_gear_results.json");
const RP = J("real_packs_fit.json"), FL = fs.existsSync(path.join(V2, "fea_light2_results.json")) ? J("fea_light2_results.json") : null;
const SUM8 = J("meituan_drop_quad8k_final_summary.json"), PD = J("print_density_quad8k.json").parts;
const CL8 = { parts: J("clash_quad8k.json"), fasteners: J("clash_fast_quad8k.json") };
const pdf = (key, set) => PD[key].factors[set].toFixed(2);
const SC = { quad: J("meituan_drop_quad_final_scene.json"), octo: J("meituan_drop_octo_final_scene.json") };
const pct = (x) => `${Math.round(100 * x)}%`, r0 = (x) => Math.round(x).toLocaleString("en-GB"), r2 = (x) => (Math.round(100 * x) / 100).toFixed(2);
const kg = (g) => (g / 1000).toFixed(2);

const r1 = (x) => (Math.round(10 * x) / 10).toFixed(1);
// every verdict the text states is checked against the data, so the words cannot drift from the numbers
function need(r, v) { if (r.verdict !== v) throw new Error(`text says ${v} but data says ${r.verdict}: ${r.kind} ${r.battery} ${r.weight} ${r.mission} ${r.props}`); return r; }
const q8 = (mis, pr = "10 in") => V8.cad.quad8k.rows.find((x) => x.mission === mis && x.props === pr);
function row(kind, bat, w, mis, pr = "10 in") {
  const r = S[kind].rows.find((x) => x.battery === bat && x.weight === w && x.mission === mis && x.props === pr);
  if (!r) throw new Error(`missing ${kind} ${bat} ${w} ${mis} ${pr}`);
  return r;
}
const WORD = { PASS: "works", MARGINAL: "marginal", FAIL: "does not work" };
const count = (kind, v) => S[kind].rows.filter((x) => x.verdict === v).length;
const tries = (r) => `${r.retries} spare ${r.retries === 1 ? "try" : "tries"}`;
// energy cost of waiting longer at the locker, per 30 s, as a share of the usable battery
const waitCost = (r) => { const m = r.empty_g / 1000, mb = r.takeoff_g / 1000; const Pe = r.P_hover_bag_W * Math.pow(m / mb, 1.5); return Pe * 30 / 3600 / r.usable_Wh; };

// the setups referred to in the text
const q = {
  as: row("quad", "LiPo 5200", "as designed", "Sheet"), ops: row("quad", "LiPo 5200", "as designed", "both"), fast: row("quad", "LiPo 5200", "as designed", "3 m/s"),
  short: row("quad", "LiPo 5200", "as designed", "short hovers"), opsL: row("quad", "LiPo 5200", "lighter build", "both"), fastL: row("quad", "LiPo 5200", "lighter build", "3 m/s"),
  p65fast: row("quad", "LiPo 6500", "as designed", "3 m/s"), p8kL: row("quad", "LiPo 8000", "lighter build", "Sheet"), p8k: row("quad", "LiPo 8000", "as designed", "Sheet"), li2: row("quad", "Li-ion 4S2P", "as designed", "Sheet"),
  li2L11: row("quad", "Li-ion 4S2P", "lighter build", "Sheet", "11 in"), li3: row("quad", "Li-ion 4S3P", "lighter build", "Sheet"), twoX: row("quad", "2x LiPo 5200", "lighter build", "Sheet"),
};
const o = {
  as: row("octo", "LiPo 5200", "as designed", "Sheet"), fast: row("octo", "LiPo 5200", "as designed", "3 m/s"), ops: row("octo", "LiPo 5200", "as designed", "both"),
  opsL: row("octo", "LiPo 5200", "lighter build", "both"), opsL11: row("octo", "LiPo 5200", "lighter build", "both", "11 in"),
  p65ops: row("octo", "LiPo 6500", "as designed", "both"), p65opsL: row("octo", "LiPo 6500", "lighter build", "both"), p8kL3: row("octo", "LiPo 8000", "lighter build", "3 m/s"), p8kLsheet: row("octo", "LiPo 8000", "lighter build", "Sheet"),
  p8k3: row("octo", "LiPo 8000", "as designed", "3 m/s"), asL: row("octo", "LiPo 5200", "lighter build", "Sheet"),
  twoXL: row("octo", "2x LiPo 5200", "lighter build", "Sheet"), twoX: row("octo", "2x LiPo 5200", "as designed", "Sheet"),
  li3L: row("octo", "Li-ion 4S3P", "lighter build", "Sheet"), li3: row("octo", "Li-ion 4S3P", "as designed", "Sheet"), li2L: row("octo", "Li-ion 4S2P", "lighter build", "Sheet"),
  li2: row("octo", "Li-ion 4S2P", "as designed", "Sheet"),
};
const D8 = { sheet: q8("Sheet"), sheet11: q8("Sheet", "11 in"), fast: q8("3 m/s"), short: q8("short hovers"), both: q8("both") };
[q.ops, q.fastL, q.opsL, q.p65fast, q.li2L11, o.opsL11, o.p8k3, o.p8kL3, o.p65opsL, o.twoXL, o.li3L].forEach((r) => need(r, "PASS"));
[q.fast, q.p8k, q.li2, q.li3, o.ops, o.opsL, o.p65ops, o.p8kLsheet].forEach((r) => need(r, "MARGINAL"));
[q.as, q.short, q.twoX, o.as, o.asL, o.fast, o.li2, o.li2L, o.twoX, o.li3].forEach((r) => need(r, "FAIL"));
Object.values(D8).forEach((r) => need(r, "PASS"));
const octoCanopy = Math.ceil(S.octo.fit["LiPo 8000"].box_mm[2] - S.octo.fit["LiPo 8000"].free_height_mm);
const sheetBestLiPo5200 = (kind) => Math.min(...["as designed", "lighter build"].map((w) => row(kind, "LiPo 5200", w, "Sheet").share));
const fitOf = (kind, bat) => S[kind].fit[bat];
function fitText(kind, bat) {
  if (kind === "quad" && bat === "LiPo 8000") return "drawn: 50 mm tray, canopy 80 mm tall (Section 7)";
  const f = fitOf(kind, bat), [dx, dy, h] = f.box_mm;
  const parts = [];
  if (f.fits && !f.new_tray) return "fits as drawn";
  if (dx > 60 && f.clashes.some(([n]) => /gps|nose|catch/.test(n))) return "does not fit: the pair is too wide for the space between the GPS mast and the nose sensors";
  if (f.free_length_mm < dy - 1) return `does not fit: only ${r0(f.free_length_mm)} mm of length under the canopy for a ${dy} mm pack`;
  if (f.new_tray) parts.push(`new tray (${dx} x ${dy} mm)`);
  if (h > f.free_height_mm + 0.5) parts.push(`canopy ${Math.ceil(h - f.free_height_mm)} mm taller, or the upward lidar moved`);
  if (dy > 142) parts.push("leads leave from the side, not the end");
  return parts.length ? parts.join("; ") : "fits after a small change";
}

const body = [];
// ---------------------------------------------------------------- title
body.push(new Paragraph({ spacing: { before: 400, after: 100 }, children: [T("MEITUAN-DROP", { bold: true, size: 22, color: "E8590C" })] }));
body.push(new Paragraph({ spacing: { after: 120 }, children: [T("Which setups work: quad and octo", { bold: true, size: 48 })] }));
body.push(P("Every combination of battery, build weight, mission profile and prop size, checked against the battery, thrust, current and size limits, for both airframes. Prices left out on purpose.", { size: 22, color: MUTED, after: 240 }));
body.push(...box("how", "The answer", [
  `**Quad:** it works with the battery already chosen if it flies the open stretches at 3 m/s and the locker door is opened as the drone arrives: ${pct(q.ops.share)} of the usable battery, ${tries(q.ops)}. To keep the Sheet's mission exactly as planned, it takes a **CNHL 8000 mAh hard-case LiPo with the lighter build**. That quad is now drawn in full (Section 7): ${r0(V8.cad.quad8k.total_g)} g, ${pct(D8.sheet.share)} of the battery per trip, ${tries(D8.sheet)}, no clashes.`,
  `**Octo:** the chosen battery cannot do the Sheet's mission at any weight (best ${pct(sheetBestLiPo5200("octo"))}). With it, the octo needs four changes together: 3 m/s, door opened on arrival, the lighter build and 11-inch props (${pct(o.opsL11.share)}). The same CNHL 8000 pack works at 3 m/s (${pct(o.p8k3.share)}, or ${pct(o.p8kL3.share)} with the lighter build) but needs a canopy about ${octoCanopy} mm taller. Keeping the Sheet's mission needs two 5200 packs in parallel (${pct(o.twoXL.share)}) or a 4S3P Li-ion (${pct(o.li3L.share)}), both with the lighter build, both close to the 4 kg line.`,
  `**How they compare:** the quad reaches a working setup with fewer and smaller changes, and it is the one drawn with the bigger pack. The octo has room and thrust for bigger batteries, so it has a similar number of working setups (${count("octo", "PASS")} against the quad's ${count("quad", "PASS")} of 96), but every one of them needs a new pack, a lighter build or new props.`,
]));
body.push(table(["", "Quad 550", "Octo 1.2 m"], [
  ["Working setup with the chosen LiPo", `3 m/s, door opened on arrival\n**${pct(q.ops.share)}**, ${tries(q.ops)}`, `3 m/s, door opened on arrival, lighter build, 11-inch props\n**${pct(o.opsL11.share)}**, ${tries(o.opsL11)}`],
  ["Working setup that keeps the Sheet mission", `CNHL 8000 + lighter build, **drawn**: **${pct(D8.sheet.share)}**, ${tries(D8.sheet)}`, `2 x LiPo 5200 + lighter build: **${pct(o.twoXL.share)}**, ${tries(o.twoXL)}`],
  ["Take-off mass in that setup", `${kg(D8.sheet.takeoff_g)} kg`, `${kg(o.twoXL.takeoff_g)} kg`],
  ["Thrust-to-weight in that setup", r2(D8.sheet.tw_eff), r2(o.twoXL.tw_eff)],
  ["The CNHL 8000 pack on this drone", `Sheet mission ${pct(D8.sheet.share)}; 3 m/s ${pct(D8.fast.share)}; both mission changes ${pct(D8.both.share)}`, `3 m/s ${pct(o.p8k3.share)} (${pct(o.p8kL3.share)} lighter); Sheet mission ${pct(o.p8kLsheet.share)}, marginal; canopy +${octoCanopy} mm, not drawn`],
  ["Rod reach needed (10-inch / 11-inch props)", `${r0(SC.quad.reach_needed_mm)} / ${r0(SC.quad.reach_needed_mm + 12.7)} mm`, `${r0(SC.octo.reach_needed_mm)} / ${r0(SC.octo.reach_needed_mm + 12.7)} mm`],
  ["Setups of 96 that work / are marginal / fail", `${count("quad", "PASS")} / ${count("quad", "MARGINAL")} / ${count("quad", "FAIL")}`, `${count("octo", "PASS")} / ${count("octo", "MARGINAL")} / ${count("octo", "FAIL")}`],
], [3000, 3319, 3319], { zebra: true }));
body.push(P("6 December 2026, second version. Masses from the CAD with each print's measured density: quad " + r0(S.quad.empty_cad_g) + " g, octo " + r0(S.octo.empty_cad_g) + " g, quad drawn for the 8000 pack " + r0(V8.cad.quad8k.total_g) + " g, all without the bag.", { size: 18, color: MUTED, before: 160 }));
body.push(...box("warn", "What changed since the first version of this file", [
  "**The 8000 mAh option is a real pack now, not an estimate.** Six 8000 mAh 4S packs on sale were checked in the CAD (Section 7). The CNHL Racing Series 120C hard case (139 x 47 x 48 mm, 652 g) is the shortest and lightest, and the only one that fits the tray as drawn. The others are 155-170 mm long and 735-802 g.",
  `**Print masses are measured, not assumed.** The first version took every structural print as 80% of solid plastic. Each printed part has now been meshed and the share of it within the solid walls measured. Thin parts are mostly wall, so they print heavier: the quad goes from 2,286 to ${r0(S.quad.empty_cad_g)} g and the octo from 3,592 to ${r0(S.octo.empty_cad_g)} g.`,
  `**The lighter build is redefined.** Printing with 4 walls and sparse infill barely helps, because 4 walls fill most of these thin parts. The lighter build is now 2 walls + 15% gyroid on the lightly loaded prints, plus titanium screws and nuts: ${r0(S.quad.savings_g.titanium_screws + S.quad.savings_g.lighter_prints)} g off the quad, ${r0(S.octo.savings_g.titanium_screws + S.octo.savings_g.lighter_prints)} g off the octo, measured part by part.`,
  "**Percentages moved by 1-3 points.** Quad, chosen LiPo with both mission changes: 63% before, " + pct(q.ops.share) + " now. Octo, four changes: 65% before, " + pct(o.opsL11.share) + " now. Octo, 6500 mAh class with both mission changes: 68% before, " + pct(o.p65ops.share) + " now, which tips it from working to marginal; with the lighter build it works again (" + pct(o.p65opsL.share) + ").",
]));

// ---------------------------------------------------------------- must-dos
body.push(H1("1. Must-dos, whatever setup you pick"));
body.push(R("These do not depend on the battery. Each points to the concern in the main report where it is explained."));
body.push(table(["", "Quad 550", "Octo 1.2 m"], [
  ["Pick a setup that works", "From Section 2 (the chosen LiPo works with the mission changes)", "From Section 2 (the chosen LiPo alone does not work)"],
  ["Rod (Concern 2)", `Reach ${r0(SC.quad.reach_needed_mm)} mm; hooks the handle only, the winch carries the bag`, `Reach ${r0(SC.octo.reach_needed_mm)} mm; same principle, much harder to keep stiff`],
  ["Wind (Concern 3)", "Wind rule (no approach above 3 m/s or gusting), abort if it drifts 75 mm toward the door, tight position tune", "Same: in the simulation both drift the same in a gust"],
  ["Landing (Concern 4)", "Socket v2 printed solid, base-down; land at 0.5 m/s", "Same"],
  ["Vibration (Concern 5)", `Balance props; rpm notch filter (arms bend at ${r0(F.D_arm_quad.f_bend_Hz[0])} Hz, inside the climb/brake speed range)`, `Balance props; rpm notch filter; arms bend at ${(Math.round(F.D_arm_octo.f_bend_Hz[0] * 10) / 10).toFixed(1)} Hz, so 25 mm arms are worth it`],
  ["Radio (Concern 8)", "Video off 2.4 GHz", "Same"],
  ["Power wiring (Concern 9)", "XT60 is fine for the 5200; the CNHL 8000 comes with XT90, so the drone gets an XT90 too (drawn); current limit if you go Li-ion", "XT90 and 10 AWG for any LiPo setup; current limit for any Li-ion setup"],
  ["Weight line", "Stays well under 4 kg in every setup", "2 x LiPo and 4S3P Li-ion only stay under 4 kg with the lighter build"],
  ["Locker (Concern 11)", "Measure the locker before building the rod", "Same"],
], [2100, 3769, 3769], { zebra: true }));

// ---------------------------------------------------------------- what was checked
body.push(H1("2. What was checked"));
body.push(R("Each drone was run through **96 setups**: 6 batteries x 2 build weights x 4 mission profiles x 2 prop sizes. A setup **works** when all of these hold:"));
body.push(B(`**Energy:** one dorm-locker-dorm trip, carrying the bag on the way back, uses 70% of the usable battery or less (usable = 80% of the pack). 70-85% is **marginal**: it works on a calm day with a fresh pack but leaves almost nothing for a second try at the locker.`));
body.push(B("**Thrust:** thrust-to-weight with the bag is 2.0 or more, counting the battery's current limit. 1.8-2.0 is marginal."));
body.push(B("**Current:** the pack can supply at least 1.84 times the hover current with the bag, which is what it takes to make 1.5 times hover thrust."));
body.push(B("**Light class:** empty mass with battery 4,000 g or less and take-off 7,000 g or less, the line the Sheet uses. Confirm the exact rule with the counselor."));
body.push(B("**Fit:** the pack, drawn as a box, is placed on the tray in the CAD and checked against every part around it."));
body.push(...box("how", "Why the current limit matters for Li-ion", [
  "A Li-ion cell stores more energy per gram than a LiPo but cannot give it out as fast: a Molicel P45B is rated 45 A, so two in parallel give 90 A. To make more thrust the motors need more power, and power is voltage times current. So the pack's current rating caps the thrust the drone can make, however strong the motors are.",
  "Power grows with thrust to the power 1.5, so thrust grows with current to the power 2/3. On the octo with a 4S2P pack, 90 A is only 2.1 times its hover current, which allows 1.7 times hover thrust: not enough to fight a gust with the bag on.",
]));
body.push(H2("The options"));
body.push(table(["Battery", "Mass", "Energy", "Current", "Size (mm)", "Where the numbers come from"], S.batteries.map((b) => [b.name, `${r0(b.mass * 1000)} g`, `${r0(b.Wh)} Wh`, `${r0(b.I_cont)} A`, b.dims.join(" x "), b.note]),
  [2700, 900, 900, 900, 1500, 2738], { zebra: true }));
body.push(gap(120));
body.push(table(["Mission profile", "What it means in practice"], [
  ["Sheet", "As planned: 300 m each way plus 20% detour at 2 m/s, 55 m of climbing and descending, 90 s at the locker, 45 s at home."],
  ["3 m/s", "Fly the open stretches at 3 m/s. Stopping from 3 m/s takes about 2.1 m including reaction time; the TF-Luna sees 3-4 m in sun, so this is still inside what the sensors cover, with less margin."],
  ["Short hovers", "Tap Open in the Meituan app when the drone reports it is about 20 s out, so the door is already open on arrival: 45 s at the locker, 25 s to lower the bag at home."],
  ["Both", "3 m/s and short hovers together."],
], [2000, 7638], { zebra: true }));
body.push(gap(120));
body.push(table(["Other changes", "What it means"], [
  ["Lighter build", `Titanium (grade 5) M3 screws and nuts: ${r0(S.quad.savings_g.titanium_screws)} g off the quad, ${r0(S.octo.savings_g.titanium_screws)} g off the octo. The lightly loaded prints (arm clamps, motor-mount saddles and caps, rod rail, winch housing, battery tray, GPS mast base) printed with 2 walls and 15% gyroid instead of their design settings: ${r0(S.quad.savings_g.lighter_prints)} g / ${r0(S.octo.savings_g.lighter_prints)} g, measured part by part. Landing-gear sockets, motor plates, T-joints and brace clips keep their settings.`],
  ["11-inch props", "11 x 4.7 in props sweep 21% more air, so the same weight needs about 9% less power. They clear the frame on both drones (110 mm between tips on the quad). They move the front prop tip 13 mm forward, so the rod must reach 13 mm more. Check the motor's current at 11 in on 4S before buying: the model assumes the same 1.65 kgf maximum."],
], [2000, 7638], { zebra: true }));

// ---------------------------------------------------------------- the matrix
body.push(...box("how", "Why fewer walls, not less infill, makes a print lighter", [
  "A 3D printer draws each part's outline as solid lines first (the walls, about 0.45 mm each) and only then fills the inside with a sparse lattice (the infill). The infill percentage only applies to what is left inside the walls.",
  "Most parts on these drones are thin: the battery tray is 3 mm, the brace clips and the winch housing have 2-3 mm walls. With 4 walls (1.8 mm) from each face, the walls already meet in the middle and there is no inside left to make sparse. That is why the lighter build uses 2 walls.",
]));
body.push(...box("math", "Effective density of a print", [
  "density = wall share + infill x (1 - wall share)",
  "wall share = volume within (walls x 0.45 mm) of the surface, measured on each part's mesh",
  "",
  `Arm clamp, design (5 walls, 60% gyroid):  ${pdf("quad8k:clamp_top", "5w_60")} of solid`,
  `Arm clamp, lighter (2 walls, 15% gyroid): ${pdf("quad8k:clamp_top", "2w_15")} of solid`,
  `Battery tray, 3 walls / 25%:  ${pdf("tray8k", "3w_25")};   2 walls / 15%: ${pdf("tray8k", "2w_15")};   4 walls / 15%: ${pdf("tray8k", "4w_15")}`,
  `Rod rail, 3 walls / 25%:      ${pdf("quad8k:rail", "3w_25")};   2 walls / 15%: ${pdf("quad8k:rail", "2w_15")};   4 walls / 15%: ${pdf("quad8k:rail", "4w_15")}`,
]));
body.push(H1("3. All 96 setups, both drones"));
body.push(R("Each cell is one setup. The big number is the share of the usable battery one trip uses. Green works, amber is marginal, red does not work; the small text says why (or how many spare tries at the locker the leftover energy allows)."));
body.push(...figure("setups_matrix_quad.png", "Quad 550: every setup. Rows: battery and build weight. Columns: mission profile, with the chosen 10-inch props on the left and 11-inch props on the right."));
body.push(...figure("setups_matrix_octo.png", "Octo 1.2 m: the same 96 setups."));
body.push(...figure("setups_ladder.png", "The shortest paths from the design as it stands to a working setup, one change at a time, coloured by the full verdict."));

// ---------------------------------------------------------------- per drone
function setupTable(rows) {
  return table(["Setup", "Battery used", "Thrust-to-weight", "Take-off", "Spare tries", "Verdict"], rows.map(([lab, r]) => [lab, pct(r.share), r2(r.tw_eff), `${kg(r.takeoff_g)} kg`, String(r.retries), `**${WORD[r.verdict]}**`]),
    [3600, 1150, 1250, 1150, 1100, 1388], { zebra: true });
}
body.push(H1("4. Quad 550: what works"));
body.push(...box("math", "Quad 550 in numbers", [
  `Empty mass with the chosen LiPo        ${r0(S.quad.empty_cad_g)} g`,
  `Hover power with the bag               ${r0(q.as.P_hover_bag_W)} W   (${r0(q.as.I_hover_A)} A from a 4S pack)`,
  `One trip, Sheet mission                ${r0(q.as.E_back_Wh * 10) / 10} Wh of ${r0(q.as.usable_Wh * 10) / 10} Wh usable = ${pct(q.as.share)}`,
  `Every extra 30 s at the locker costs   ${pct(waitCost(q.as))} of the battery`,
]));
body.push(H2("Doable setups"));
body.push(setupTable([
  ["Chosen LiPo, 3 m/s, door opened on arrival", q.ops],
  ["Chosen LiPo, lighter build, 3 m/s", q.fastL],
  ["Chosen LiPo, lighter build, 3 m/s, door opened on arrival", q.opsL],
  ["LiPo 6500 class, 3 m/s", q.p65fast],
  ["CNHL 8000, lighter build, Sheet mission (drawn, Section 7)", D8.sheet],
  ["CNHL 8000, lighter build, 3 m/s (drawn)", D8.fast],
  ["Li-ion 4S2P, lighter build, 11-inch props, Sheet mission", q.li2L11],
]));
body.push(gap(120));
body.push(B(`**Smallest change: no new parts.** Fly 3 m/s on the open stretches and have the door open when the drone arrives: ${pct(q.ops.share)}. Either change alone is not enough (${pct(q.fast.share)} and ${pct(q.short.share)}). With the lighter build, 3 m/s alone is enough (${pct(q.fastL.share)}).`));
body.push(B(`**More margin without changing the mission:** the CNHL 8000 mAh hard case with the lighter build: ${pct(D8.sheet.share)} as drawn, ${tries(D8.sheet)}, and ${pct(D8.both.share)} if you also make both mission changes. It needs a 50 mm tray and an 80 mm canopy; Section 7 has the whole drone.`));
body.push(B(`**Most margin:** Li-ion 4S2P with the lighter build and 11-inch props (${pct(q.li2L11.share)}, ${tries(q.li2L11)}). It needs ${fitText("quad", "Li-ion 4S2P")}, plus a battery current limit in the flight controller.`));
body.push(H2("What does not work on the quad"));
body.push(B(`**The chosen LiPo with the Sheet mission:** ${pct(q.as.share)}; ${pct(row("quad", "LiPo 5200", "lighter build", "Sheet").share)} even with the lighter build.`));
body.push(B(`**Two 5200 packs in parallel:** the energy would be fine (${pct(q.twoX.share)}), but the pair ${fitText("quad", "2x LiPo 5200")}.`));
body.push(B(`**Li-ion 4S2P on its own:** ${pct(q.li2.share)} of the battery, but thrust-to-weight ${r2(q.li2.tw_eff)}: the 90 A pack limits it. It becomes a working setup only with the lighter build and 11-inch props, which lower the current the drone needs.`));
body.push(B(`**Li-ion 4S3P:** plenty of energy (${pct(q.li3.share)}), but at ${kg(q.li3.takeoff_g)} kg the four motors only reach thrust-to-weight ${r2(q.li3.tw_eff)}: marginal at best.`));
body.push(B(`**The CNHL 8000 without the lighter build:** ${pct(q.p8k.share)} of the battery and thrust-to-weight ${r2(q.p8k.tw_eff)}, both marginal. The 238 g heavier pack needs the ${r0(S.quad.savings_g.titanium_screws + S.quad.savings_g.lighter_prints)} g the lighter build takes off, for thrust as much as for energy.`));

body.push(H1("5. Octo 1.2 m: what works"));
body.push(...box("math", "Octo 1.2 m in numbers", [
  `Empty mass with the chosen LiPo        ${r0(S.octo.empty_cad_g)} g`,
  `Hover power with the bag               ${r0(o.as.P_hover_bag_W)} W   (${r0(o.as.I_hover_A)} A from a 4S pack)`,
  `One trip, Sheet mission                ${r0(o.as.E_back_Wh * 10) / 10} Wh of ${r0(o.as.usable_Wh * 10) / 10} Wh usable = ${pct(o.as.share)}`,
  `Every extra 30 s at the locker costs   ${pct(waitCost(o.as))} of the battery`,
]));
body.push(H2("Doable setups"));
body.push(setupTable([
  ["Chosen LiPo, lighter build, 11-inch props, 3 m/s, door opened on arrival", o.opsL11],
  ["CNHL 8000, 3 m/s (canopy +" + octoCanopy + " mm)", o.p8k3],
  ["CNHL 8000, lighter build, 3 m/s (canopy +" + octoCanopy + " mm)", o.p8kL3],
  ["LiPo 6500 class, lighter build, 3 m/s, door opened on arrival", o.p65opsL],
  ["2 x LiPo 5200, lighter build, Sheet mission", o.twoXL],
  ["Li-ion 4S3P, lighter build, Sheet mission", o.li3L],
]));
body.push(gap(120));
body.push(B(`**With the chosen battery,** everything has to come together: 3 m/s, door opened on arrival, the lighter build and 11-inch props (${pct(o.opsL11.share)}, ${tries(o.opsL11)}). Without the props it stays marginal (${pct(o.opsL.share)}).`));
body.push(B(`**With the CNHL 8000:** 3 m/s on the open stretches is the only change needed (${pct(o.p8k3.share)}, just inside the 70% line; ${pct(o.p8kL3.share)} with the lighter build). The octo's canopy would have to be about ${octoCanopy} mm taller, the same change drawn for the quad; it is not drawn for the octo.`));
body.push(B(`**With a 6500 mAh-class LiPo:** 3 m/s, door opened on arrival and the lighter build (${pct(o.p65opsL.share)}). Without the lighter build it is marginal (${pct(o.p65ops.share)}). It needs ${fitText("octo", "LiPo 6500")}.`));
body.push(B(`**Keeping the Sheet mission:** two 5200 packs in parallel with the lighter build (${pct(o.twoXL.share)}; ${fitText("octo", "2x LiPo 5200")}), or a 4S3P Li-ion with the lighter build (${pct(o.li3L.share)}; ${fitText("octo", "Li-ion 4S3P")}).`));
body.push(H2("What does not work on the octo"));
body.push(B(`**The chosen LiPo with the Sheet mission:** ${pct(o.as.share)}; at least ${pct(sheetBestLiPo5200("octo"))} whatever the weight. With 3 m/s alone, ${pct(o.fast.share)}.`));
body.push(B(`**Li-ion 4S2P:** the 90 A pack caps thrust-to-weight at ${r2(o.li2.tw_eff)} (${r2(o.li2L.tw_eff)} with the lighter build). Eight motors draw too much current for two cells in parallel. The previous report suggested this pack for the octo; this check rules it out.`));
body.push(B(`**2 x LiPo 5200 or Li-ion 4S3P as drawn:** ${kg(o.twoX.empty_g)} kg and ${kg(o.li3.empty_g)} kg empty, over the 4 kg line. They only work with the lighter build.`));
body.push(B(`**CNHL 8000 with the Sheet mission:** ${pct(o.p8kLsheet.share)} even with the lighter build: marginal.`));

// ---------------------------------------------------------------- fit
body.push(H1("6. Does the pack fit?"));
body.push(R("Each pack was drawn as a box lying crosswise on the tray, the way the 5200 pack sits now, and checked against every part in the CAD: canopy, upward lidar and its cradle, nose bracket, GPS mast base, latches, receiver."));
body.push(table(["Battery", "Quad 550", "Octo 1.2 m"], S.batteries.map((b) => [b.name, fitText("quad", b.id), fitText("octo", b.id)]), [3000, 3319, 3319], { zebra: true }));
body.push(P("A taller canopy is the easiest change for the 40-48 mm packs; the alternative is moving the upward lidar off the battery's footprint. The taller canopy is now drawn for the quad with the CNHL 8000 (Section 7). The 6500 mAh row is still a class estimate (158 mm long): check a real pack against this table before buying.", { size: 18, color: MUTED, before: 100 }));

// ---------------------------------------------------------------- the 8000 quad, drawn
body.push(H1("7. The quad drawn for the CNHL 8000 pack"));
body.push(R(`This is the working setup that keeps the Sheet's mission: the quad 550 with a CNHL 8000 mAh hard-case LiPo and the lighter build. It is drawn part by part like the other two drones, checked for clashes, and run through the same energy, wind and landing checks. The CAD is **meituan_drop_quad8k_final.step**; the quad drawn for the 5200 pack stays as it was.`));
body.push(...figure("hero_quad_vs_8k.png", "Left: the quad drawn for the Gens Ace 5200. Right: the quad drawn for the CNHL 8000, with the canopy 20 mm taller and the lighter build. Everything else is the same."));

body.push(H2("Which 8000 mAh pack"));
body.push(R("Every 4S 8000 mAh pack found on sale was placed crosswise on the tray in the CAD, the way the 5200 pack sits, and checked against every part around it. The pack has to lie across the drone: lengthwise, the GPS mast base and the nose sensors leave less than 90 mm."));
const RProw = (p) => {
  const f8 = RP.fit.quad8k[p.id], f6 = RP.fit.quad[p.id];
  const [L, W] = p.dims;
  const hits = (f) => [...new Set(f.clashes.map(([n]) => /canopy|window/.test(n) ? "canopy" : /lidar|cradle/.test(n) ? "upward lidar" : n.replace(/_.*$/, "")))].join(", ");
  const why = (f, drawn) => {
    if (f.clashes.length && f.clashes.every(([, v]) => v < 5)) return "touches the canopy; needs a longer tray";
    if (f.clashes.length) return "hits the " + hits(f);
    if (L <= 142 && W <= 50) return drawn ? "**fits the drawn tray**" : "fits";
    return `clears the canopy; needs a ${L > 142 ? "longer" : ""}${L > 142 && W > 50 ? ", wider" : W > 50 ? "wider" : ""} tray and the lead slot moved`;
  };
  return [p.id, p.dims.join(" x "), `${r0(p.mass * 1000)} g`, why(f6, false), why(f8, true)];
};
body.push(table(["Pack (4S, 8000 mAh)", "Size (mm)", "Mass", "60 mm canopy", "80 mm canopy"], RP.packs.map(RProw), [2900, 1500, 900, 2169, 2169], { zebra: true }));
body.push(P("Sizes and masses from the sellers' listings (Section 9 lists them). None fits under the 60 mm canopy. Under the 80 mm canopy the CNHL Racing hard case fits the drawn tray; the Gens Ace hard case would also clear the canopy, but needs a 160 mm tray and the lead slot moved, and it is 85 g heavier with an EC5 plug. The CNHL is drawn because it is the lightest and keeps the top plate as it is. Its listing allows 1-5 mm on each size, so the tray and canopy leave room for a pack up to 50 x 142 x 51 mm.", { size: 18, color: MUTED, before: 100 }));
body.push(...box("how", "Why a shorter, taller pack works better here", [
  "The canopy is narrow at the top and wide at the bottom, like a tent. A long pack reaches the sloping sides of the canopy at its ends, whatever its height. A short, tall pack stays in the middle, where the canopy is tallest: making the canopy taller gives it room, and a taller canopy costs only a little plastic.",
  "The CNHL pack is two layers of cells (4S2P: two 4000 mAh cells side by side in each of the four series groups), which is why it is 48 mm tall but only 139 mm long.",
]));

body.push(H2("What changed in the CAD"));
body.push(table(["Part", "Quad for the 5200", "Quad for the CNHL 8000"], [
  ["Battery", "Gens Ace 5200, 132 x 46 x 33 mm, 414 g, XT60", `CNHL Racing 8000 120C hard case, 139 x 47 x 48 mm, 652 g, XT90, 10 AWG leads`],
  ["Battery tray", "48 mm between the side walls", "50 mm between the walls (1.5 mm each side for the size tolerance); same 4 countersunk screws, so the top plate does not change"],
  ["Straps", "2 x 20 mm hook-and-loop", "Same, 15 mm longer to go over the 48 mm pack"],
  ["Canopy", `60 mm tall, ${r0(V8.ledger_g["canopy shell"].quad)} g`, `80 mm tall, ${r0(V8.ledger_g["canopy shell"].quad8k)} g: same shape stretched upward; the windows, latches and lidar cradle move with it`],
  ["Power plug in the frame gap", "XT60", "XT90 (comes on the pack; the drone side gets the mating plug)"],
  ["Nose bracket", "", "Notched round the canopy's front catch: the taller canopy's nose window slopes differently, which moved the bracket 2 mm forward into the catch"],
  ["Screws and nuts", "Steel", `Titanium grade 5, ${Object.entries(SUM8.fasteners).filter(([k]) => /^Titanium/.test(k)).reduce((a, [, n]) => a + n, 0)} pieces`],
  ["Lightly loaded prints", "Design settings (3-6 walls, 25-80% gyroid)", "2 walls, 15% gyroid: arm clamps, motor-mount saddles and caps, rod rail, winch housing, battery tray, GPS mast base"],
], [2200, 3200, 4238], { zebra: true }));
body.push(H2("Where the extra mass goes"));
const LG = V8.ledger_g, lgOrder = ["battery pack", "canopy shell", "tray, pad, straps", "wiring and plugs", "screws, nuts, inserts", "other prints", "everything else"];
body.push(table(["Group", "Quad for the 5200 (g)", "Quad for the CNHL 8000 (g)", "Change (g)"], [
  ...lgOrder.map((k) => [k[0].toUpperCase() + k.slice(1), r0(LG[k].quad), r0(LG[k].quad8k), (LG[k].change >= 0 ? "+" : "") + r0(LG[k].change)]),
  ["**Total, without the bag**", `**${r0(V8.cad.quad.total_g)}**`, `**${r0(V8.cad.quad8k.total_g)}**`, `**+${r0(V8.cad.quad8k.total_g - V8.cad.quad.total_g)}**`],
], [3200, 2146, 2146, 2146], { zebra: true }));
body.push(P(`The setups study predicted ${r0(V8.setups_prediction.empty_g)} g for this setup; the drawn drone is ${r0(V8.cad.quad8k.total_g - V8.setups_prediction.empty_g)} g heavier because of the taller canopy, the XT90 and the wider tray. Centre of gravity: ${SUM8.cg_mm.map((v) => r1(v)).join(", ")} mm (x, y, z) from the frame centre, essentially on the centre line, as before.`, { size: 19, before: 100 }));

body.push(H2("Does it fit?"));
body.push(...figure("section_8k.png", "A cut through both quads at the drone's centre, seen from the nose. The CNHL pack is 15 mm taller; the canopy grew 20 mm so the pack, its leads and the upward lidar keep a gap. Clearances are measured between the actual CAD solids at the nominal pack size."));
const C8 = BC.quad8k.clearances_mm;
body.push(B(`**Clearances around the pack:** ${r1(C8["pack to canopy shell"])} mm to the canopy, ${r1(Math.min(C8["pack to lidar cradle"], C8["pack to upward lidar"]))} mm to the upward lidar, ${r1(C8["leads to canopy shell"])} mm from the leads to the canopy. A pack at the top of the listing's tolerance still fits: the canopy height was chosen for a 50 x 142 x 51 mm box.`));
body.push(B(`**Interference check:** every pair of the drone's ${r0(SUM8.instances)} parts was intersected again, screws, nuts and inserts included: **${CL8.parts.clashes.length + CL8.fasteners.clashes.length} clashes**. The first run found one, the nose bracket against the canopy's front catch, fixed with the notch described above.`));

body.push(H2("Battery, thrust and current"));
body.push(...figure("variant_8k_trip.png", "One trip, the four ways of flying it, both quads as drawn. The 8000 pack turns the Sheet's mission from not working into working with two spare tries."));
body.push(table(["Mission", "Props", "Battery used", "Spare tries", "Thrust-to-weight", "Hover time with bag", "Verdict"],
  V8.cad.quad8k.rows.map((r) => [ { "Sheet": "Sheet mission", "3 m/s": "3 m/s", "short hovers": "Door opened on arrival", "both": "Both changes" }[r.mission], r.props, pct(r.share), String(r.retries), r2(r.tw_eff), `${r0(r.hover_min_bag)} min`, `**${WORD[r.verdict]}**`]),
  [2300, 900, 1300, 1100, 1400, 1500, 1138], { zebra: true }));
body.push(...box("math", "Quad for the CNHL 8000, Sheet mission, 10-inch props", [
  `Mass without bag / with bag     ${r0(D8.sheet.empty_g)} g / ${r0(D8.sheet.takeoff_g)} g`,
  `Hover power with the bag         ${r0(D8.sheet.P_hover_bag_W)} W   -> ${r1(D8.sheet.I_hover_A)} A at 14.8 V`,
  `One trip                         ${r1(D8.sheet.E_back_Wh)} Wh of ${r1(D8.sheet.usable_Wh)} Wh usable (80% of 118.4 Wh) = ${pct(D8.sheet.share)}`,
  `Thrust-to-weight with the bag    4 x 1.65 kgf / ${r2(D8.sheet.takeoff_g / 1000)} kg = ${r2(D8.sheet.tw_eff)}`,
  `Current the pack can give        120C x 8 Ah = 960 A; the four motors at full draw ${r0(D8.sheet.I_full_A)} A`,
]));
body.push(R(`The pack's current rating is far above anything the motors can draw, so unlike the Li-ion packs it needs no current limit. The XT90 plug is rated about 90 A continuous, against ${r0(D8.sheet.I_hover_A)} A at hover and ${r0(D8.sheet.I_full_A)} A for a second or two at full thrust.`));

body.push(H2("Wind, landing and the lighter prints"));
const A8 = W8.areas_inertia;
body.push(B(`**Wind:** the taller canopy adds ${r0(100 * (A8.quad8k.area_m2.front / A8.quad.area_m2.front - 1))}% frontal area (${r0(A8.quad.area_m2.front * 1e4)} to ${r0(A8.quad8k.area_m2.front * 1e4)} cm\u00b2) and the drone is ${r0(1000 * (A8.quad8k.mass_kg - A8.quad.mass_kg))} g heavier. In the gust simulation it drifts the same: the gust that pushes a prop into the open door is still ${W8.sweep["quad8k|default"].gust_that_reaches_door_ms} m/s with the default tune and ${W8.sweep["quad8k|tight"].gust_that_reaches_door_ms} m/s with the tight tune. The wind rule does not change.`));

if (!G["quad8k|v2"]) throw new Error("fea_gear_results.json has no quad8k: run fea_gear.py");
const L8 = G["quad8k|v2"].cases, L5 = G["quad|v2"].cases;
body.push(B(`**Landing:** same legs and sockets, ${r0(D8.sheet.takeoff_g - q.ops.takeoff_g)} g more to stop. Landing with the bag at 0.5 m/s, skids sliding, the socket safety factor goes from ${r2(L5["slide|0.5"].SF_socket)} to ${r2(L8["slide|0.5"].SF_socket)}; at 1.0 m/s from ${r2(L5["slide|1.0"].SF_socket)} to ${r2(L8["slide|1.0"].SF_socket)}. The 0.5 m/s landing rule stays.`));
if (FL) {
  const cq2 = FL["quad|2w_15"], cqd = FL["quad|5w_60"], co2 = FL["octo|2w_15"];
  body.push(B(`**Arm clamp printed with 2 walls and 15% gyroid:** the clamp is the most loaded of the lightened parts, so it was checked with a finite-element model that has solid walls around a sparse core (stiffness and crush strength of the core scaled from its density). At twice full thrust the walls reach ${r1(cq2.vm_wall_p995)} MPa against 38 MPa (safety factor ${r0(cq2.SF_wall)}) and the core ${r2(cq2.vm_core_p995)} MPa against ${r2(cq2.core_strength)} MPa (safety factor ${r1(cq2.SF_core)}). At the design settings the clamp's lowest safety factor is ${r0(cqd.SF)}; at 2 walls it is ${r1(cq2.SF)}: plenty for the quad.`));
  body.push(B(`**On the octo the clamp is the one part to watch.** Its arm is ${r0(co2.lever_mm)} mm long, so the same thrust presses ${r0(co2.mouth_reaction_N)} N into the clamp's mouth (${r0(cq2.mouth_reaction_N)} N on the quad). At 2 walls the sparse core under the tube is the limit: safety factor ${r1(co2.SF_core)} at twice full thrust (walls ${r1(co2.SF_wall)}). That still holds, but the crush strength of 15% gyroid is the least certain number in this check. If the octo is built, print its clamps with 3 walls and 25% gyroid; the octo's lighter-build numbers above assume 2 walls, so that costs about ${r0(16 * PD['quad8k:clamp_top'].solid_g * (PD['quad8k:clamp_top'].factors['3w_25'] - PD['quad8k:clamp_top'].factors['2w_15']))} g.`));
  body.push(...figure("fea_light2_clamp_quad.png", "Quad arm clamp at 2 walls and 15% gyroid, cut across the tube 4 mm inside its mouth. Left: solid walls (dark) round the outside and round the tube; 15% gyroid (yellow) between them. Right: stress at twice full thrust. The tube presses on the wall round the bore, which spreads the load before it reaches the sparse core."));
}
body.push(...figure("hero_quad8k_xray_labelled.png", "The quad for the CNHL 8000 with the canopy shown see-through: the pack lies across the drone under the upward lidar."));

body.push(H2("Before you build this one"));
body.push(B("**Measure the pack you receive** before printing the tray: the listing allows 1-5 mm on each size. The tray takes up to 50 mm wide; the canopy up to 142 x 51 mm. Print the tray last."));
body.push(B("**Print the canopy 80 mm tall:** the STEP has it. It adds about an hour of printing and " + r0(V8.ledger_g["canopy shell"].change) + " g."));
body.push(B("**Fit an XT90 female on the drone's power lead** (12 AWG is enough for the current), or swap the pack's plug to XT60. Do not use an adapter: it adds a joint and length."));
body.push(B("**Lighter build:** buy titanium grade 5 M3 screws and nyloc nuts in the same lengths as the steel list. Slice the clamps, motor-mount saddles and caps, rod rail, winch housing, tray and GPS base with 2 walls and 15% gyroid; keep the gear sockets and motor plates solid."));
body.push(B("**In the flight controller:** set the battery capacity to 8000 mAh and the low and critical voltages for 4S, and let it relearn the hover throttle on the first flights, since the drone is heavier."));
body.push(B("**Charging:** the pack takes up to 5C on the listing; charge it at 1C (8 A) on a 4S balance charger in a LiPo bag, as with the 5200."));

// ---------------------------------------------------------------- model update
body.push(H1("8. The model was corrected first"));
body.push(R("Before running these checks, every pair of parts in both drones was intersected in the CAD. It found clashes the renders had hidden, all now fixed:"));
body.push(B("The 5200 pack did not fit along the quad's centre line between the GPS mast and the nose sensors. It now lies crosswise: leads drop through the top plate to an XT60 in the frame gap, and the centre of gravity moved onto the drone's centre."));
body.push(B("The lower arm-clamp half had its tube groove on the wrong face, and the clamp screws grazed the 20 mm tube. The clamp is now 36 mm wide with the screws 13.5 mm off the tube axis; the outer pair moved inward to clear the canopy."));
body.push(B("One landing-gear brace was drawn twice on the same side. Both braces now have printed clips on the legs."));
body.push(B("The forward lidar and camera stuck through the nose window. They now sit 0.8 mm behind it, at a position computed from the window's slope. The upward lidar's cradle hangs from the canopy roof."));
body.push(B("Printed-part masses: each print's effective density is now measured on its mesh at its print setting (walls solid, inside at the infill percentage). The first version assumed 80% of solid for all of them; thin parts are closer to 90-100%, so the drones are 2-3% heavier than first reported."));
body.push(B("Smaller fixes: rod rail moved to 40 mm off centre with pockets for the clamp nuts, flow sensor moved under the +y side away from the arms, gear sockets moved off the skirts, winch spool on the motor's axis, flight-controller grommets sized for its 4 mm holes."));
body.push(R("After the fixes, both drones show **no clashes between any two parts, screws and nuts included**. The STEP files, renders and videos were rebuilt from the corrected model."));

// ---------------------------------------------------------------- limits
body.push(H2("Limits of this study"));
body.push(B("The 6500 mAh LiPo is still a class estimate scaled from the Gens Ace pack (186 Wh/kg); a real pack's size and mass will differ. The 8000 mAh pack is a real listing (CNHL Racing Series 120C hard case); its energy is taken as 8 Ah x 14.8 V."));
body.push(B("The clamp check at 2 walls scales the gyroid's stiffness and strength with its density to the power 1.5. Printed gyroid at 15% is commonly measured near that, but a quick test print (clamp a tube, hang a weight) is worth doing before flying the lighter build."));
body.push(B("Molicel P45B figures (4.5 Ah, 45 A, about 70 g) are from its datasheet as commonly listed; confirm them for the cells you buy."));
body.push(B("Cold reduces battery capacity: in Nanjing's winter a LiPo can give 10-20% less. That is what the 70% rule leaves room for."));
body.push(B("Wind adds a few percent at the wind-rule limit (3 m/s): the drone's power barely changes below 6 m/s."));
body.push(B("The 11-inch prop option assumes the same maximum thrust per motor as the 10-inch props; check the motor's thrust table."));

body.push(H1("9. Sources for the 8000 mAh packs"));
body.push(R("Listings checked on 6 December 2026. Sizes and masses are the sellers' figures; measure the pack you buy."));
for (const [n, u] of [
  ["CNHL Racing Series 8000 mAh 14.8 V 4S 120C hard case, XT90", "chinahobbyline.com/products/cnhl-racing-series-8000mah-14-8v-4s-120c-hard-case-lipo-battery-with-xt90-plug"],
  ["Gens Ace 8000 mAh 14.8 V 100C 4S2P hard case, EC5", "gensace.de/gens-ace-8000mah-14-8v-100c-4s2p-lipo-battery-pack-with-ec5-bashing-series.html"],
  ["Lumenier 8000 mAh 4S 25C", "racedayquads.com/products/lumenier-8000mah-4s-25c-lipo-battery"],
  ["CNHL 8000 mAh 4S 30C, XT90", "drone-fpv-racer.com/en/cnhl-8000mah-4s-30c-xt90-8638.html"],
  ["Turnigy High Capacity 4S 8000 mAh", "hobbyking.com/turnigy-high-capacity-4s-8000mah-40c-battery.html"],
  ["Tattu 8000 mAh 4S 25C", "getfpv.com/tattu-8000mah-4s-25c-lipo-battery.html"],
]) body.push(B(`**${n}:** ${u}`));

const doc = new Document({
  creator: "Meituan-Drop", title: "Meituan-Drop: which setups work", description: "Setup study, quad vs octo",
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: H.INK } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 36, bold: true, color: H.INK }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 27, bold: true, color: "343A40" }, paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 23, bold: true, color: "343A40" }, paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [{ reference: "bullets", levels: [
    { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 260 } } } },
    { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 800, hanging: 260 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: H.PAGE_W, height: H.PAGE_H }, margin: { top: H.MARGIN, bottom: H.MARGIN, left: H.MARGIN, right: H.MARGIN } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
      new TextRun({ text: "Meituan-Drop  |  which setups work  |  ", font: FONT, size: 16, color: "868E96" }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: "868E96" })] })] }) },
    children: body,
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, (buf.length / 1e6).toFixed(1), "MB"); });
