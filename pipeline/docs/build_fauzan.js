// Meituan-Drop: what does not work in the octo build, with the proof (short note for Fauzan). Every number comes from ../v2 results.
const fs = require("fs");
const path = require("path");
const { Document, Packer, Paragraph, TextRun, AlignmentType, LevelFormat, Footer, PageNumber } = require("docx");
const H = require("./doc_helpers.js");
const { V2, T, P, R, H2, H3, B, figure, table, gap, box, MUTED, FONT } = H;

const OUT = process.argv[2] || path.join(__dirname, "Meituan-Drop - what does not work (for Fauzan).docx");
const J = (f) => JSON.parse(fs.readFileSync(path.join(V2, f), "utf8"));
const S = J("setups_results.json"), E = J("energy_results.json"), F = J("fea_results.json"), G = J("fea_gear_results.json"), W = J("wind_results.json");
const V8 = J("variant_8k_results.json"), FL = J("fea_light2_results.json");
const SC = { quad: J("meituan_drop_quad_final_scene.json"), octo: J("meituan_drop_octo_final_scene.json") };
const pct = (x) => `${Math.round(100 * x)}%`, r0 = (x) => Math.round(x).toLocaleString("en-GB"), r1 = (x) => (Math.round(10 * x) / 10).toFixed(1), r2 = (x) => (Math.round(100 * x) / 100).toFixed(2);
const kg = (g) => (g / 1000).toFixed(2);
const row = (k, b, w, m, p = "10 in") => S[k].rows.find((x) => x.battery === b && x.weight === w && x.mission === m && x.props === p);
const sf = (k, v, s) => G[`${k}|${v}`].cases[`slide|${s}`].SF_socket;

const o = { as: row("octo", "LiPo 5200", "as designed", "Sheet"), asL: row("octo", "LiPo 5200", "lighter build", "Sheet"), fast: row("octo", "LiPo 5200", "as designed", "3 m/s"),
  both: row("octo", "LiPo 5200", "as designed", "both"), opsL11: row("octo", "LiPo 5200", "lighter build", "both", "11 in"), li2: row("octo", "Li-ion 4S2P", "as designed", "Sheet"),
  p8k3: row("octo", "LiPo 8000", "as designed", "3 m/s"), twoXL: row("octo", "2x LiPo 5200", "lighter build", "Sheet") };
const q = { as: row("quad", "LiPo 5200", "as designed", "Sheet"), ops: row("quad", "LiPo 5200", "as designed", "both") };
const q8 = V8.cad.quad8k.rows.find((x) => x.mission === "Sheet" && x.props === "10 in");
const Do = F.D_arm_octo, Dq = F.D_arm_quad;
const sag = (N, L) => N * L ** 3 / (3 * 60000 * 527);
const fig = (file, cap, w = 1.0) => figure(file, cap, w);
const proof = (name) => P(`In the evidence folder: ${name}`, { size: 18, color: MUTED, after: 160 });

const body = [];
body.push(new Paragraph({ spacing: { before: 300, after: 100 }, children: [T("MEITUAN-DROP", { bold: true, size: 22, color: "E8590C" })] }));
body.push(new Paragraph({ spacing: { after: 120 }, children: [T("What does not work in the octo build, and the proof", { bold: true, size: 44 })] }));
body.push(P("For Fauzan, 6 December 2026. The octo here is the build in the Parts tab: 1.2 m frame, 8 SunnySky X2216 motors, Gens Ace 5200 pack, the 0.9 m rod. Every number comes from the full CAD of that build and the simulations run on it. Each picture is also in the evidence folder next to this file, so you can open it on its own.", { size: 21, color: MUTED, after: 200 }));

body.push(table(["", "Problem", "The number", "Fix"], [
  ["1", "The battery does not last one trip", `${pct(o.as.share)} of the usable battery`, "Different pack, or switch to the quad"],
  ["2", "The rod cannot reach the locker box", `Needs ${r0(SC.octo.reach_needed_mm)} mm; the rod is 900 mm`, "New rod; the quad needs 921 mm"],
  ["3", "The arms are floppy", `Bend at ${r1(Do.f_bend_Hz[0])} Hz (quad: ${r0(Dq.f_bend_Hz[0])} Hz)`, "25 mm arms, notch filter"],
  ["4", "Landing breaks the leg joints", `Safety factor ${r2(sf("octo", "v1", "1.5"))} at 1.5 m/s`, "Socket v2 + land at 0.5 m/s"],
  ["5", "A small gust pushes a prop into the door", `${W.sweep["octo|default"].gust_that_reaches_door_ms} m/s gust is enough`, "Wind rule + tight tune (both drones)"],
  ["6", "XT60 plug and 2.4 GHz video", "About 171 A peak on a 60 A plug", "XT90; video off 2.4 GHz"],
  ["7", "A 4S2P Li-ion pack is not the answer", `Thrust-to-weight ${r2(o.li2.tw_eff)}`, "Do not use it on the octo"],
], [500, 3300, 3000, 2838], { zebra: true }));
body.push(gap(120));
body.push(...box("how", "What works instead (details in the setups file)", [
  `**Quad, same parts, Gens Ace 5200:** works if it flies 3 m/s on the open stretches and the locker door is opened as it arrives: ${pct(q.ops.share)} of the battery.`,
  `**Quad with a CNHL 8000 mAh pack** (drawn in full as "quad8k"): keeps the Sheet's mission exactly as planned, ${pct(q8.share)} of the battery, ${q8.retries} spare tries at the locker.`,
  `**Octo:** works only with several changes together (${pct(o.opsL11.share)} with 3 m/s, door open on arrival, lighter build and 11-inch props), or with the CNHL 8000 pack, 3 m/s and a taller canopy (${pct(o.p8k3.share)}), or two 5200 packs in parallel with the lighter build (${pct(o.twoXL.share)}).`,
]));

// ---------------------------------------------------------------- 1 battery
body.push(H2("1. The battery does not last one trip"));
body.push(R(`One trip to the East Gate locker and back, carrying the bag on the way home, uses **${pct(o.as.share)}** of the usable battery on the octo. "Usable" is 80% of the pack, so the pack would be flat before the drone got home. Building it lighter still gives ${pct(o.asL.share)}; flying 3 m/s gives ${pct(o.fast.share)}; 3 m/s with the door opened on arrival gives ${pct(o.both.share)}, still marginal. The quad with the same pack needs ${pct(q.as.share)} on the same mission.`));
body.push(...box("how", "Why eight motors cost more than four", [
  "A propeller holds the drone up by pushing air down. The power it needs depends on the weight it carries and on how much air its disc can push: more weight needs more power, and the power grows faster than the weight.",
  `The octo has twice the disc area, which helps, but it also carries 8 motors, 8 ESCs, 8 arms with their clamps and mounts, and a bigger frame: it weighs ${kg(o.as.empty_g)} kg against ${kg(q.as.empty_g)} kg for the quad with the same pack. The extra weight costs more than the extra discs save.`,
]));
body.push(...box("math", "Octo, one trip, Gens Ace 5200", [
  `Mass with the bag          ${kg(o.as.takeoff_g)} kg`,
  `Power to hover with bag    ${r0(o.as.P_hover_bag_W)} W   (${r0(o.as.I_hover_A)} A from the 14.8 V pack)`,
  `Pack                       5.2 Ah x 14.8 V = 77 Wh;  usable 80% = ${r1(o.as.usable_Wh)} Wh`,
  `One trip needs             ${r1(o.as.E_back_Wh)} Wh  ->  ${r1(o.as.E_back_Wh)} / ${r1(o.as.usable_Wh)} = ${pct(o.as.share)}`,
]));
body.push(...fig("energy_share.png", "Share of the usable battery one trip uses. Dark: bag on the way back only (the real case). Light: bag both ways. The dashed line is the 70% target; the red line is a flat battery."));
body.push(proof("01_battery_one_trip.png"));
body.push(...fig("setups_matrix_octo.png", "The octo in all 96 combinations of battery, build weight, mission and prop size. Red does not work, amber is marginal, green works. The top row is the build as it stands."));
body.push(proof("02_octo_all_96_setups.png"));

// ---------------------------------------------------------------- 2 rod
body.push(H2("2. The rod cannot reach the locker box"));
body.push(R(`At the locker the drone must hover with its front props at least 150 mm clear of the open door. The octo's front props reach ${r0(SC.octo.front_prop_tip_mm)} mm ahead of its centre (the quad's: ${r0(SC.quad.front_prop_tip_mm)} mm), so its centre stays **${r0(SC.octo.stand_off_mm)} mm** from the locker face. To get 150 mm into the box, the rod tip must be **${r0(SC.octo.reach_needed_mm)} mm** ahead of the centre. The ordered rod reaches 900 mm and is not strong enough. The quad needs ${r0(SC.quad.reach_needed_mm)} mm.`));
body.push(R("The discussion tab assumes the bag rides on the rod tip. The plan does not need that: the rod only hooks the bag's handle, and the winch line under the drone's centre lifts the bag. Hanging the bag on a 1.3 m rod would bend the rod a lot and tip the whole drone nose-down."));
body.push(...box("math", "Rod sag at full reach (12/10 mm carbon tube, E = 60 GPa)", [
  "Bending stiffness  I = pi/64 x (12^4 - 10^4) = 527 mm^4",
  "Tip sag = force x length^3 / (3 x E x I)",
  `Hook pull, about 2 N, octo reach ${r0(SC.octo.reach_needed_mm)} mm:   sag = ${r0(sag(2, SC.octo.reach_needed_mm))} mm`,
  `Bag on the tip (0.8 kg = 7.85 N):             sag = ${r0(sag(7.85, SC.octo.reach_needed_mm))} mm`,
  `Same bag, quad reach ${r0(SC.quad.reach_needed_mm)} mm:                 sag = ${r0(sag(7.85, SC.quad.reach_needed_mm))} mm`,
  `Bag on the tip also twists the drone: 7.85 N x ${r1(SC.octo.reach_needed_mm / 1000)} m = ${r1(7.85 * SC.octo.reach_needed_mm / 1000)} N m nose-down`,
]));
body.push(...fig("reach_comparison.png", "Side view at the locker, from the first CAD. The octo must stay 1.13 m back and the 0.9 m rod stops at the door; the quad holds 0.77 m back and needs 0.92 m."));
body.push(proof("03_rod_reach_side_view.png"));
body.push(...fig("fig_hold_plan.png", "Seen from above at the hold point, from the final CAD: stand-off from the locker face and the reach each drone's rod needs."));
body.push(proof("04_rod_reach_top_view.png"));

// ---------------------------------------------------------------- 3 arms
body.push(H2("3. The arms are floppy"));
body.push(R(`Each arm is a spring with a motor on its end, so it has a speed at which it likes to shake. The octo's ${r0(Do.free_len_mm)} mm free arm bends back and forth **${r1(Do.f_bend_Hz[0])} times a second**. That is close to how fast the flight controller corrects the drone's attitude, so the controller can end up fighting the arm. The quad's ${r0(Dq.free_len_mm)} mm arm bends at ${r0(Dq.f_bend_Hz[0])} Hz, well above it.`));
body.push(...box("how", "Why a longer arm is so much softer", [
  `Stiffness falls with the cube of the length. The octo's free arm is ${r1(Do.free_len_mm / Dq.free_len_mm)} times as long as the quad's, so it is about ${r0((Do.free_len_mm / Dq.free_len_mm) ** 3)} times as soft, and the motor on its end weighs the same. Soft spring, same weight: it swings slowly.`,
  "Fix if the octo is built: 25/23 mm arms (about twice as stiff for about 14 g more per arm), balanced props, and an rpm-following notch filter in the flight controller.",
]));
body.push(...fig("fig_arm_vibration.png", "Natural frequencies of the arms (bars) against the motor speeds they meet: shaded once per revolution, hatched twice per revolution."));
body.push(proof("05_arm_vibration.png"));

// ---------------------------------------------------------------- 4 landing
body.push(H2("4. Landing breaks the leg joints"));
body.push(R(`The Parts tab has no landing gear yet. The gear in the CAD has four printed sockets that hold the carbon legs to the frame. The first socket design cracks in a firm landing: with the bag on and the skids sliding outward, its safety factor on the octo is ${r2(sf("octo", "v1", "1.0"))} at 1 m/s and **${r2(sf("octo", "v1", "1.5"))} at 1.5 m/s** (below 1 means it breaks). The redesigned socket v2 reaches ${r2(sf("octo", "v2", "1.0"))} at 1 m/s on the octo, but still only ${r2(sf("octo", "v2", "1.5"))} at 1.5 m/s: the octo is heavier, so it hits harder.`));
body.push(B(`**Fix:** socket v2 printed solid and base-down, and a landing speed of 0.5 m/s in the flight controller (safety factor ${r2(sf("octo", "v2", "0.5"))} on the octo, ${r2(sf("quad", "v2", "0.5"))} on the quad).`));
body.push(...fig("fea_C_socket_v1_v2.png", "Stress in the socket at a 1.5 m/s touchdown (quad shown). Left: v1, 52 MPa against a 38 MPa layer strength: it cracks. Right: v2 with a thicker boss and a collar."));
body.push(proof("06_landing_socket_v1_vs_v2.png"));
body.push(...fig("fea_E_landing.png", "Socket safety factor against touchdown speed for both drones, v1 in grey and v2 in blue. Below the red line the part breaks."));
body.push(proof("07_landing_safety_factor.png"));

// ---------------------------------------------------------------- 5 wind
body.push(H2("5. A small gust pushes a prop into the open door"));
body.push(R(`The drone holds 150 mm from the open door. In the simulation, with tuning like ArduPilot's defaults, a gust rising to **${W.sweep["octo|default"].gust_that_reaches_door_ms} m/s** in one second already uses up those 150 mm; a 5 m/s gust moves the octo ${r0(1000 * W.gust["octo|5"].max_toward_door_m)} mm toward the door. A tight tune with fresh position data holds up to ${W.sweep["octo|tight"].gust_that_reaches_door_ms} m/s. This is the same for the quad: it is not an octo problem, but it has to be solved before the first locker flight.`));
body.push(B("**Fix:** a wind rule (no locker approach above 3 m/s or in gusts), abort and back off if the drone drifts 75 mm toward the door, and a tight position tune tested outdoors on the mock locker."));
body.push(...fig("wind_gust_sweep.png", "Largest drift toward the door against gust strength. Solid: default tune. Dashed: tight tune with 20 ms position data. Above the red line the prop reaches the door."));
body.push(proof("08_wind_gust_drift.png and 09_wind_gust_over_time.png"));

// ---------------------------------------------------------------- 6 electrical
body.push(H2("6. Power plug and radio"));
body.push(B("**XT60 is too small for eight motors.** At full throttle the octo's eight motors draw about 171 A. An XT60 is a 60 A-class plug on 12 AWG wire. Use an XT90 and 10 AWG on the octo."));
body.push(B("**Video and control on the same band.** The XIAO ESP32S3 streams over 2.4 GHz WiFi and the ExpressLRS receiver also uses 2.4 GHz. A WiFi transmitter a few centimetres away can deafen the receiver. Move video to 5.8 GHz, or record on board with WiFi off in flight."));

// ---------------------------------------------------------------- 7 li-ion
body.push(H2("7. A 4S2P Li-ion pack is not the answer for the octo"));
body.push(R(`A 4S2P pack of Molicel P45B cells has more energy (${pct(o.li2.share)} for one trip) but can only supply 90 A. To push harder the motors need more current, so the pack's 90 A caps the thrust: the octo reaches only **${r2(o.li2.tw_eff)} times its weight** with the bag, below the 2.0 needed to fight a gust. The first version of the report suggested this pack; the setups check ruled it out.`));

// ---------------------------------------------------------------- what works
body.push(H2("What works instead"));
body.push(...fig("setups_ladder.png", "The shortest steps from each build as it stands to a working setup. Green works, amber is marginal, red does not work.", 0.72));
body.push(proof("10_what_works_step_by_step.png"));
body.push(...fig("hero_quad_vs_8k.png", `Left: the quad with the Gens Ace 5200. Right: "quad8k", the quad redrawn for the CNHL 8000 mAh hard-case pack, with an 80 mm canopy and the lighter build: ${r0(V8.cad.quad8k.total_g)} g, ${pct(q8.share)} of the battery on the Sheet's mission.`, 0.6));
body.push(proof("11_quad_vs_quad8k.png and 12_quad8k_trip.png"));
body.push(R("The full comparison of every battery, weight, mission and prop size for both drones is in **Meituan-Drop setups that work.docx**; every concern with its explanation is in **Meituan-Drop final design and concerns.docx**. Both are in the project folder."));

// ---------------------------------------------------------------- limits
body.push(H3("What these results are, and what they are not"));
body.push(B("They come from a computer model of the drone, not from flying it. The battery numbers use the same method as the Sheet's Mass and power tab; the strength numbers use the printed-plastic and carbon strengths from their data sheets; the locker sizes are still a draft until someone measures it."));
body.push(B("The first interference check of the CAD found 86 clashes on the quad and 90 on the octo (parts drawn through each other). They were fixed and the check re-run to zero, but the list of the first clashes was overwritten. What was fixed is listed in Section 8 of the setups file."));

const doc = new Document({
  creator: "Meituan-Drop", title: "Meituan-Drop: what does not work in the octo build", description: "Short note with the evidence",
  styles: {
    default: { document: { run: { font: FONT, size: 21, color: H.INK } } },
    paragraphStyles: [
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 30, bold: true, color: H.INK }, paragraph: { spacing: { before: 360, after: 140 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: FONT, size: 23, bold: true, color: "343A40" }, paragraph: { spacing: { before: 240, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [{ reference: "bullets", levels: [
    { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 260 } } } },
    { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 800, hanging: 260 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: H.PAGE_W, height: H.PAGE_H }, margin: { top: H.MARGIN, bottom: H.MARGIN, left: H.MARGIN, right: H.MARGIN } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [
      new TextRun({ text: "Meituan-Drop  |  what does not work in the octo build  |  ", font: FONT, size: 16, color: "868E96" }), new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 16, color: "868E96" })] })] }) },
    children: body,
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, (buf.length / 1e6).toFixed(1), "MB"); });
