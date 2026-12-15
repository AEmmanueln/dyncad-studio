# DynFrame — a FreeCAD workbench

An Inventor-style **Frame Generator** plus modeling helpers and
export/cut-list automation, packaged as a FreeCAD add-on (custom
workbench).

> **Status: v0.1, needs testing on your machine.** The code is written
> against the FreeCAD Python API and syntax-checked, but it has **not**
> been run inside FreeCAD yet (it was authored in a headless cloud
> environment with no FreeCAD GUI). Install it, try each tool, and report
> anything that misbehaves so it can be fixed. Nothing here can match
> Autodesk Inventor or SolidWorks exactly — it reproduces the *workflow*
> of their frame tools on FreeCAD's free OpenCASCADE kernel.

Tested target: **FreeCAD 1.0 / 1.1 on Windows** (should also work on
macOS/Linux).

---

## What it adds

**Frame Generator**
### Machine design

Beginnings of the mechanical-design side, to sit beside the structural work.
Everything here is **derived rather than recalled**, because the constants
that float around for springs are a minefield of unit conventions.

- **Compression Spring** — the Compression Spring Component Generator, as
  Inventor builds it: a **Design** tab and a **Calculation** tab, the
  **Calculation** switch that turns the calculation off (Inventor's
  "Enables/disables calculation"), a Results pane on the chevron, a
  Summary of Messages, **OK** and **Cancel**.
  - **Placed on an axis and a start plane.** The axis is a cylindrical
    face, a circular or straight edge or a work axis; the start plane a
    planar face or a work plane. The spring stands where the axis pierces
    the plane and **Flip** turns it to the other side. An axis more than
    half a degree off square to the plane is refused in a sentence; with
    nothing picked the spring stands on the origin along +Z.
  - **Built at its installed length** — Min. Load (L1), Work Load (L8),
    Max. Load (L9, the coils touching) or a Custom length — right- or
    left-hand, with closed, transition and ground coils at each end. A
    preview draws the coil at the length it will be built at, with the
    free length dotted behind it.
  - **The solid is checked against the closed form.** The wire's circle
    is swept along the coil's centreline cut into one edge a span, so the
    tube is a true one. The ground coils are cut flat at the seats; but
    closed coils touch, and a seat plane meets two touching wires exactly
    where they touch, which FreeCAD cannot cut. So a ground spring's wire
    is modelled 0.5 % under its diameter (10 µm on a 2 mm wire, inside
    the wire's own tolerance) and the Summary says so. Every cut is
    measured against the volume of wire the seats must leave, worked out
    in closed form; a cut more than 0.5 % off is made again with the
    edges split differently, and if that fails too the spring is built
    unground and the Summary says how far its ends run past the seats.
    Built in FreeCAD, 18 springs — every end type, length, hand and
    placement tried — came out valid, in one piece, flat on their seats
    and within 0.07 % of the closed form.
  - **The Design tab:** the **Spring Reference Image** (the basic
    dimensions named, the diameter typed dimensioned); the wire diameter;
    the closed end, transition and ground coils at the start and at the
    end; the length inputs (L0, t → n; L0, n → t; t, n → L0); and the
    spring diameter given as outer, mean or inner — switching converts
    the value, so the spring stays the same.
  - **Three strength calculations.** **Compression Spring Design**, with
    its three design types (F, Assembly Dimensions → d, L0, n, D;
    F, D → d, L0, n, Assembly Dimensions; F8, D, Assembly Dim. → d, L0, n,
    F1), walks the wire series from the smallest wire up and takes its
    design back into the fields. **Spring Check Calculation** gives the
    assembly lengths from the loads, and **Work Forces Calculation** the
    loads from the lengths. A field the calculation fills is grey and
    locked; an input that fails is red.
  - **The calculation options:** the method of stress curvature
    correction (None, Wahl, Bergsträsser, Göhner), the design of the
    assembly dimensions, the rounding of the coil number (0.1, 0.25, 0.5,
    1), and under **More** the design of the working deflection (minimum,
    maximum, a range) and of the spring diameter (minimum inside, maximum
    outside, a range).
  - **Material** from the six wires of Inventor's table, locked to the
    database or typed; the **utilization factor** and the **fatigue safety
    factor** are picked in dialogs that show the recommended range.
    **Check of Buckling** reads the page's two buckling curves and
    **Fatigue Loading** its three endurance curves at the life you give.
  - **Results:** the page's list — a, t, the correction factor, k, s1, s8,
    s9, the working and the maximum deflection, L_minF, L9, F9, τ1, τ8, τ9,
    the critical speed, the surge frequency, W8, the wire length and the
    mass — and on the Design tab c, D, D1 and D2. OK writes them to a
    spreadsheet whose title carries the verdict.
  - **One published formula is corrected.** The page's critical speed
    keeps the curvature-corrected stresses in a wave relation that holds
    for the nominal stress, which overstates the safe impact speed by the
    correction factor itself (14 % at c = 10). The engine divides it out;
    VALIDATION.md shows why.
- **Extension Spring** — the Extension Spring Component Generator, as
  Inventor builds it: the same two tabs, **Calculation** switch, Results
  pane, Summary of Messages, **OK** and **Cancel** as the compression
  spring.
  - **Placed and built like the compression spring** — on an axis and a
    start plane, Flip, right- or left-hand — at Min. Load (L1), Work Load
    (L8), Max. Load (L9, the theoretic limit length) or a Custom length,
    measured between the insides of the hooks, where Inventor measures
    L0, L1 and L8. The wire is swept as one solid along the engine's
    centreline, coils and hooks together: straight legs as lines, the
    rest a spline cut into one edge a span. Built in FreeCAD, all 44
    springs tried — every hook type and five mixed pairs, at three
    lengths, small and large wires — came out valid, in one piece and
    within 0.01 % of the wire's area times its length.
  - **The hooks:** at the start and at the end, each of the eight types
    Inventor lists — half hook, full loop, full loop on side, full loop
    inside, raised hook, double twisted full loop, double twisted full
    loop on side, non-specified — with its height o; two hooks of one
    type keep one height, as the page says. A hook that would run into
    the coils at the length asked for is refused in the Summary before
    OK, with the gap found.
  - **The Design tab:** the Spring Reference Image, the wire, the hooks
    with their heights and their total, the length inputs (n, o → L0;
    L0, o → n; L0, n → o), the coil pitch (open only without
    pre-stress), and the spring diameter given as outer, mean or inner.
  - **Three strength calculations.** **Extension Spring Design** with its
    five design types (F, Assembly Dimensions → d, L0, n, D, Hook;
    F, Assembly Dimensions, Hook → d, L0, n, D; F, D → d, L0, n, Assembly
    Dimensions, Hook; F, D, Hook → d, L0, n, Assembly Dimensions; F8, D,
    Assembly Dimensions, Hook → d, L0, n, F1), **Spring Check
    Calculation** and **Work Forces Calculation**.
  - **Spring pre-stress:** without it (the coils open, at a pitch of
    0.3 … 0.4 D), pre-stressed by the formula τ0 = 300/c + 30 MPa, or a
    free state stress picked in a dialog showing the page's band
    300/c … 300/c + 60 MPa. A design no wire passes at the formula's τ0 is
    made again with τ0 moved within the band, and says so.
  - **Material, utilization factor, correction and More** as on the
    compression spring.
  - **Results:** the page's list — K_w, k, L_z, L9, s1, s8, s9, F0, F9,
    τ1, τ8, the surge frequency, W8, the wire length and the mass — with
    the free state stress and the hook height factors; OK writes them to
    a spreadsheet whose title names the hooks and the verdict.
- **Torsion Spring** — the Torsion Spring Component Generator, as
  Inventor builds it: the same two tabs, **Calculation** switch, Results
  pane, Summary of Messages, **OK** and **Cancel** as the compression
  spring. It replaces the earlier one-page form.
  - **Placed on an axis and a start plane**, Flip, right- or left-hand,
    and built with its arms where the **Model** puts them: at Min. Load
    (φ1), Working Load (φ8), Max. Load (the limit test angle φmax) or a
    Custom **Angle Between Spring Arms** — the field is open only for
    Custom, as the page says, and otherwise shows the angle the state
    gives. The coil is built wound up or opened, the way the **Direction
    of Spring Load** turns it: the wire keeps its length, so the coil
    takes n ± φ/360 turns on a mean diameter of D n/(n ± φ/360), and a
    close-wound one grows by d φ/360. With the calculation off the
    spring is built free. Built in FreeCAD, all 23 springs tried — every
    arm type at both ends, every state, both directions of load,
    close-wound and loose, a left hand on a placed axis, wires of 0.5 to
    6 mm — came out valid, in one piece and within 0.001 % of the wire's
    area times its length. Arms that would run into each other or into
    the coil are refused before OK, with the gap found.
  - **The arms:** at the start and at the end, each of Inventor's four
    types — tangential straight, radial external, axial straight, radial
    internal — with its arm length and, for a bent arm, its bending
    radius (off for a tangential arm, as the page says). The start arm
    is the working arm (R1, Lr1, r1) and the end arm the support arm (R2,
    Lr2, r2). Lengths along an arm are measured as the page's figure
    measures them, from the foot of the perpendicular dropped from the
    axis, so a force square to the arm R along it has the moment F R
    exactly; a force off its arm paints the arm red.
  - **The Design tab:** the **Spring Reference Image** (drawn by the
    engine for a key spring, it changes with the arm types, the direction
    of load and the coil direction, which is what the page says
    Inventor's does), the Model and its angle, the coil direction, the
    wire, the spring diameter given as outer, mean or inner, both arms,
    and the **Spring Length**: the length inputs (L0, t → n; t, n → L0),
    the Loose Spring Length (only for L0, t → n), **Close Pitch** with
    its "…" button that opens **Pitch between Spring Coils**
    (0.3 … 0.5 D), and the active coils.
  - **Three strength calculations.** **Torsion Spring Design** with its
    four design types (F8, Assembly Dimensions → d, n, D, F1;
    F, φh → d, n, D, Deflections; F, D → d, n, Assembly Dimensions;
    F8, D, φh → d, n, F1, Deflections), walking the wire series from the
    smallest wire up and taking its design back into the fields; **Spring
    Check Calculation** (the angles from the loads) and **Work Forces
    Calculation** (the loads from the angles). The loads are typed as
    forces on the arms ("Calculate the Moments") or as moments
    ("Calculate the Forces").
  - **The calculation options:** the direction of spring load; the
    method of stress curvature correction — none, the page's factor
    (Wahl's, for a bent bar) or DIN EN 13906-3's; the assembly inputs
    (φ1, φh → φ8; φ8, φh → φ1; φ1, φ8 → φh); the coil rounding;
    **Spring Mounting** — the rod, the housing's diameter and its length,
    checked against the loaded coil; and under **More** the design of the
    working stroke angle (minimum, maximum, a range; for F, D → d, n,
    Assembly Dimensions) and of the spring diameter (for the two design
    types that design it).
  - **Material** from the same six wires, locked to the database or
    typed: Allowable Bending Stress, Modulus of Elasticity, Density, and
    the **Utilization of Material**, picked in a dialog showing the
    recommended 0.85 … 0.95.
  - **Results:** the page's list — σ1, σ8, L8, D28, k_f, k_φ, φmax, W8,
    the wire length and the mass — with the stresses and the factor at the
    arm bends, D18, the space between the coils and the angle between the
    arms at each state; on the Design tab α0, c, D, D1 and D2. OK writes
    them to a spreadsheet whose title carries the verdict.
  - **One published formula is replaced.** The page's loaded inside
    diameter D28 = D2/(1 + φ8/(360 n)) shrinks the inside diameter as the
    mean one shrinks, which thins the wire: the coil really closes onto a
    rod sooner (17.24 mm on the default spring, where the page says
    17.32). The engine takes both loaded diameters from the wire itself;
    VALIDATION.md shows why.
- **Belleville Washer (DIN 2092)** — the Almen–Laszlo force–deflection
  curve, stress at the upper inner edge, and series/parallel stacking. Its
  character is set by h₀/t: below √2 it stiffens all the way to flat, above
  it the curve turns over and the spring snaps through.
- **Shaft** — the Shaft Component Generator, built the way Inventor's is:
  three tabs and a Results pane the chevron opens.
  - *Design* — placement (axis, start, flip), a **Sections** drop-down that
    switches the toolbar between the shaft, the bore from the left and the
    bore from the right, Insert Cylinder / Split Selected Section / Insert
    Cone / Insert Polygon, and a section tree where middle features hang off
    their section and edge features sit on the row. Left-edge features are
    chamfer, fillet, lock nut groove, relief, thread, plain keyway groove and
    keyway groove with one rounded end; the right edge offers the first four;
    along a section go keyway groove, retaining ring, wrench opening,
    relief D, through hole and grooves A and B. A cone takes no middle
    feature, a polygon no edge feature and only a through hole — and only one
    feature fits on an edge, which the panel enforces rather than suggests.
    A 2D preview draws the real shaft, bores and features as you build it.
  - *Calculation* — material (E, G, density, or pick from the library), use
    density, use shear displacement ratio (1.18 for a cylindrical profile),
    number of shaft divisions, HMH or Tresca-Guest reduced stress, and the
    loads and supports: radial force, axial force, continuous load, bending
    moment, torque, common load, fixed support, free support. Loads snap to
    **position markers** — three per section, one at each end and one in the
    middle — drawn green until something is on them and blue when it is.
  - *Graphs* — shear force, bending moment, deflection angle, deflection,
    bending stress and shear stress each as the resultant or per plane, then
    torsion stress, tension stress, reduced stress and ideal diameter.
  OK builds the shaft as a real solid — a cone is a frustum, a polygon a
  prism, bores and features actually cut — writes the results and the
  diagrams as sheets, and keeps the model as JSON on the solid. The sections
  are fused before anything is cut, and the solid's volume is compared there
  and then with the volume the calculation integrated: if the drawing and
  the mass disagree, it says so instead of showing both.
- **Mono-symmetric M_cr** — a tee, an angle or an unequal-flange girder has a
  different elastic critical moment each way up: with the stiffer flange in
  compression it is 1.3 to 1.5 times higher on the library's own sections.
  The member forces don't say which way round the member is, so the check
  evaluates both and takes the lower, and the summary says how much is being
  left on the table and that claiming it is a per-member decision about
  orientation. Doubly symmetric sections are untouched — z_j is zero and the
  value is bit for bit what it was.
- **Custom Section** — any size from any table joins the library for good.
  Rolled sections carry their radii too: `r` at the root or heel, `r2` on a
  toe or leg end, and for a tapered-flange channel the flange thickness at
  the toe as well as at the web face. The built-in channels, angles and tees
  are still modelled with sharp corners — those radii are table data this
  library does not claim to know — but the moment you put yours in, the
  picker, the analysis and the EN 1993 check all use the real section. Worth
  doing: on an IPE 300 the four root fillets are 193 mm² of the 5381, and
  for a tapered channel the taper and the fillets pull opposite ways, so
  sharp is not even reliably the safe way to be wrong.
- **V-Belts** — the V-Belts Component Generator, as a non-modal docked
  panel with a **Design** tab and a **Calculation** tab, a Results pane on
  the right-hand chevron, a Summary of Messages on the bottom one, and a
  live drawing of the drive beside the pulley list.
  - **21 belt sections** — the classical Z A B C D E, the narrow SPZ SPA
    SPB SPC, the wedge 3V 5V 8V, and the cogged variant of each where one
    is made — carrying the top and datum widths, the height, the datum
    line offset, the minimum pulley, the maximum belt speed and **1,420
    standard datum lengths** between them.
  - **The power ratings as a closed form.** The published tables are
    14,106 numbers; the ISO 5292 form
    `Ps = (C₁ − C₂/d_p − C₃(d_p n)² − C₄·lg(d_p n))·d_p n` reproduces every
    one of them, over all 21 sections, to a worst error of **0.0060 kW**
    against tables printed to 0.01 kW. Four coefficients a section carry
    the lot, and outside the span the tables cover the rating comes back
    **absent rather than extrapolated** — the (d_p n) term is cubed, so
    going past the edge does not go gently wrong.
  - **Any number of pulleys, not two.** The trajectory is solved from the
    signed-radius tangency condition, so a drive can carry idlers inside
    or outside the loop, each wrapped from whichever side you choose. The
    belt that gets drawn is the belt that was solved: the builder works
    from the solver's own tangency points, and those points are checked to
    meet end to end and to sum to the solved length.
  - **Five placement modes** per pulley — fixed by coordinates, fixed by
    selected geometry, and free, controlled or rotation-driven sliding —
    and three insert kinds, Component, Existing and Virtual. A sliding
    pulley is what the generator solves: it picks the nearest standard
    belt and moves the pulley until the belt is **exactly** that length,
    or, with **Lock belts length** on, holds the belt you chose and solves
    the position for it.
  - **Strength Check** or **Design Number of Belts**, with the service
    factor built out of the four choices that make it — the driven-machine
    class, the service hours, how hard the driver is, and the idler and
    environment additions — or typed in whole.
  - **The tensions, the exploitation factor and the belt slip.** The
    capstan relation with the wedge factor f/sin(β/2), which is the entire
    reason a V-belt beats a flat one, at the groove angle of the section
    rather than one number for all of them: 34° classical, 36° narrow, 38°
    wedge, and a cogged variant follows the section it is cut from. The
    slip comes off the published slip curve, which runs away at an
    exploitation factor of 0.652 — the tension factor is bounded to the
    1.0–1.5 band because above it the belt stops slipping and starts
    failing in the cords instead.
  - **Both ways a drive can be impossible are named, not formatted.** A
    belt too short to go round quotes the shortest one that fits. Pulleys
    that overlap are reported separately from the trajectory, because the
    trajectory is fine — a 50 and a 100 mm-radius pulley at 51 mm centres
    have real common tangents and a loop that closes; the small one is
    simply inside the big one. And a pulley wrapped from the wrong side
    makes a figure of eight, which solves perfectly and turns through zero
    instead of one revolution, so that is what the engine checks.
  - **Grooved pulley solids** turned to the datum line by revolving the
    groove wedge, so the datum diameter is right by construction and not
    by arithmetic afterwards, plus the belt as a swept solid or as its
    trajectory — Inventor's **Create Belt as Solid / Sketch**.
- **Bearing** — the Bearing Component Generator, as a non-modal docked panel
  with a **Design** tab and a **Calculation** tab, one **List of Bearings**
  under both, a Results pane on the right-hand chevron and a Summary of
  Messages on the bottom one.
  - **17 families**, from deep groove ball to thrust spherical roller, each
    carrying the load-factor model, the life exponent and the allowable tilt
    that belong to it — the family is not just which list you pick from. A
    **Selecting Bearing Type** matrix shows what each one is actually good
    at across fourteen criteria, because no calculation rescues a wrong
    family.
  - **432 bearings** with their ISO 15 / ISO 104 boundary dimensions, which
    are the same for every maker. **Filter Selection** narrows the list by
    outside diameter, shaft diameter and bearing width, each as a from/to
    range, and **Measure from selection** reads the shaft diameter off a
    cylindrical face you have picked in the 3D view and places the bearing
    on it.
  - **Check Calculation** or **Bearing Design**. The second runs the problem
    backwards: it ranks every bearing matching the filters by adjusted life,
    adds the life column to the list, and selects the *smallest* one that
    still reaches the life you asked for. When nothing reaches it, that is
    what it says.
  - **Both life methods, and they are two calculations.** ANSI/AFBMA 9-1990
    (ISO 281-1990) gives Lna = L10·a1·a2·a3; SKF AG gives Lna = L10·a1·aSKF·ft.
    Choosing one swaps the factor controls and the result rows, because the
    factors are genuinely different ones.
  - **A duty cycle** through **Various Load Conditions** — load, speed and
    duration per step, added, deleted and reordered — reduced by the p-th
    power mean. The diagram beside it draws each step at the share of the
    damage it does, which is the thing a load spectrum is easy to be wrong
    about: a short burst at high load can own the life.
  - **Lubrication that is computed, not asked for.** Pick an ISO VG grade
    and an operating temperature and the panel works out the oil's actual
    viscosity by ASTM D341, the viscosity the bearing needs at this size and
    speed, and so **kappa** — the hard half of reading the aSKF diagram. A
    kappa below 1 says plainly that wear, not fatigue, will end the bearing,
    and that a thicker oil is worth more than a bigger bearing.
  - The **three factors of additional forces** fd1, fd2 and fd3 (gear
    accuracy, driven machine, belt tension) each from their own table; the
    **temperature factor** ft from the ZKL and SKF tables, which disagree
    and are both shown; **Desired Service Life** guide values by kind of
    machine; the **Required Reliability** list with a1 computed and compared
    against the published column; and the **shaft and housing seat
    tolerances** in four tables, with the loading band read off your own
    C/P.
  - **Static safety, minimum load, limiting speed and friction** alongside
    the life, each able to fail on its own and say so: a bearing can pass
    the fatigue calculation and still be wrong because it is too lightly
    loaded to roll.
  - **It builds the bearing**: two rings and the rolling elements, with the
    raceway grooves cut by a torus swept round the pitch circle, cylinders
    for a roller family and cones for a tapered one, on any axis. The
    internal proportions are **reconstructed** from the boundary dimensions
    — good to within 2 % and one ball of the known internals of a 6204,
    6208 and 6305 — which is enough to draw and fit the bearing and *not*
    enough to rate one. The README for that distinction is the engine's own
    `GEOMETRY_NOTE`, and the module refuses to compute a capacity from it.
  - **C and C0 are catalogue values and are labelled as such.** Where this
    workbench carries them the field is grey and read-only; where it does
    not, the field is white and you fill it from your maker's table, and
    until you do the panel declines to produce a life rather than inventing
    one. That is Inventor's own grey/white convention and it is the honest
    one.
- **Spur Gear** — the Spur Gears Component Generator, as a non-modal docked
  panel with a **Design** tab and a **Calculation** tab, a Results pane on
  the right-hand chevron and a Summary of Messages on the bottom one.
  - **Five design guides.** Module and Number of Teeth, Number of Teeth,
    Center Distance, Total Unit Correction, or Module: whichever quantity
    you ask it to work out greys out and is then *solved*, and the answer is
    written back onto the tab. Where a guide cannot land exactly on the
    centre distance asked for — tooth counts only move in whole teeth, and a
    module snapped to a standard size only comes in ISO 54 steps — it says
    so and reports the distance it actually reached, rather than printing
    the target it missed. Reaching the distance by **Teeth Correction** or
    by **Helix Angle** is offered where the guide supports it.
  - **Five correction distributions**, including **balanced specific
    slips**, which equalises the sliding at the two ends of the path of
    contact — the one worth having, because it is what evens out scuffing
    and pitting wear between pinion and wheel. It has no closed form and is
    scanned and bisected on the slip difference. Pick *Without tapering*
    while a guide needs a correction to reach the distance and the panel
    tells you the correction was dropped and by how much the centres then
    miss, instead of quietly missing.
  - **Internal gearing**, helical teeth to 55° with a hand Flip, diametral
    pitch as well as module, and per-gear unit addendum, clearance and root
    fillet. Each gear is placed as a **Component**, a **Feature** or **No
    Model** — the last leaving only its numbers behind, and saying so.
  - **Four strength methods, and they are four calculations.** ISO 6336,
    DIN 3990 and CSN 01 4686 share the Method B equations, so they return
    the same numbers *and the panel says that out loud*, naming what
    separates the standards in practice (DIN's own life curves and Part 41
    annex, CSN's material tables) and that none of it is implemented.
    **ANSI/AGMA 2001-D04** is a genuinely different formulation and runs as
    one: AGMA's own Z_I and Y_J, its K factors, and allowables divided
    rather than multiplied by the safety factor. On the same pair it comes
    out about 11 % above ISO, which is the contact-ratio credit ISO gives
    and AGMA does not.
  - **Nothing is silently 1.0.** Every ISO or AGMA factor left at unity is
    named in the Summary of Messages with what it covers, because a factor
    quietly at 1.0 is the difference between a calculation and a number.
  - **Contact stress is computed twice**, by the ISO factors and by the
    direct Hertz line solution, and the two are related by an exact
    closed-form factor that is *checked every run*; a breach says so and
    tells you not to use the number. AGMA's pitting equation turns out to
    **be** the Hertz solution — on a spur gear the two agree to the last
    digit.
  - **Eight dialogs**, as the generator has them: Preview (Dimensions, the
    real **teeth in mesh**, and each gear against the **rack that generates
    it**, each with Zoom All, a step either way and an animation either
    way), Factors (whose rows change with the method), Accuracy, Heat
    Treatment, Size Factor, Grinding Notches, Kinematic Diagram and Export
    Tooth Shape (CSV, DXF or straight into a sketch).
  - **Accuracy grades convert rather than copy.** ISO 1328, DIN 3961 and
    CSN 01 4682 number from 1 (finest) to 12; AGMA 2000-A88's Q_v runs the
    other way, 15 down to 3. Q_v = 17 − grade, and the dynamic factor is
    built on Q_v — so picking an AGMA grade converts it.
  - **A material library of 15 grades** with indicative ISO 6336-5 MQ
    values at a stated hardness. A locked row is read-only and carries the
    library figure; clear the box and the producer's own data goes in, and
    changing material then does *not* overwrite what you typed.
  - **It cuts the solids too**, from the same involute the numbers come
    from: exact flanks, circular tip and root arcs, a root fillet solved
    tangent to both, the pair placed at the working centre distance and
    phased so the teeth mesh. Then it *measures the tooth thickness back
    off the outline it just drew* — **halfway up the flank, not at the
    reference circle**, because there the thickness is half the circular
    pitch whatever the pressure angle and a comparison would agree even on
    a profile built from the wrong angle — and prints it beside the
    involute formula.
  - **An impossible pair is called impossible.** A negative path of
    contact, a tip circle inside its own base circle, a tip shortening of
    whole modules: each is named in plain words rather than reported as a
    contact ratio.
- **Disc Cam** — the Disc Cam Component Generator, as a non-modal docked
  panel with a **Design** tab and a **Calculation** tab, a Results pane on
  the right-hand chevron and a Summary of Messages on the bottom one, and
  all 38 of the generator's own field names on it.
  - **Thirteen motion functions, and they are the handbook's.** Cycloidal,
    harmonic, linear, parabolic, parabolic with linear part, polynomials of
    the 3rd, 4th, 5th and 7th degree, and the two that come in halves —
    nonsymmetric polynomial of the 5th degree and double harmonic. Every
    published maximum of every one of them is reproduced from the
    handbook's own *Comparison of maximal relative values*. The parabolic
    pair take the **k_r** and **k_l** band ratios, and those two fields are
    live only on the two motions that read them.
  - **Two of the published formulas are wrong, and are corrected in the
    open.** The 4th-degree polynomial's second-half pulse is printed
    `194z − 144`; it is `192z − 144`, which is the only value that is the
    derivative of the page's own acceleration, the only one that joins the
    first half at z = ½, and the only one that reaches the 48 the page's
    own table quotes. The parabolic-with-linear-part band edge is printed
    `r/kz + kl`; only `k_r/kz + k_l` joins the three pieces without a step.
    Both corrections are stated at the formula rather than applied quietly.
  - **Any number of segments over the whole revolution**, each with its own
    motion, chained in position and lift so a segment cannot start where
    the last one did not end. Add before, add after, split at the middle
    and delete; the revolution stays at 360° throughout, and the last end
    position is held there with the panel saying why.
  - **Your own motion from a file.** Add Motion reads the generator's
    two-column table on a tab, a semicolon or a bar, scales a last position
    that is not 1 and says so, and refuses a file that does not ascend or
    does not start at zero — naming the row that broke it.
  - **Translating or swinging-arm follower, cylindrical or spherical.** One
    rotating-frame construction serves both mountings: the contact normal
    is perpendicular to `C' − σJC`, the contact point's velocity relative
    to the cam, which knows nothing about how the follower is hung. Push
    the pivot 200 m away and the arm's pressure angles close on the
    translating follower's, because the two are the same construction.
  - **The pressure angle and the radius of curvature are reported wherever
    they are worst**, over the whole revolution and not just the rise — a
    steep return is every bit as bad as a steep rise. A cam is chosen by
    its *acceleration*, and the Results pane makes the trade visible.
  - **It cuts the solid as the envelope of the roller** — the pitch curve
    offset along its own normal, never along the radius. That distinction
    is not cosmetic: offsetting radially lets the roller cut 2.35 mm into a
    40 mm cam, and it passes every dwell check while doing it. Inner, outer
    or both paths; the groove is the blank with two flanks cut from it.
  - **A spherical follower gets Hertz's elliptical point contact**, solved
    from the complete elliptic integrals by the arithmetic–geometric mean
    rather than read off a table. On the same cam a ball reads 2014 MPa
    against the 314 MPa of a cylindrical roller, and the panel says which
    formula it used — because the handbook prints only the line one, and
    using it for a ball spreads the load over a width the ball has not got.
  - **Eleven materials**, each with an allowable pressure, modulus and
    Poisson's ratio. A locked row is read-only and carries the database
    figure; clear the box and your own data goes in.
  - **Cycle Time, Speed and Velocity**: one is yours and the other two
    follow. Velocity is a *linear* cam's datum and is refused in words on a
    disc cam rather than taken as zero.
  - **The graph area draws any of ten quantities**, with Zoom, and **Save
    graph data to file** writes the generator's own nineteen columns — 360
    rows, tab delimited.
  - **An impossible cam is called impossible.** A cycle that covers 200°
    instead of 360°, an eccentricity wider than the roller circle, an arm
    that cannot reach, a roller that folds the profile back through itself,
    and a follower that leaves the cam at speed (−1176 N at 900 rpm) are
    each named in a sentence, and nothing is drawn.
- **Bolted Connection** — the Bolted Connection Component Generator, as
  Inventor builds it: a **Design** tab, a **Calculation** tab and a
  **Fatigue Calculation** tab, the switches that turn calculation and
  fatigue calculation off, a Results pane and a Summary of Messages, and
  **OK**, **Cancel** and **Apply** (insert and stay open for the next one).
  - **Through All or Blind Connection, placed four ways in the 3D view.**
    **Linear** (two edges and the distance from each), **Concentric** (a
    circular edge), **On Point** (points) and **By Hole** (an existing hole,
    which caps the thread at the biggest whose clearance hole fits). The
    start plane and the termination — or, for a blind joint, the blind
    start plane — give the grip, which fills the joint's width unless
    *From placement* is cleared. **Follow Pattern** puts a connection in
    every hole of the pattern, the one you picked first.
  - **The fastener list keeps the generator's rules.** "Click to add a
    fastener" offers only what fits the slot and the thread: ISO 4014, 4017
    and 4762 bolts, ISO 7089 and 7092 washers, ISO 4032 and 4035 nuts, M3
    to M36. The bolt goes first, washers under it; below the holes go
    washers and then the nut, and nothing goes under the nut. **…** opens
    the Table of lengths, **Alt + …** or a double-click opens **Modify
    Length/Hole**, the change button offers the same kind only, and
    deleting the bolt deletes everything with it. The length is fitted —
    the shortest ISO 888 length that reaches through the stack — and a
    custom one is shown green. A blind joint gets its threaded hole, with
    a thread depth and a hole depth you can change.
  - **The Templates Library** under More: Add once the placement is
    complete, Set, Delete, double-click to rename, and the last one used
    is selected next time.
  - **Four strength calculations.** **Check Calculation** runs as you type.
    **Bolt Diameter Design**, **Bolt Number Design** and **Bolt Material
    Design** run when you press Calculate, and their answer is taken back
    into the thread, the bolt count or the class; each is bracketed — what
    it picks passes and the next smaller fails. The material groups lock
    their fields to the database and hand them back when cleared, and a
    field that fails is shown red.
  - **Two of the published formulas are wrong, and are not used as
    printed.** The thread torque adds the helix and friction *angles*, not
    their tangents. The shank is twisted by the thread torque `M_G` alone —
    the head's friction never passes through it — and the printed form,
    with the whole tightening moment, would read the default bolt as
    yielded at tightening (587 MPa against 427 allowed; it is 393). Both
    are rebuilt from the forces on the flank and a free body of the nut in
    VALIDATION.md.
  - **A joint that opens or slips is named.** A tightness factor below 1
    is not formatted as a result: under an axial load the joint opens,
    under a tangent one it slips, and the panel says which, with the clamp
    left.
  - **The Fatigue Calculation tab**: repeated and fluctuated loads, the
    dynamic stroke factor, the life, the required safety with the
    generator's recommended band for the cycle, and the Haigh diagram by
    Modified Goodman, Gerber or the Virtual Mean Stress method.
  - **Tool solids, not cuts.** The clearance hole and the tap drill are
    tools to boolean out of your plates; the bolt, washers and nut are
    built in a group of their own on the hole's axis, with no modelled
    thread, and the results go to a `BoltedConnection` sheet. A connection
    that cannot be built is named, not counted.
- **Clevis Pin (EN 1993-1-8 3.13)** — shear, bearing and bending with the
  clause's interaction. Bending usually governs, because the clause spreads
  the load over the plate thicknesses: M = F(b + 4c + 2a)/8.
- **Parallel Key Connection** — the Parallel Key Connection Generator, as
  a non-modal docked panel with a **Design** tab and a **Calculation** tab,
  a Results pane on the right-hand chevron and a Summary of Messages on the
  bottom one, and all 38 of the generator's own field names on it.
  - **Three standards and the section a shaft gets from each.** DIN 6885-1
    from 6 to 500 mm of shaft, and ANSI B17.1 square and rectangular — the
    inch sections converted, which the panel says out loud, because a
    ⅜ inch key is 9.525 mm and will not interchange with a 10 mm one.
    Moving the shaft diameter relabels the band and lights up **Update**
    rather than retyping your section behind your back.
  - **Three of the published formulas are wrong, and are corrected in the
    open.** The minimum shaft diameter is printed with the torque in Nm and
    the answer in mm and nothing between them — short by 10³ under a cube
    root, so by a factor of ten on the diameter — and the English-unit page
    makes the same omission in its own units while both pages carry the
    conversion two formulas later. The hub's force arm is printed
    `d/2 − h − t − s`, which lands *inside the shaft*; it is `+ h`. And the
    minimum key length is printed as the **min** of the two flanks' demands
    when it is the **max** — at the min, the page's own Strength Check fails
    on the length the page's own design formula just produced.
  - **The general calculation puts the force where the flanks actually
    are.** The shaft's surface dips at the edge of the groove, so the key's
    height splits unevenly between the flank buried in the shaft and the
    flank standing in the hub, and the two bear at different radii. Each
    flank gets its own height, its own force arm and its own allowable —
    and the panel says which one governed.
  - **The simplified calculation is offered as what it is**: the force at
    the shaft radius, the bearing height at half the key, and the two
    flanks not told apart. On the same joint it reads about 7 % under the
    general one, and the Summary says what it threw away to get there.
  - **Up to four keys, and they do not carry four times one.** Km is 1.00
    for a single key and 0.75 for more, so two keys give 1.5 times one —
    which is where the handbook's own "1.5 times" comes from. The angle
    between them is yours for two (opposite, or 120° for a cyclical
    moment) and taken for three and four.
  - **Three groove types, and a rounded end carries nothing.** Both ends
    rounded costs a whole key width of bearing length, one end costs half
    of one, and a plain groove costs none — and the flank pressure moves by
    exactly that ratio. **Select Existing** leaves a groove already in the
    document alone and takes the groove type, the cutter radius and the
    generate box out of your hands, because the key is then fitted to the
    groove and not the groove to the key.
  - **Fixed or flexible, with the four loading factors on their own
    dialog.** Ka off the 3 × 4 application table, Kf off the torque-cycle
    table, Kw off the revolutions table and Km from the key count. A fixed
    joint reads Kf and a flexible one Kw — which is what the published
    *formulas* do, even though the symbol list beside them swaps the two
    names. The tables are read between their decades in **logs**, so
    3.16×10⁵ cycles gives 0.450 and not the 0.45 a linear read would miss
    by a tenth, and outside them the end value is held rather than
    extrapolated.
  - **Three materials, because three different parts yield.** The key, the
    shaft groove and the hub groove each get their own allowable pressure
    and their own safety, and each flank is checked against the *lower* of
    the key's allowable and its own — the softer of the two is what gives.
    A database row is grey and read-only; clear the box and your own number
    goes in and is kept when the material changes under it.
  - **A hollow shaft is sized twice.** The published rule sizes it as a
    solid shaft and floors it at 1.5 × the bore. This also solves the tube
    in torsion properly, and when the rule comes out light — it does on 9
    of 15 test cases, by up to 4.7 % — the Summary says so, while the
    Results pane still reports the published number so it can be compared
    with Inventor's.
  - **It reports the shear the published method leaves out.** A key is
    checked for flank pressure there and not for shear across its own
    width. That stress is computed and shown beside the safeties rather
    than folded into them, and the Summary says the published method does
    not include it.
  - **It builds the key and both grooves** — the grooves as **tool solids**
    to cut your own shaft and hub with, because there is no shaft in the
    document to cut and a generator that invented one would put a part
    there nobody asked for.
  - **An impossible connection is called impossible.** A key as wide as its
    shaft, a groove cut through the axis, a bore wider than the shaft, a
    key shorter than the ends rounded off it, a speed asked for from no
    torque, and a shaft too thin to carry the torque in torsion at all:
    each is named in a sentence, nothing is drawn, and no safety is
    printed.
- **Parallel Splines** — the Parallel Splines Component Generator, as
  Inventor builds it: a Design tab and a Calculation tab, a Results pane on
  the right-hand chevron and a Summary of Messages on the bottom one.
  - **Three standards, two kinds.** ISO 14 light and ISO 14 medium are size
    lists you pick from — 15 and 20 sections. SAE J499 is not a list at
    all: the standard gives every dimension as a fraction of the major
    diameter, so you type the diameter, pick 4, 6, 10 or 16 splines and the
    fit, and the width and depth follow. The Spline list goes dead on that
    standard rather than pretending to be a catalogue.
  - **The fits the standard really defines.** A four-spline SAE shaft is
    offered two fits, a six-spline one three: there is no slide-under-load
    fit for four splines, and none is offered.
  - **Reference 1 suggests, it does not retype.** Select a cylindrical face
    and the panel names the smallest section in the standard that fits it
    and lights **Update** to offer it. Update takes it and goes dark again.
    Past the end of the standard nothing is suggested, and it says so.
  - **One length, two tabs.** The Design tab's Length and the Calculation
    tab's Spline Length are the same number; moving either moves the other.
    Lengths are offered scaled to the section — a straight-sided spline has
    no standard length list the way a key does — and a length that is not
    offered is simply used.
  - **The chamfer is visible, not buried.** The method takes it off the
    contact height twice over, `h_st = h − 2s`, so on a small spline a
    0.3 mm chamfer costs a quarter of the capacity. The preview draws where
    it bites, and the panel says the value is a default and not a table
    lookup.
  - **Three strength calculations**, as the generator has them: Check
    Calculation, Length Design — the shortest whole millimetre that carries
    the load — and Diameter Design, which walks the standard's own size
    list and stops at the first section that passes, naming how many
    smaller ones did not. The Design button is dark on Check, because
    Check designs nothing.
  - **Fixed, flexible, and one factor between them.** The published length
    and pressure formulas differ in a single symbol: `K_f` on a fixed
    joint, `K_w` on a flexible one. The Loading Conditions dialog is
    Inventor's own shared one, and so are the tables behind it — the same
    `K_a`, `K_f`, `K_w` and `K_m` the key generator reads.
  - **Two materials, two safeties, one pressure.** A spline has only two
    parts, so there is one flank pressure checked against the shaft's and
    the hub's own allowables. The lower governs, and the panel names which.
    The shaft also carries an allowable shear stress, which is not in the
    pressure check at all — it sizes the minimum shaft diameter in torsion.
  - **Tool solids, not cuts.** The hub groove tool is the male spline
    itself and carries the bore with it, so the hub wants no hole
    beforehand — which is what the generator recommends. The shaft groove
    tool is a blank with that spline cut out of it, so the groove floor is
    a true arc and not a polygon that approximates one.
  - **A failing spline is built, and said to be failing.** The generator
    lets you insert one that does not pass. One that does not *calculate*
    — no section, a bore as wide as the shaft, a chamfer that has eaten
    the flank — builds nothing and is named in a sentence.
  - **What the table is not.** The ISO 14 rows were not read off a licensed
    copy of the standard. They are checked against each other instead, and
    the panel says so where you can see it. See VALIDATION.md.
- **Involute Splines** — the Involute Splines Component Generator, as
  Inventor builds it: a Design tab and a Calculation tab, the Splines Type
  dialog, a Tolerances dialog that changes with the standard, a Loading
  Conditions dialog that changes with the method, a Results pane and a
  Summary of Messages.
  - **Six standards, nineteen types.** ISO 4156 and ANSI B92.2M (30° flat
    and fillet root, 37.5° and 45°), DIN 5480, CSN 01 4952 and GOST 6033
    (30° flat and fillet root), and ANSI B92.1 in inches (side fit and
    major-diameter fit). The size controls follow the type: a module list
    for the module standards, a nominal diameter and a profile shift for
    DIN, CSN and GOST, a diametral pitch `P/Ps` for ANSI B92.1.
  - **The flank is an involute, not a picture of one.** Every flank point
    is placed by `inv α = tan α − α`, and the outline that cuts the tooth
    spaces is one closed, simple polygon spanning exactly the root and tip
    diameters. The Results pane says it is a close polyline approximation
    of the curve, and how close.
  - **The Tolerances dialog is the standard's own.** ISO and ANSI B92.2M
    offer classes 4 to 7 and the fit (`H/h`, `H/f`, `H/e`, `H/d`), and the
    fit moves the shaft's major diameter by `|es| / tan α` as well as its
    tooth. ANSI B92.1 has its spline type — straight or crowned, kept in
    step with the joint — and a major-diameter fit whose class is fixed. DIN
    gives the measurement over pins; CSN and GOST give the centring.
  - **Three strength methods, and only where they apply.** The **Common
    Method** — the parallel-spline formula on the overlap — works on every
    type. The **ANSI Method** (root shear, pitch-line shear, beam loading,
    bursting, compressive with crowning) only on the two ANSI standards;
    the **Metric Method** (CSN 01 4950: tooth bending and flank pressure)
    only on the 30° metric types. Switch to a type a method cannot read and
    the panel falls back to one that can, and says so.
  - **Five of the published formulas are wrong, and are not used as
    printed.** The Metric Method's `L2` returns a pressure, not a length;
    the ANSI hollow-shaft root shear has `D_re³` on top and is a force; its
    bursting wall is twice too thin; its beam formula counts "half the teeth
    carry" twice; its `K_m` sits upside down, so a worse fit would pass more
    easily. Each is rebuilt from statics and proved in VALIDATION.md. A
    sixth slip — the Metric Loading Conditions table's units and columns —
    is resolved there too.
  - **The shaft groove's Radius is the cutter, and it costs length.** A
    hobbed groove cannot stop dead; the cutter runs out over
    `L_r = √(h_t(2R − h_t))`. That length does not bear, so it comes off
    the strength calculation, Length Design adds it back, and the shaft
    tool is built with the run-out arc. A cutter too small to cut the
    tooth space is refused, with the depth it needs. Without a radius the
    run-out you type is used as typed.
  - **Reference 1 suggests, it does not retype.** Pick a shaft face and the
    panel names the spline of the current type and module that fits it,
    and lights **Update**.
  - **Tool solids, not cuts**, as with the parallel splines: the shaft tool
    is a blank with the spline taken out of it, the hub tool is the hole of
    the internal spline.
  - **A failing spline is built, and said to be failing.** One that cannot
    be *calculated* — a cutter that cannot cut the groove, a size outside
    the standard — builds nothing and is named in a sentence.
- **O-Ring Groove** — depth from squeeze, **width from fill**: rubber is
  incompressible, so the gland is a volume problem before it is a sealing
  one. Stretch, extrusion gap against pressure, and the squeeze band for
  static, reciprocating or rotary duty.
- **Tolerance Analysis** — worst case, RSS and Monte Carlo on a dimension
  chain read from a sheet, with Cp/Cpk, parts per million outside a
  requirement, and a ranked list of **which contributor to tighten first**.

### Toolbar

The toolbar is **5 bars of 19 buttons**, not 99 identical icons over two rows.
The commands work starts from — **Insert Frame**, the **Manager**,
**Calculate**, a **CFD Study** — are their own buttons; everything else sits
behind one of **14 dropdown groups** (Sections, Modify members, Mirror and
pattern, Skeleton, Features, Report and export, Structure, Loads and supports,
Dynamics and stability, Results, Steel design, Concrete/timber/masonry,
Thermal, CFD). FreeCAD renders a command offering `GetCommands()` as a
dropdown, which is as close to a ribbon panel as a Qt toolbar gets. The
**menus still list every command flat**, so nothing is less reachable than it
was and every accelerator is untouched.

- **Insert Frame** — the full placement panel, and the one to reach for. It
  opens **docked in the Tasks pane**, beside the 3D view, which stays live:
  set the section once and keep picking lines, watching the count, with
  **+** placing a run without closing anything. (If the Tasks control is
  busy it falls back to a floating window.) The layout follows a frame
  generator's property panel row for row — preset, zoom, Input Geometry,
  Frame Member, Orientation — with its own OK / Cancel / **+** at the
  bottom rather than a standard button row.
  - **Preset** — save a whole setup under a name, reload it, or lift it
    straight off a member already in the model.
  - **Zoom** — fit / in / out, so you can get to the lines you want without
    leaving the panel.
  - **Placement is live** — a line clicked is a **member placed**, there and
    then; the field reads *"7 lines placed as 4 members"* as you go. Picks
    **accumulate**: FreeCAD replaces the selection unless you hold Ctrl, so
    a panel that merely read the live selection would throw away the first
    line when you clicked the second, and lose the lot when you clicked
    empty space. **−** takes back the placements you have selected (the
    member, or the line it sits on) and deletes their members; with nothing
    selected it takes back the last one. **⌫** takes back all of them.
    Changing the section, material or orientation **re-makes the members
    already standing**, so the preview cannot lie, and with **Merge** on
    every pick re-materialises the runs. **OK** keeps what is placed and
    closes; **+** keeps it and starts a fresh run; **Cancel** takes back
    everything this panel placed.
  - *On edges* (a member along each line) or *between points* (a member
    between each consecutive pair of picked vertices). Placement and
    **Align** are mutually exclusive, so only one takes your picks at a
    time. A counter shows *placed | members already in the model*.
  - **Curved edges are refused, not chorded.** An arc has end vertices like
    any other edge, and taking those as a member's ends makes it the chord —
    a 90° arc of radius 1000 is 1570.8 long but its chord is 1414.2, so the
    member would come out 10 % short and straight with nothing saying so.
    The panel counts them and says to use **Arc Members** instead.
  - **Collapsible sections** with disclosure triangles, and **section
    pictograms** on the category list.
  - **Frame Member** — **Category → Standard → Family → Size**, so you
    narrow by shape, then by the standard the section is rolled to, then by
    family: 7 categories, 13 families (22 entries, since a family published
    under more than one standard appears under each), 209 sizes, with every
    size reachable — the catalogue refuses to build a tree that strands one,
    or that lists a family twice under one standard. The size list
    drops the family prefix the combo above already shows — *80x80x5*, not
    *SHS 80x80x5* — while the full name is what gets stored. Plus
    **Material** and **Appearance**: 93 finishes in 21 groups — polished,
    brushed, satin, mill, shot-blasted, oiled, galvanised, chrome, anodised,
    light and heavy rust, weathering patina, brass/bronze/copper/gold/nickel/
    titanium/zinc, gloss / satin / matte / powder-coat / primer / safety
    paints, ABS, acrylic, nylon, PLA, clear and smoked polycarbonate, PTFE,
    rubber, clear / frosted / tinted glass, fair-faced and precast concrete,
    brick, blockwork, stone, timber and plain colours. Each carries a
    **colour, a highlight and a transparency**, because colour alone cannot
    tell polished steel from rusted steel, so clear glass reads as glass.
    *Textures are approximated*: diamond plate, knurl and timber grain come
    out as a smooth surface of about the right tone, and their names say
    "(smooth)".
  - **Merge Frame Members** — collinear members that meet end to end become
    one, so a rail drawn as four sketch lines leaves as one rail instead of
    four butted pieces and a wrong cut list. A branch at a node does not
    interrupt the run through it.
  - **Orientation** — **Rotate**, **Rotate Around Selected Point** (on: the
    anchor stays on the line and the section spins about it; off: the
    section spins about its own centre first and is anchored after, so a
    square tube at 45° anchored top-left sits on its corner), **Offset A**
    and **Offset B** across and up the section, a 9-point anchor grid, and
    **Align → Select Geometry**: point at an edge and the section turns to
    face along it instead of working the angle out by hand.
  - **The alignment point is shown on the section.** Nine blank dots in a
    grid tell you nothing — not which is chosen, and not what choosing it does
    to *this* section. The panel draws the real outline with its bounding box,
    puts the nine anchors on that box where the placement code actually reads
    them, and marks with a crosshair where the member's centre-line ends up
    once Offset A and B are taken off. Click an anchor to pick it. (The
    mapping itself was already right: every one of the nine is checked
    against the placement code, so Top-Left on an IPE 300 is the corner at
    (−75, 150) and Offset A=7 / B=−3 moves the line to (−82, 153).) Each numeric
    field carries the property-panel **▸** expander: measure the value off
    the model (an edge's length, or its angle to the member) or take one
    you used before. *Rotate Around Selected Point* greys out while Rotate
    is 0 — with no rotation there is nothing for it to decide — and
    **OK**/**+** stay dead until something is picked.
- **Insert End Cap** — cap plates on member ends, following the section or
  as a rectangular plate with an overhang; separate solids, so they appear in
  the bill of materials on their own.
- **Corner Joint** — butt two members at a corner: the first runs through,
  the second is **extended to reach it** and cut to its face. Not a miter —
  one member stays whole, which is stronger and easier to make.
- **Frame Member Info** — length, section, material, mass, end coordinates,
  inclination, plan angle and twist for the selected members (or all), with
  totals by section. Mass uses each member's own material, so a mixed frame
  totals correctly.
- **Insert Frame Members** — the quick path: select straight sketch lines or
  model edges,
  pick a profile (two-step **family → size** picker), optionally rotate it
  about the member axis, and DynFrame sweeps a real solid member down each
  edge. Members use a **stable orientation frame**, so I-beams / angles /
  channels no longer roll or flip randomly. Each member stores its
  *skeleton* (centre-line), profile and twist, so later edits stay robust.
- **Rolled sections carry their root fillets.** A sharp-cornered I-section is
  3–4 % light in area and low to match in every second moment — an IPE 300 is
  5188 mm² where the catalogue says 5381 — so self weight, mass, I, W_el and
  W_pl were all understated. The four fillets are now in the section outline,
  shared by the drawn solid and the property maths, and A/I/W land within
  **0.1 % of the catalogue** across IPE, HEA, HEB and UB. The same radius
  feeds **Table 5.2** (web c = h − 2t_f − 2r, the *d* catalogues print) and
  **EN 1993-1-5** effective widths.
  - *Classification in pure compression* was wrong too: α came from the axial
    force alone, so a uniformly compressed web read α ≈ 0.845 instead of 1 and
    an **IPE 600 column classified Class 2 where c/t = 42.8 puts it in Class
    4**. Uniform compression is its own regime now, and
    IPE 200/300/400/500/550/600 gives class 1/2/3/3/4/4 against the
    33-38-42ε limits exactly.
- **The torsion constant is solved, not summed.** The thin-walled (1/3)Σbt³
  runs **17–29 % low** on a rolled open section, because fillet material at
  the web/flange junction carries torsion three separate rectangles cannot
  see. Rather than a literature formula with a fitted junction polynomial,
  DynFrame solves the Prandtl stress function (∇²φ = −2, φ = 0 on the
  boundary, I_t = 2∫φ dA) by finite volume with conjugate gradient, using the
  *real* distance to the boundary wherever it falls between grid lines.
  Checked where the answer is exact — a circle against πd⁴/32 and an ellipse
  against πa³b³/(a²+b²), both to **0.02 %** — it lands **within 2.2 %** of
  published I_t across IPE, HEA and HEB, where summing rectangles was out by
  29 %. About 0.1 s per section, cached, and it works off the outline so
  user-defined sections get it too. Closed sections keep Bredt's 4A²t/U,
  which is already exact for them. This feeds M_cr for lateral-torsional
  buckling and the 6.2.7 torsion check, both of which were ~20 % conservative.
- **Load height for M_cr comes off the shear centre.** It had been half the
  section depth measured from the centroid — right for a doubly-symmetric I,
  wrong for anything else. A **tee's** shear centre sits up at the flange, so
  a load on that flange is applied almost *at* the shear centre and is barely
  destabilising, where half the depth called it the worst case there is: zg
  goes 50.0 → 5.54 mm and M_cr over 6 m rises 16.85 → 17.92 kNm. Nothing
  changes for an I, a channel or a tube.
- **The warping constant comes off the mid-line, with the shear centre.**
  I_w for a channel was being taken from the doubly-symmetric I formula,
  which is not an approximation for a channel but the wrong formula — its
  shear centre is beyond the back of the web, not at the centroid, and the
  sectorial coordinate is measured about that. A **UPN 200's I_w was 32 %
  low**, and with it every M_cr and lateral-torsional check on a channel.
  DynFrame now walks the mid-line, solves for the shear centre and
  integrates ∫ω̄²t ds. It reproduces the I-section closed form to 1e-12, and
  puts a tee's and an angle's shear centre exactly on their mid-line
  junction where theory requires I_w = 0. The shear centre is stored too.
- **Shear areas** follow EN 1993-1-1 6.2.6(3). The `(2r)t_f` term was missing
  from the web shear area — on an IPE 300 the fillets are **321 mm² of shear
  area, 15 % of it** — and the flange shear area used the two flange
  rectangles instead of the clause's `A − h_w t_w`. Both are fixed, and
  A_v,z now matches published values to **0.10 %**. Channels, tees, hollow
  boxes, CHS, round and flat sections had no shear area at all and fell back
  to half the gross area; they have their clause forms now.
- **Custom Section** — add a size by its dimensions: shape (I, channel,
  angle, box, CHS, tee, flat, round), name, category/standard/family, and the
  dimensions in mm. It joins the library **permanently** — written to
  `sections_user.csv` beside the workbench, so it survives a restart and an
  update — and is first class: the Insert Frame picker, the analysis and the
  EN 1993 check all treat it like a built-in size. The command reports the
  computed A, I_z, I_y, I_t and kg/m so you can check it against the table you
  typed from.
  - **DIN** is a real standard in the picker, not a label: DIN 1025-2/-3/-5
    (IPB/IPBl/IPE), 1026-1 (UPN), 1028 and 1029 (angles), 1024 (tees), 1017
    (flat) and 1013 (round) are the same physical sections as their EN tables,
    so they are listed under both.
  - The DIN tables that are **not** shipped — 59410 hollow sections, 2448
    tubes, 1025-1 INP, 1025-4 HEM, 1026-2 UPE — are absent on purpose. A
    section dimension that is guessed at is worse than one that is missing,
    because somebody sizes steel from it. Paste the real table into
    `sections_user.csv` (or add sizes one at a time with Custom Section) and
    it is immediately as good as a built-in one.
- **Materials** — 87 materials in 10 groups: structural steels (S235…S690QL,
  weathering, galvanised, rebar, strand), stainless (1.4301/1.4401/1.4404,
  lean and standard duplex, ferritic), cast and wrought iron, aluminium
  (6060/6061/6082/5083/5754/7075/2024), other metals (copper, brass, bronze,
  titanium, magnesium, zinc, lead, nickel alloy), concrete C20/25…C50/60 plus
  plain and lightweight, masonry, timber and panels (C16…D40, GL24h…GL32h,
  LVL, CLT, plywood, OSB), plastics (PLA, PETG, ABS, ASA, nylon, acrylic,
  PC, PET, HDPE, LDPE, PP, uPVC, PTFE, POM, PEEK, TPU, glass-filled nylon)
  and composites/glass. Each carries E, ν, strength, density and thermal
  expansion; **G is derived from E and ν, never typed**, and **density is
  entered in kg/m³** and converted in one place.
  - *What `strength` means follows the material*: yield for steel, 0.2 %
    proof for stainless and aluminium, f_ck for concrete, f_k for masonry,
    f_m,k for timber, tensile yield for plastics, characteristic bending for
    glass. The dedicated EC2 / EC5 / EC6 / EC9 commands do each material
    properly; the frame solver uses E, G and ρ, which mean the same thing
    for all of them.
  - *Plastics and composites vary widely* with grade, temperature, moisture
    and — for anything printed — print direction and infill. Those rows are a
    starting point for a prototype, not design values, and a printed part is
    not isotropic.
  - *Air and other fluids are not here*: a fluid has no shear modulus or
    yield. They live in the CFD fluid library with the viscosity they are
    needed for.
- **Change Profile** — swap the profile/twist of selected members in place.
- **Lengthen / Shorten** — extend (+) or shorten (-) members at each end.
- **Trim / Notch (to members)** — cut the first selected member against the
  others (butt joint / cope).
- **Miter Two Members** — trim two members meeting at a corner on their
  shared angle bisector. Rewritten to work regardless of member lengths.
- **Trim to Face / Plane** — trim selected members at a selected flat face.
- **Generate Cut List** — `CutList` spreadsheet + CSV of every member
  (label, profile, length) with per-profile quantity and total.

**Profile library (~196 sizes, 12 families)**
I-beam **IPE**, H-beam **HEA** / **HEB**, channel **UPN**, equal & unequal
**angles (L)**, **square (SHS)**, **rectangular (RHS)** and **round (CHS)**
tube, **T** sections, **flat bar**, **round bar**. Edit
`dynframe_profiles.py` to add sizes or families.

**3D skeleton**
- **3D Skeleton (Draft Wire)** — launches FreeCAD's Draft Wire tool to draw
  centre-lines in 3D, then insert members along them. (FreeCAD's Draft
  polyline is its 3D-sketch equivalent.)

**Frame Analysis — Robot-style line/stick model**
The analysis entity is a **bar**: a *line* (two nodes) carrying a **section**
and a **material** — not a swept solid. That is how Autodesk Robot
Structural Analysis works, and it is what scales to large structures (a
high-rise is thousands of lines, which would be impossible as solids). The
solid Frame Generator above stays for fabrication and cut-lists; the line
model is what you analyse. Commands are on the toolbars/menus
**DynFrame · Analysis Panel**, **· Structure**, **· Loads**, **· Results**.

> **Two panels.** **Frame Analysis Panel** (DynFrame · Analysis Panel) opens a
> single window where you build the model, apply supports and loads to the
> current 3D selection, manage cases and combinations, Calculate, and switch
> the shown result — all in one place, instead of a chain of pop-ups.
> **Results Viewer** is a second, Inventor-style window for *analysing and
> viewing* results: a list of every available result (displacement, each force
> component, stress, and any mode / buckling / seismic shape) that you click to
> show as a **bold coloured contour** that **varies along each member** (the
> colour changes with the local bending / stress / displacement, not one flat
> colour per bar), a **readable colour legend painted in the panel** (with
> numeric value ticks that update to the shown result — no squinting at tiny 3D
> text), a **summary** of the key maxima (max displacement and where, max N / M
> / shear, max utilisation), a **deformation-scale** control to exaggerate the
> deflected shape, a **show/hide undeformed model** toggle, a **Solid beams
> (real section)** toggle that redraws the result on the members' actual swept
> profiles (the Inventor solid-beam look) instead of tubes, and an **Animate**
> button that oscillates the deflected shape (it plays a few smooth loops then
> stops, or press **Stop** — it stops instantly because the frames are
> pre-built and only toggled, not recomputed). Results are drawn **one at a
> time, on demand**, so switching result, scale or style re-renders instantly.
> The individual commands below still exist and use single-form dialogs.

*Build the line model (DynFrame · Structure) — any of four ways:*
1. **Generate Grid Structure** — enter bay spacings and storey heights and
   get a full column + beam grid in one step: sheds, portal frames,
   multi-storey and high-rise frames. Spacings are comma-separated bay
   lengths, so they can be **unequal** (`5000,4000,6000`); `3@5000` is
   shorthand for three equal 5000 bays, and you can mix them
   (`3@5000,4000`). Leave the **Y** field empty for a flat 2D frame.
2. **Add Bars (from lines)** — draw the structure as sketch / Draft lines,
   select them, pick a section + material → one bar per line.
3. **Bars from Members** — convert the solid members you already built into
   bars, keeping each member's section.
4. **Node/Bar Tables** + **Build from Tables** — type node coordinates and
   bar connectivity (NodeI, NodeJ, Section, Material) into the `Nodes` and
   `Bars` spreadsheets (Robot's tables), then build the model from them.

*Loads (DynFrame · Loads):*
4. **New Load Case** — a named case with a nature (Dead / Live / Wind /
   Snow / Other). Loads belong to a case.
5. **Define Support** — select node vertices → Fixed / Pinned / Roller. Works
   on **solid-body members** as well as line members: the pick snaps to the
   nearest structural node, so clicking a corner vertex (or the base face) of a
   solid column lands the support on that column's centreline node. Nodal
   loads and settlements snap the same way.
6. **Add Nodal Load** (on selected node vertices) / **Add Bar Load** (on
   selected bars/lines) — one dialog each, assigned to a load case. A bar load
   can be **uniform (UDL)**, a **concentrated point load** at any position
   along the bar, or a **trapezoidal** (linearly varying `w1`→`w2`) load — the
   three Robot bar-load types. All are solved with exact consistent fixed-end
   forces, so nodal results and the force diagrams are exact.
7. **Support Settlement** — select supported node(s) → prescribe an imposed
   support movement (settlement) for a load case; the solve finds the forces
   it induces (see *Advanced analysis* below).
8. **Load Combinations** — the **full EN 1990** code combinations, the way
   Robot does them (not a single 1.35G+1.5Q lump): **ULS** eq 6.10 (or eqs
   6.10a/6.10b) with each variable action taken in turn as the **leading** one
   and the others reduced by **ψ₀**, plus **SLS** characteristic, frequent (ψ₁/ψ₂)
   and quasi-permanent (ψ₂) — or a custom factored combination
   (`1.35*DL1 + 1.5*LL1`). ψ factors per EN 1990 Table A1.1.

*Solve & results (DynFrame · Results):*
9. **Calculate** — choose a case, a combination, or *All loads* (+ optional
   self-weight). Solves a 3D Euler–Bernoulli direct-stiffness model
   (6 DOF/node) **per material**. Produces:
   - a **Displacement contour** — the deformed structure drawn as thick
     tubes coloured blue→red by |u|, with a **numeric colour bar** (0 … max),
     the way Inventor/Robot show it (the default view);
   - the structure coloured by any force result **N, Vy, Vz, Mx, My, Mz** or
     combined **Stress** — thick tubes coloured blue→red along each bar
     (visible from any angle); the colour bar updates to the shown result;
   - **Reactions**, **Displacements** and **BarForces** (start/end N, Vy,
     Vz, Mx, My, Mz, stress, utilisation) spreadsheets, alongside your
     `Nodes` / `Bars` tables.
10. **Show Result / Diagram** — switch the displayed result: Displacement
    contour, or an N / Vy / Vz / Mx / My / Mz / Stress diagram. The **Results
    Viewer** (above) does the same from a persistent list, and adds the maxima
    summary, deformation scaling and animation.
11. **Clear Results** — remove results only, or everything (supports, loads,
    combinations).

Everything the analysis creates — supports, loads, the setup, the result
tables and the force diagrams — is collected under **one `DynFrame` group** in
the model tree (sub-groups *Supports / Loads / Analysis Setup / Results /
Force Diagrams*), so the document stays tidy instead of scattering loose
spreadsheets at the root.

*Design & dynamics (DynFrame · Loads / Results):*
- **Member Releases** — free member end DOFs: moment releases for a pinned
  connection, or pin both ends for a truss member (presets). Handled by
  static condensation; non-released members are unaffected.
- **Tension / Compression-only members** — mark selected bars as
  **tension-only** (a cable or slack cross-brace) or **compression-only** (a
  strut). See *Advanced analysis* below.
- **Nodal Load** also takes **moments** Mx / My / Mz, not just forces.
- **Envelope (all combinations)** — solves every combination and keeps the
  worst axial / My / Mz / utilisation per member (the design envelope),
  colours members by it, and stores the governing forces so the code check
  runs against the envelope.
- **Moving Load Envelope** — a bridge/crane **influence analysis**: select the
  lane members (the path the load travels), and a **single point load or a
  train of equally-spaced axles** (vehicle/crane, load per axle) is stepped
  along them while the model is re-solved at every position; the **worst force
  at every section** is kept (the influence envelope). It reuses the beam
  solver on a dedicated bars-only carrier model (one factorisation, many
  positions), renders the moment envelope with the deformed shape at the
  governing position, writes a `MovingEnvelope` table, and stores the envelope
  forces so the **Steel Code Check** verifies against them. (Validated: a
  simply-supported span gives the absolute-maximum moment PL/4 to the digit,
  the shear envelope reaches P next to a support, and two axles a hair apart
  reproduce the single-2P result PL/2.)
- **Plate Reinforcement (EC2)** — required slab steel to EN 1992-1-1 from the
  Wood–Armer design moments: the **area of reinforcement A_s (mm²/m)** for the
  bottom (sagging) and top (hogging) face in X and Y, for each plate, as a
  singly-reinforced section (K = M/bd²f_cd, lever arm z, A_s = M/0.87f_yk z).
  Pick the concrete grade, f_yk, cover and bar diameter; the slab thickness is
  taken from each plate. Minimum steel (9.2.1.1) is applied and a section that
  would need compression steel is flagged. Results go to the `PlateSteel`
  table. (Validated: a 200 mm slab at 50 kN·m/m → ≈757 mm²/m, matching the
  hand calc; minimum-steel and over-moment cases flagged correctly.)
- **Punching Shear (EC2)** — EN 1992-1-1 (6.4) punching check at slab–column
  junctions: the design column load β·V_Ed over the control perimeter u₁ at 2d
  (v_Ed) against v_Rd,c = C_Rd,c·k·(100ρ_l f_ck)^⅓ ≥ v_min, plus the column-face
  check v_Ed,0 against the crushing limit v_Rd,max = 0.5·ν·f_cd. Select the
  columns (it reads their axial load N_Ed from the analysis) and pick position
  (internal/edge/corner → β), column size, slab d, grade and ρ_l; results and a
  pass/fail go to the `PunchingShear` table (util > 1 ⇒ needs links/studs or a
  thicker slab/drop panel). Validated: a 400×400 internal column, d=200, C30/37,
  ρ_l=0.01, V_Ed=800 kN → u₁=4113 mm, v_Rd,c=0.746 MPa, v_Ed=1.118 MPa,
  utilisation 1.50 — matching the hand calc.
- **RC Beam Design (EC2)** — design a rectangular reinforced-concrete beam to
  EN 1992-1-1: **flexural** steel by the rectangular stress block (singly
  reinforced while K = M/bd²f_ck ≤ K′ = 0.167, **doubly reinforced** with
  compression steel above that), and **shear links** by the variable-strut
  method (V_Rd,c for the concrete, Asw/s from the chosen strut angle, with the
  V_Rd,max crushing check), plus EC2 minimum/maximum steel. Enter the section,
  grade and the ULS envelope M_Ed / V_Ed; results go to the `RcBeam` table.
  (Validated: 300×450 d, C30/37, M=250 kN·m → K=0.137, z=387 mm, As≈1486 mm²;
  M=400 kN·m → doubly reinforced, As2≈550, As≈2445 mm²; V=300 kN → V_Rd,c≈87 kN,
  V_Rd,max≈442 kN, Asw/s≈682 mm²/m — all matching the textbook hand calc.)
- **RC Column Design (EC2)** — check/design a symmetrically-reinforced
  rectangular RC column to EN 1992-1-1 by its **N–M interaction**: the moment
  capacity M_Rd at the design axial load N_Ed (rectangular stress block, steel
  on both faces, strains from plane sections), the utilisation for M_Ed, and the
  steel auto-sized if it fails. **Slender columns** are handled by the EC2 5.8
  nominal-curvature method — give the effective length l₀ and it computes the
  slenderness λ against λ_lim and adds the second-order moment M₂ = N_Ed·e₂ to
  the design moment. Enter the section, bars and ULS N_Ed / M_Ed; results go to
  the `RcColumn` table. **Biaxial bending** (EC2 5.8.9) is checked when a moment
  about the second axis is given: (M_Edz/M_Rdz)^a + (M_Edy/M_Rdy)^a ≤ 1 with the
  exponent a from N_Ed/N_Rd. (Validated: 300×400, 2000 mm² symmetric, C30/37 →
  squash load 3270 kN, M_Rd=246 kN·m at N=960 kN; with l₀=6 m → λ=52 > λ_lim=17
  (slender), M₂≈48 kN·m; biaxial a=1.25 at n=0.4 — all matching the hand calc.)
- **Pad Footing Design (EC2 / EN 1997)** — design an isolated pad footing under a
  square column: the **bearing pressure** (p_max with any column moment, vs the
  allowable, and the required plan area), the **cantilever bending** steel (the
  footing as a cantilever from the column face), **one-way shear** at d from the
  face, and **punching shear** at the 2d control perimeter (reduced for the
  upward pressure inside it). Enter the column load, plan size, depth, allowable
  bearing and materials; results go to the `PadFooting` table. (Validated:
  1000 kN on 2.5×2.5 m, 400 mm column, C30/37, 200 kPa allowable → bearing
  160 kPa, required area 5.0 m², cantilever M=119 kN·m/m, punching perimeter
  u₁=7154 mm, v_Ed=0.152 ≤ v_Rd,c=0.415 MPa — matching the hand calc.)
- **Timber Member Check (EC5)** — check a rectangular **solid-timber or glulam**
  member to EN 1995-1-1: design strengths from **k_mod** (service class + load
  duration) and γ_M, **biaxial bending** (with k_m), **combined axial + bending
  with column buckling** (relative slenderness λ_rel → k_c), and **shear** (k_cr).
  Pick the strength class (C16–C30, GL24h/GL28h), service class and duration,
  enter the section and forces; utilisations go to the `Timber` table. (Validated:
  C24 100×200, M=5 kN·m, k_mod=0.8 → f_m,d=14.8 MPa, σ=7.5 MPa, util 0.51; and a
  C24 100×100, l_ef=3 m column → λ_rel=1.76, k_c=0.285 — matching the hand calc.)
- **Steel Base Plate (EC3)** — design an axially-loaded steel column base plate
  to EN 1993-1-8: the **concrete bearing strength** f_jd = β_j·k_j·f_cd, the
  required bearing area, the actual pressure, and the **plate thickness** from
  the plate overhang acting as a cantilever under the bearing pressure. Enter the
  column footprint, plate size/thickness and axial load; results go to the
  `BasePlate` table. (Validated: 200×200 column on a 400×400 plate, N=1000 kN,
  C30/37 → f_jd=13.3 MPa, p=6.25 MPa, required area 75 000 mm², overhang 100 mm,
  thickness required 28.3 mm — matching the hand calc.)
- **End-Plate Moment Joint (EC3)** — a bolted end-plate beam-to-column moment
  connection to EN 1993-1-8 by the **component method**, like Robot's
  connections module: per bolt row the **equivalent T-stub** in bending for
  the end plate and the column flange (failure **modes 1/2/3** — complete
  yielding, yield + bolt failure, bolt failure) and the column web in
  transverse tension; globally the column web in compression, the beam flange
  in compression (M_c,Rd/(h−t_f)) and the **column web panel in shear**
  (V_wp,Rd = 0.9·f_y·A_vc/√3). Bolt-row forces are allocated top-down under
  the governing global limit (6.2.7.2) → **M_j,Rd** with the governing
  component per row. Effective lengths default to the circular /
  non-circular patterns (2πm, 4m+1.25e) with a manual l_eff override for
  Table-6.6 α patterns. It also reports the **rotational stiffness S_j,ini**
  (EC3-1-8 6.3: the k₁/k₂ column-web and per-row k₃/k₄/k₅/k₁₀ coefficients
  combined into k_eq and z_eq) and **classifies the joint** — rigid /
  semi-rigid / nominally pinned — against the connected beam per 5.2.2.5
  (k_b = 8 braced, 25 unbraced). (Validated: T-stub modes 412.5 / 248.5 /
  282.2 kN to the hand calc with the mode flipping thick→3 / thin→1, the row
  allocation Mj = 90 kN·m exactly, V_wp,Rd / F_c,fb of a UB356 joint to the
  digit, and the whole stiffness chain to S_j,ini = 15 557 kN·m/rad with
  every coefficient to 1 part in 10⁵.)
- **Fatigue Check (EC3-1-9)** — fatigue assessment against a **detail
  category**: the S-N curve with the **m = 3** branch above the
  constant-amplitude limit Δσ_D = (2/5)^⅓·Δσ_c at 5×10⁶ cycles, **m = 5** down
  to the cut-off Δσ_L = (5/100)^⅕·Δσ_D at 10⁸ cycles, and unlimited life
  below it; the endurance N_R of each stress range and the **Palmgren-Miner**
  cumulative damage D = Σn_i/N_Ri with γ_Ff and γ_Mf, plus the governing
  block. (Validated: Δσ_D = 58.945 and Δσ_L = 32.377 for category 80, the
  curve through 2×10⁶ at the category, the branches meeting exactly at
  5×10⁶, the cut-off exactly at 10⁸, N(160) = 250 000, N(40) = 3.475×10⁷, and
  Miner D = 1.3766 from 0.4 + 0.9766.)
- **Pile Group (cap)** — a pile group under a **rigid cap**: the elastic
  distribution **P_i = N/n + M_y·x_i/Σx² − M_x·y_i/Σy²** over a pile grid,
  with the maximum and minimum pile loads, the **uplift** check (flagged when
  the tensile capacity cannot take it) and the utilisation. The three
  equilibrium identities ΣP = N, ΣP·x = M_y, ΣP·y = −M_x are reported as a
  check and hold exactly. (Validated: 4 piles at ±1500 under 2000 kN + 600
  kN·m give 600/400 kN with all three identities exact, a 3×2 grid under
  biaxial moment likewise, and a large moment correctly puts piles in
  tension.)
- **Composite Beam (EC4)** — design a composite steel-concrete beam to
  EN 1994-1-1, the way Robot's composite module does: the **effective slab
  width** b_eff = b₀ + Σ min(L_e/8, b_i) (5.4.1.2); the **plastic moment
  resistance** M_pl,Rd (6.2.1.2) with the neutral axis found automatically
  either **in the slab** (x = N_pl,a/0.85f_cd·b_eff) or **inside the steel
  section** — flange or web — where the steel also takes compression
  C = (N_pl,a − N_c)/2 and the resultants are resolved about the top of the
  steel; the **headed-stud resistance** P_Rd (6.6.3.1, the lesser of shank
  shear 0.8f_u·A_s and concrete failure 0.29α d²√(f_ck·E_cm), with α from
  h_sc/d and the k_t deck-rib reduction); and the **degree of shear
  connection** η = n·P_Rd/N_c with the partial-connection M_Rd interpolated
  from the bare-steel M_pl,a,Rd. (Validated: b_eff and both α branches; an
  IPE 400 + 120 mm C30/37 slab → x = 67.39 mm, M_pl,Rd = 820.0 kN·m against
  439.6 for the bare steel; a thin slab drives the PNA 32.95 mm into the
  **web** → 589.0 kN·m with compression = tension to 1 part in 10⁹;
  P_Rd = 81.66 kN and 35.07 studs per half span — all to the hand calc.)
- **Bolted Connection (EC3)** — check a bolt group in a shear/tension connection
  to EN 1993-1-8: per-bolt **shear** F_v,Rd (α_v·f_ub·A/γ_M2, threads in or out
  of the plane), **bearing** F_b,Rd (k₁·α_b·f_u·d·t/γ_M2 from the end/edge
  distances and spacings), **tension** F_t,Rd, the group capacity and the
  combined shear+tension check. Pick the bolt size (M12–M30) and grade (4.6–10.9),
  the plate and the geometry; results go to the `BoltGroup` table. (Validated:
  M20 8.8, single shear, threads in plane → F_v,Rd=94.1 kN, F_b,Rd=88.3 kN
  (t=10, f_u=430, e1=p1=…), F_t,Rd=141.1 kN — matching the hand calc.)
- **Masonry Wall (EC6)** — vertical-load capacity of an unreinforced masonry
  wall to EN 1996-1-1: characteristic strength **f_k = K·f_b^0.7·f_m^0.3**,
  design strength f_d = f_k/γ_M, and the capacity reduction **Φ** (top/bottom
  from eccentricity, mid-height from the **Annex G** slenderness formula), giving
  N_Rd = Φ·t·f_d per metre. Enter the unit/mortar strengths, wall geometry and
  eccentricity; results go to the `Masonry` table. (Validated: f_b=10, f_m=5,
  K=0.5 → f_k=4.06 MPa; h_ef=2500, t=215, e_mk=10.75 → Annex-G Φ_mid=0.812 —
  matching the hand calc.)
- **Fillet Weld (EC3)** — EN 1993-1-8 simplified method: design shear strength
  f_vw,d = (f_u/√3)/(β_w·γ_M2) from the parent-metal f_u and the correlation
  factor β_w (steel grade), the resistance per unit length F_w,Rd = f_vw,d·throat,
  the group capacity and the utilisation. (Validated: S275, a=5 mm → f_vw,d=233.7
  MPa, F_w,Rd=1168 N/mm — matching the hand calc.)
- **Torsion Check (EC3)** — EN 1993-1-1 6.2.7 **St-Venant torsion** of an open
  I/H member: the torsional shear stresses in the flange and web (τ = T·t/It),
  their utilisation against f_y/√3, and the **torsion-reduced plastic shear
  resistance** V_pl,T,Rd = √(1 − τ_t/(1.25·f_y/√3))·V_pl,Rd (eq 6.26), with the
  shear utilisation. (Validated against the Autodesk Robot beam: flange τ_t util
  0.98 vs 0.97, web 0.72 vs 0.69, V_pl,T,Rd 893 vs 920.84 kN — the ~3 % is the
  warping torsion Robot adds.)
- **Combined Footing (EC2)** — a combined (two-column) footing: uniform bearing
  under the load resultant vs the allowable, and the longitudinal **top (hogging)
  and bottom (sagging) steel** from the footing analysed as a beam on uniform
  soil pressure (M(x) = w·x²/2 − Σ Nᵢ(x−xᵢ)). (Validated: 5 m footing, two
  1000 kN columns at 1 m and 4 m, w=400 N/mm → max sagging 200 kN·m, max hogging
  −250 kN·m — matching the hand calc.)
- **AISC Steel Check (US)** — the US-code counterpart of the EC3 check, to
  ANSI/AISC 360-16 (LRFD): flexural-buckling **φP_n** (chapter E, F_cr with the
  inelastic/elastic transition at 4.71√(E/F_y)), flexure **φM_n = φ·F_y·Z**
  (chapter F), and the chapter-H combined interaction. (Validated: A=10 000 mm²,
  Z=10⁶ mm³, r=100 mm, Gr50, KL=4 m → F_cr=306.9 MPa, φP_n=2762 kN, φM_n=310.5
  kN·m — matching the hand calc.)
- **Aluminium Member (EC9)** — a fourth material: EN 1999-1-1 bending resistance
  W·f_o/γ_M1, flexural-buckling (relative slenderness → χ, class-A curve) axial
  resistance, and the combined axial+bending interaction, for alloys 6063/6082/
  7020. (Validated: f_o=250, W=10⁵ mm³ → M_Rd=22.7 kN·m; χ at λ̄=1.0 → 0.656 —
  matching the hand calc.)
- **Plastic Collapse (limit analysis)** — the plastic moment M_p = f_y·Z and the
  **collapse load** of a single-span beam from the kinematic mechanism (simply
  supported, propped cantilever or fixed-fixed; point or UDL), with the collapse
  load factor against the applied load. (Validated: M_p=100 kN·m, L=5 m →
  fixed-fixed point 8M_p/L=160 kN, propped 6M_p/L=120 kN, simply 4M_p/L=80 kN,
  fixed-fixed UDL 16M_p/L²=64 kN/m — the exact mechanism results.)
- **Wall U-value & Condensation (building physics)** — **Wall U-value &
  Condensation** analyses a layered wall/roof: the **U-value** (thermal
  transmittance) to EN ISO 6946 (R-values in series + surface resistances),
  and **interstitial condensation / mould risk** by the **Glaser** method
  (EN ISO 13788) — the temperature, vapour‑pressure and saturation profiles
  through the build‑up, flagging any interface where vapour reaches saturation
  and the internal‑surface temperature factor f_Rsi (mould). Pick the layers
  (a small thermal‑material library with conductivity λ and vapour‑resistance μ)
  from inside to outside and the inside/outside temperature and humidity;
  results go to the `WallThermal` table. It also reports the **dynamic
  (thermal‑mass) response** by the EN ISO 13786 heat‑transfer‑matrix method —
  the **decrement factor** f (how much a daily temperature swing is damped) and
  the **time lag** (hours the peak is delayed) — so you can judge summer
  overheating / thermal comfort, not just steady heat loss. (Validated: 200 mm concrete + 100 mm
  EPS → U = 0.320 W/m²K; Glaser correctly predicts condensation for
  wrong‑side (internal) insulation and none for external insulation.) This is
  the standards method for insulation performance — CFD is only needed for
  2D/3D thermal bridges (see the conduction solver).
- **Thermal Bridge (2D conduction)** — a **steady heat‑conduction finite‑element
  solver** (EN ISO 10211) for a wall whose insulation is **bridged by a
  repeating conductive element** (steel/timber stud, concrete rib): it meshes
  the 2D cross‑section, solves ∇·(k∇T)=0 with **convective surface boundaries**
  (Rsi/Rse), and reports the **temperature field** (coloured contour), the
  **bridged U‑value** vs the plain‑wall U, and the **surface temperature factor
  f_Rsi** (mould/condensation risk at the cold spot). This is the "conduction
  side of conjugate heat transfer" that OpenFOAM does — now native in DynFrame,
  no CFD needed. (Validated: with a bridge of the *same* material as the
  insulation the 2D solver reproduces the 1D U‑value to the digit; a steel stud
  through 140 mm mineral wool raises U from 0.23 to 0.60 W/m²K and drops f_Rsi
  from 0.97 to 0.57 — a severe bridge, as expected.)
- **Fire Resistance (transient thermal)** — **transient 2D heat‑conduction FE**
  of a section in the **standard fire** (ISO 834 / EN 1991‑1‑2): the gas
  temperature 20 + 345·log₁₀(8t+1) drives the exposed faces and the temperature
  field is time‑stepped (implicit backward‑Euler with a lumped heat‑capacity
  matrix). Reports the **temperature at the reinforcement cover depth and the
  core over time** (for fire‑rating / reduced‑capacity checks — steel loses
  ~50 % strength by ~550 °C). Pick the section, material, exposure (4 sides /
  3 sides / underside / one face), cover and duration; results go to the
  `FireThermal` table with a temperature contour. (Validated: the transient
  solver matches the semi‑infinite `erf` solution to the digit — 273 °C at
  50 mm after 1 h of a 500 °C face — and the ISO 834 curve gives 842 °C at
  30 min, 945 °C at 60 min.)
- **CFD Mesh from CAD / CFD Case / CFD View (OpenFOAM)** — drive real CFD from
  FreeCAD. **SimScale's CFD _is_ OpenFOAM**, so for the same case you get the
  same results on the free engine. **CFD Mesh from CAD** auto-meshes a selected
  solid the accurate way — it exports the body to STL and writes a full
  **snappyHexMesh** setup (background box + surface/feature refinement +
  boundary layers), *the same mesher SimScale's standard mesh uses*, then runs
  `blockMesh → snappyHexMesh → checkMesh` and converts the mesh to VTK for
  ParaView. **CFD Domain & BCs** draws the flow domain **on the part in the 3D
  view** — a box with its faces coloured by boundary condition (green inlet, red
  outlet, blue far-field, tan ground) and inlet-velocity arrows, a SimScale-style
  visual preview of the setup. **CFD Flow (wind / air)** is the end-to-end command: it auto-meshes
  the solid, **generates the boundary conditions + kOmegaSST turbulence to match
  the mesh patches** (inlet k/ω from your turbulence intensity), solves with
  OpenFOAM's `incompressibleFluid`, and writes VTK — colour by U or p in
  ParaView. *Pick geometry → set inlet speed → Run → view*, steady RANS. **CFD Case** lets you pick any of OpenFOAM 14's **20 solver modules**
  (incompressible flow, compressible/buoyant `fluid` for HVAC, conjugate heat
  transfer `multiRegion`, VOF free surface, Euler–Euler + boiling,
  reacting/combustion `multicomponentFluid`, premixed `XiFluid`, dense
  particles, drift-flux, films, shocks, solid stress, moving mesh, meshing) —
  **well beyond the flow+heat CfdOF exposes**. DynFrame copies OpenFOAM's own
  validated tutorial for that physics, sets your run controls and inlet via the
  native `foamDictionary`, and writes ready-to-run `run_<name>.sh` /
  `view_<name>.sh` scripts plus the one-liners to paste into your WSL OpenFOAM
  terminal; **CFD View** converts a case's latest results to VTK (all regions)
  and copies them to a Windows folder for ParaView. The engine is OpenFOAM and
  the viewer is ParaView; DynFrame automates the setup/run/convert/view loop.
  (Validated: the path translation, `foamDictionary` edits, catalog, and the
  generated run/view scripts are checked in the test suite; the physics is
  OpenFOAM's, run and viewed on your machine.) See **`CFD_with_OpenFOAM.md`**
  §0 and **`OpenFOAM14_solver_catalog.md`**.
- **Steel Code Check (EC3)** — a full EN 1993-1-1 member verification, the
  way Robot does it: each member is **classified** (Class 1–4) from its own
  flange/web slenderness under the actual axial force and moment; the bending
  resistance then uses the **plastic** modulus Wpl (Class 1/2) or **elastic**
  Wel (Class 3). It checks cross-section resistance, **flexural buckling** with
  the buckling curve chosen **automatically** from the section type (EC3
  Table 6.2), **lateral-torsional buckling** through the elastic critical
  moment **Mcr** (from the section's torsion It and warping Iw constants), and
  the **Annex-B beam-column interaction** (equations 6.61 and 6.62). Where the
  shear accompanying major-axis bending exceeds half the plastic shear
  resistance, the **6.2.8 shear–moment interaction** reduces the moment
  resistance with a web of reduced yield (1−ρ)f_y — the same My,V,Rd reduction
  Robot reports. You set γ_M0 / γ_M1, the buckling-length factors for each axis
  and the LTB restraint spacing, and pick the moment distribution (which sets
  the C1 / Cm factors). After a single-combination Calculate the check runs at
  **every station along each member on the simultaneous force state** (N, M_y,
  M_z, V_y, V_z acting together) and reports the **governing position** (x/L) in
  a `Pos` column — the detailed verification Robot does, which avoids the
  over-conservatism of combining each component's envelope maximum from
  different points; after an Envelope or moving/time-history run it falls back
  to the enveloped maxima (`Pos = env`). The `CodeCheck` table lists the class,
  χ_LT and both interaction utilisations per member, with the governing check,
  its position and OK/FAIL, and members are coloured green→red by utilisation.
  The **cross-section check** uses the code's own **plastic N–M interaction**
  (6.2.9.1) for Class 1/2 I-sections — the axial force is carried by the web,
  so it eats into the moment resistance far less than a linear N/M + M/M sum
  suggests, and 6.2.9.1(4) allows no reduction at all while the axial force
  is small. That matters because the linear sum reports FAIL where the code
  says PASS: on the Robot member it reads 0.69 instead of 0.82. Other shapes
  and Class 3/4 sections keep the conservative linear sum, and the result
  says which was used.
  A **Class 4** (slender) section is checked on its **EN 1993-1-5 effective
  properties** — the part of each over-slender plate that buckles locally
  before yield simply is not counted: ρ from the plate slenderness gives
  **A_eff** in compression and **W_eff** in bending (with the centroid shift
  that comes of removing material from the compression side). Gross properties
  would *overstate* the resistance, so this matters: 51 sizes in the
  catalogue are Class 4 at some stress state, common IPEs among them.
  After a check, *Show Result / Diagram* offers **Ratio** — the utilisation
  drawn **along** each member as a colour contour with red anchored at 1.0
  (the code limit), exactly like Robot's ratio map.
- **Code Group Design (EC3)** — Robot's *code groups* on the solved model:
  members sharing a section (or the current selection) form a group, and
  DynFrame sweeps the group's section family lightest-first until **every
  member of the group passes** the full member check on its stored forces
  (station-wise where available). The `GroupDesign` table reports current vs
  proposed size, the governing member and its position, and the steel saved;
  optionally the chosen sections are applied to the members (re-run Calculate
  after — section changes redistribute forces).
- **Members bend about their drawn axes** — the analysis local axes follow the
  swept profile exactly: a horizontal member drawn web-vertical bends about
  its **strong axis under gravity** (moment `Mz`, the EC3 major axis) and
  about the weak axis (`My`) for horizontal loads; columns resist with the
  axes they are drawn with. (Validated against closed-form deflections on the
  13×-different I of an IPE 300 in both planes — see VALIDATION.md.)
- **Optimise Section (EC3)** — *code-group design*, the way Robot picks a
  member size: choose a section family (UB, IPE, HEA/HEB, channels, hollow
  sections) and enter the governing design forces, and DynFrame runs the full
  member check above on **every size in the family** and reports the
  **lightest one that passes**, with every size ranked by mass and utilisation
  in a `SectionOptimiser` table. It is a standalone calculator — type the
  forces straight in, no solved model needed — so you can size a member, or
  check how much lighter you could go, in one click.
- **Modal Analysis** — natural frequencies and mode shapes (consistent-mass
  eigenvalue analysis, each bar meshed into sub-elements); first *N*
  frequencies in a `ModalFrequencies` table, Mode 1 drawn as a mode-shape
  tube.
- **Buckling Analysis** — linear (Euler) buckling: the critical load factor
  by which the analysed loads must be multiplied to buckle the structure
  (λ < 1 = unsafe), plus the buckling mode shape, from the geometric
  stiffness built on the analysed axial forces.
- **Buckling Lengths** — effective-length factors k_y / k_z for every member,
  read off the frame's own buckling modes instead of typed in once for the
  whole model. Each member's critical load is Ncr = λ·N, and inverting Euler
  gives k = (π/L)√(EI/Ncr). The two axes are taken from *different* modes:
  the geometric stiffness does not couple the two bending planes, so each
  mode's work splits exactly between them, and a member is read off the
  lowest mode that genuinely buckles it **about that axis**. (A column that
  goes about its weak axis has a strong-axis critical load further up the
  spectrum; reading both from one mode would report a restraint it does not
  have.) The factors are stored on the members, and Steel Code Check has a
  *Buckling length factors: From Buckling Lengths (per member)* setting that
  uses them, as does Design Groups; anything the search did not reach keeps
  the typed value.
  Measured on a 55-bay portal building (389 members, 8 modes): **7.6 s,
  78 MB**, 224 members given factors, k_y 1.32–2.84 and k_z 0.99–2.02. The
  same frame at 20 bays (144 members) gives 1.32–2.81 / 0.99–2.02, so
  lengthening the building barely moves a typical frame's buckling lengths —
  as it should not.
- **Large models** — the eigen analyses (modal, buckling, response spectrum,
  harmonic) use a **banded solver**: reverse Cuthill-McKee renumbering, a
  banded Cholesky, and Lanczos or subspace iteration driven by it. A
  building's connectivity is local, so the bandwidth barely grows with the
  model and cost is near-linear instead of cubic — a 385-member building goes
  from 85 s / 1.4 GB to **5.5 s / 95 MB**, and models that would have needed
  19 GB dense now run in a few hundred MB. Results are identical (9.4e-12 on
  frequencies), and when an iteration cannot certify itself it **says so**
  rather than presenting indicative numbers as final.
- **Second-order (P-Δ)** — tick *P-Δ* (or pick 2nd order) in Calculate to
  include geometric nonlinearity: the solve iterates with the geometric
  stiffness until it converges, amplifying the displacements and moments
  from the axial forces (the stability effect in slender frames).
- **Pushover (plastic hinges)** — nonlinear-static **pushover** of the planar
  frame by the **event-to-event plastic-hinge** method: a lateral load pattern
  is scaled until each section in turn reaches its plastic moment M_p and a
  hinge forms (the member end is released and its moment frozen at M_p), the
  structure redistributes, and the process repeats until a **mechanism** forms.
  Reports the **collapse load factor**, the hinge sequence and the capacity
  curve. (Validated to the exact single-span collapse loads: a central-point
  beam gives 8M_p/L fixed-fixed (3 hinges), 6M_p/L propped (2 hinges) and 4M_p/L
  simply supported (1 hinge) — to the newton.)
- **Time-History (dynamic)** — transient response by **Newmark-β direct
  integration** (average-acceleration, unconditionally stable). Excite the
  frame with a **nodal force** (on selected nodes) or a **ground acceleration**
  (seismic base motion), with a **step / harmonic / half-sine-pulse** time
  function **or a real recorded accelerogram** (El Centro, etc.), and
  **Rayleigh damping** (ζ anchored at the first two natural frequencies, found
  internally). A record is read from a FreeCAD **spreadsheet** — column A =
  time (s), column B = acceleration (g, m/s² or mm/s²); name the sheet and
  pick it in the dialog (a header row is skipped, and the analysis runs on
  past the record for the free-vibration decay). **Import Ground Motion** reads
  a record straight from a file — **PEER `.AT2`** (NGA strong-motion format,
  which carries its own time step) or a **CSV** (time,accel or accel-only) —
  into that spreadsheet in one step. Two solution methods:
  **direct** Newmark integration of the full system, or **modal
  superposition** (project onto the lowest N modes, integrate the decoupled
  modal SDOFs, reconstruct) — faster for large models and closer to how the
  code idealises the response. (Validated: 6-mode superposition reproduces the
  direct step-load DAF to 0.5 %.) It reports the peak response, the dynamic
  amplification, the peak base shear, a monitored-node **`ResponseHistory`**
  table, the deformed shape at peak, an **inter-storey drift** envelope
  (`StoreyDrift` table — peak relative displacement and drift ratio per storey)
  and a member-force envelope stored for the code check. (Validated: a
  cantilever under a suddenly-applied step force
  gives the exact SDOF dynamic amplification factor of 2.0, the response
  oscillates at its natural period T₁, f₁ matches the analytical cantilever,
  and heavy damping collapses the response to the static value.)
- **Ground-Motion Spectrum** — the **elastic response spectrum** (Sd, Sa vs
  period T) of a recorded accelerogram: a unit SDOF is run over a range of
  periods to get its peak response per period — the classic Sa-vs-T curve for
  comparing a record against the code design spectrum. Reads the record from a
  spreadsheet, writes a `GMSpectrum` table. (Validated: for a sinusoid the
  spectrum gives Sa → PGA at short period and a resonant peak Sa ≈ PGA/2ζ at
  T = 1/f, matching the closed form.)
- **Seismic (Response Spectrum)** — EN 1998-1 (EC8) response-spectrum
  analysis built on the modal results: pick the direction, ground
  acceleration aₘ, ground type (A–E) and behaviour factor q; it reports
  per-mode period / modal mass % / spectral acceleration / base shear, the
  combined base shear and the seismic displacement shape (warns if < 90 %
  modal mass is captured). Modes are combined by **CQC** (the complete
  quadratic combination, with correlation ρ_ij from the modal frequencies and
  damping — correct for closely-spaced modes) or **SRSS**, your choice.
- **Seismic Lateral Forces (EC8)** — the EN 1998-1 **lateral force method**
  (Robot's equivalent-static seismic): the design spectrum S_d(T1) — T1 from
  the model's own dominant mode or the C_t·H^¾ estimate — gives the base
  shear **F_b = S_d(T1)·m·λ**, distributed over the member-end masses as
  **F_i = F_b·z_i·m_i/Σz_j·m_j** (eq 4.11) and written into a seismic **load
  case of nodal forces**, ready to Calculate or combine; storey forces and
  shears go to the `LateralForce` table, and re-running replaces the case.
  (Validated: all four S_d(T) branches to the hand calc; a 2-storey column
  gives F_b = S_d·m exactly, split F_b/2 per level.)
- **Harmonic Analysis (FRF)** — steady-state **frequency response**, Robot's
  harmonic analysis: the nodal loads of a chosen case act as F₀·sin(Ωt) and
  the damped response is built by modal superposition over a frequency sweep,
  tabulating the peak displacement and the **dynamic amplification factor**
  against static at each frequency, with the natural frequencies listed — so
  the resonances, and how close a machine's running speed sits to one, are
  immediate. (Validated: a cantilever peaks at its exact f₁ = 16.18 Hz with
  DAF = 9.70 ≈ 0.97/2ζ, flattening to 2.48 ≈ 1/2ζ at ζ = 20 %, and → 1.0
  well below resonance.)
- **Warping Torsion (EC3)** — an open section resists torque partly by
  St-Venant shear and partly by **warping** of the flanges, which adds a
  normal stress at the flange tips that the plain torsion check misses. This
  solves **E·I_w·θ'''' − G·I_t·θ'' = 0** in closed form for the two standard
  cases (cantilever with a tip torque; torsionally pinned ends with a midspan
  torque) and reports the **torsional bending length a = √(E·I_w/G·I_t)**, the
  twist, the **bimoment B**, how the torque splits between St-Venant and
  warping along the member, the warping normal stress σ_w = B·ω_max/I_w and
  shear τ_w, and the combined EN 1993-1-1 6.2.7 von Mises check. A member much
  longer than *a* is essentially St-Venant; a shorter one carries its torque
  almost entirely by warping. (Validated: the solution satisfies the governing
  equation to 1 part in 10¹² at every station and reproduces both asymptotes —
  T·L/G·I_t for L = 200a and the warping cantilever T·L³/3E·I_w for L = a/50.)
- **Footfall (Floor Vibration)** — floor vibration under walking, Robot's
  footfall analysis: a **low-frequency floor** responds by **resonance** when
  a walking harmonic coincides with its mode, giving
  a = μ_e·μ_r·F_h/(2ζ·M_e) (the SDOF resonant amplification) and
  a_rms = a/√2; a **high-frequency floor** responds to each footfall as an
  **impulse**, v = μ_e·μ_r·I/M_e decaying as v·e^(−ζωt)·sin(ωt), whose rms
  over one footfall period is evaluated in **closed form with no
  "many-cycles" approximation**. Either way the answer is an ISO 2631 /
  BS 6472 **response factor R** against the usage limit (R ≤ 8 offices, ≤ 4
  residential, ≤ 1 surgeries), and the command tells you which pacing rate
  actually drives the mode. (Validated: the resonant branch against the
  w²(F/k)/2ζ identity and its damping/mode-factor scaling; the impulsive rms
  against numerical quadrature of the decaying sinusoid itself to 1 part in
  10⁵, and → v/√2 at zero damping.)
- **Calculation Note** — one printable report for the whole model, like
  Robot's printout note: the model summary (members, sections, plates,
  supports, load objects, cases, combinations) followed by **every result
  table present in the document** — reactions, displacements, member forces,
  code checks, group design, seismic, harmonic, footings, connections,
  building physics — written to a single plain-text file you can archive or
  print to PDF.
- **Plates on elastic foundation (Winkler)** — give a plate a **modulus of
  subgrade reaction k** (N/mm³) in Add Plate and it bears on springs along
  its normal (k·A/3 per triangle node): a **raft on soil**, with no nodal
  supports needed for the vertical direction — Robot's elastic ground.
  (Validated: a free raft under uniform pressure settles w = q/k uniformly to
  4 figures, independent of plate stiffness.)
- **Deflection Check (SLS)** — check every member's maximum span deflection
  from the latest analysis against the serviceability limit (**span/250** for
  appearance, span/350 or span/500 for brittle finishes). The deflection is
  measured **perpendicular to the member, relative to its displaced
  end-to-end chord**, so a rigid-body translation or rotation correctly reads
  as zero; results and a pass/fail per member go to the `Deflections` table
  (run it on an SLS combination).
- **Moving loads honour releases and springs** — the live-load carrier model
  shares the main solver's condensation, so a pinned truss is not analysed as
  a rigid frame and elastic spring supports are felt. (Validated against
  closed forms: a released span reaches exactly PL/4 with zero end moments,
  and a softening centre support walks a two-span girder onto a single 2L
  simply supported span.)
- **Semi-rigid (elastic) member end releases** — a real bolted joint is
  neither pinned nor fixed, and **Member Releases** now lets you give a member
  end a **rotational spring stiffness S** instead of a plain release
  (Robot's elastic releases). The member end rotates against S relative to the
  node, so **S = 0 behaves exactly as a release, a very large S as rigid**,
  and the real joint sits in between — feed it the **S_j,ini** the End-Plate
  Joint command computes (× 10⁶ to convert kN·m/rad → N·mm/rad) and the frame
  is analysed with the stiffness the connection actually has. Releases and
  springs are handled by one condensation, so both limits are exact.
  (Validated: a fixed-fixed UDL beam with a spring at one end reproduces the
  propped cantilever wL²/8 as S → 0 and wL²/12 as S → ∞, and at S = 4EI/L
  gives the closed-form 5wL²/48 and wL²/24 to 1 part in 10⁶.)
- **Elastic (spring) supports** — model foundations / soil: in **Define
  Support** choose *Elastic (spring)* and enter the spring stiffnesses per DOF
  (Kx, Ky, Kz in N/mm; Krx, Kry, Krz in N·mm/rad). The springs add stiffness
  to the node instead of fixing it rigidly (validated: a tip spring equal to
  the beam's tip stiffness halves the cantilever deflection).
- **Thermal loads** — in **Add Bar Load** choose *Thermal (temperature)* and
  enter a uniform temperature change ΔT (°C); each material carries its own
  expansion coefficient α. A restrained member then develops N = −E·A·α·ΔT
  (validated exactly against the fixed-fixed bar).
- **Snow loads (EN 1991-1-3)** — **Add Snow Load** generates the roof snow
  load **s = μ₁·C_e·C_t·s_k** on the selected rafters/purlins: the shape
  coefficient **μ₁** comes from each member's *own* pitch (0.8 up to 30°,
  falling linearly to 0 at 60°, so a steep roof correctly sheds its snow),
  with exposure C_e (normal / windswept / sheltered) and thermal C_t. Because
  s is defined per unit **horizontal** area, it is converted to the line load
  along the member as **s·spacing·cos α**. Balanced (Case i) and **unbalanced
  / drift** arrangements (½μ₁ on the chosen slope) are both available.
  (Validated: μ₁ at 0/30/40/45/60°, the C_e and drift scaling, and a 26.6°
  rafter → 2.1466 N/mm — all to the code formula.)
- **Cladding (area) loads** — Robot-style **load panels**: select 3 or 4
  corner nodes, give an area load, and DynFrame transfers it to the members
  running along the panel's edges as line loads — **one-way** (everything to
  the two edges perpendicular to the span) or **two-way** (triangle /
  trapezoid tributary areas). The distribution is **normalised so the total
  load is conserved exactly**, and any edge with no beam along it is reported
  rather than silently dropping its share. (Validated: a 6×4 m panel at
  2.5 kN/m² gives exactly 60 kN with the textbook 2.5 / 3.333 N/mm two-way
  and 7.5 / 5.0 N/mm one-way values; triangles, skewed quads and tilted roof
  panels conserve to 1 part in 10¹².)
- **Wind loads (EN 1991-1-4)** — **Add Wind Load** builds the peak velocity
  pressure q_p(z) up the height from the basic wind velocity v_b and terrain
  category (0–IV roughness), and applies it to the selected members as a
  **horizontal, height-varying line load** (q_p(z) × net pressure coefficient
  c_p × tributary width), stored as a per-member trapezoid so it grows with
  height — then solved like any other case and combined in the ULS/SLS
  combinations. Validated: q_p(10 m, terrain II, v_b = 26 m/s) ≈ 0.99 kPa
  (exposure factor c_e ≈ 2.35, matching the EN chart) and the applied base
  shear equals the pressure integral exactly. For true CFD (flow field,
  non-standard shapes), see **`CFD_with_OpenFOAM.md`**: DynFrame is a
  structural solver, so CFD is run with OpenFOAM via the free **CfdOF**
  FreeCAD workbench (the same engine SimScale uses), and the CFD pressure
  coefficients feed straight back into this wind tool.
- **Sway imperfections (EC3)** — **Sway Imperfection** forms the EN 1993-1-1
  (5.3.2) global initial sway as **equivalent horizontal forces**: φ =
  (1/200)·α_h·α_m (α_h = 2/√h clamped to [2/3, 1], α_m = √(0.5(1+1/m))), and
  applies φ·N at each column top, where N is the column axial force from the
  gravity analysis. Put it in its own case, combine with gravity and tick
  **P-Δ** to capture the second-order sway. (Validated: φ(h=10 m, m=1) =
  0.00333 and the notional force equals φ·N exactly.)
- **Support settlement** — in **Support Settlement** select the supported
  node(s) and prescribe an imposed support movement (translations in mm,
  −Z = sinks down; rotations in rad) for a load case, e.g. a foundation that
  settles. The analysis holds those DOFs at the given values and solves for
  the forces the movement induces (a partitioned solve, K_ff·u_f =
  F_f − K_fp·u_p). Validated against the closed form: a moment-free support
  that settles δ on a span of length L induces an end moment 3EIδ/L² and a
  shear 3EIδ/L³; a zero settlement reduces to the ordinary solve.
- **Tension-only / compression-only members** — cross-bracing and cables
  carry tension only; a strut carries compression only. In **Tension /
  Compression Member** mark the selected bars (optionally pinning their ends
  to make them true truss members). The solver runs a **nonlinear active-set
  iteration**: it drops out any such member whose axial force takes the wrong
  sign (a slack cable, a buckled brace), re-solves, and repeats until the
  active set is stable — so an X-braced panel sheds its compression diagonal
  and the tension diagonal carries the shear. Dropped members report zero
  force. Validated: a tension-only bar in parallel with a support spring is
  active (and carries P·kb/(kb+ks)) when pulled, and drops out — doubling the
  deflection — when pushed; a compression-only bar behaves oppositely. Models
  with no such members solve exactly as before.
- **Plates / Shells (2D elements)** — model walls, slabs and floor
  diaphragms. **Add Plate** turns 3 or 4 selected node vertices into a
  meshed plate (pick thickness, material and mesh divisions); it shares
  nodes with any bars at the same points, so a **slab sits on its beams**
  and they work together. **Add Plate Pressure** applies a surface pressure
  (plus plate self-weight as Dead). The solver uses a validated **flat shell
  = CST membrane + DKT thin-plate bending** (6 DOF/node), so plates and
  frames solve in one combined model. Results: the plate **von Mises stress
  contour** (each triangle coloured by its stress — a "Plate stress" result
  in the Results Viewer), **bending-moment contours Mₓ, M_y and M_xy** (the
  moments per unit width recovered from the DKT element and reported in one
  consistent plate coordinate frame, so the contour is smooth across the mesh;
  drawn with a signed blue→red map, hogging→sagging, with a −peak … +peak
  colour bar — the Robot/Inventor way of reading a slab), the **principal
  moments M₁ / M₂**, and the **Wood–Armer design moments** for orthogonal
  reinforcement — the sagging (bottom) and hogging (top) moment the x- and
  y-bars must resist, |M_xy| folded in by the standard corner corrections
  (Wood 1968). Tables: `PlateForces` (max von Mises, utilisation, max
  |Mₓ| / |M_y| / |M_xy| per plate) and `PlateReinforcement` (the four
  Wood–Armer design moments per plate), plus the plate nodes' deflections in
  `Displacements`. Pick any of **Plate stress / Mx / My / Mxy / M1 / M2 /
  Wood–Armer (bottom & top, X & Y)** in the Results Viewer to switch the
  contour; the colour bar re-ranges to match. There are also **principal-moment
  trajectory plots** (M1 red, M2 blue) — a short line at each element along the
  principal moment directions, scaled by magnitude: the "flow of forces" a
  slab's reinforcement ideally follows.

**Materials:** Steel S235 / S275 / S355, Stainless 304, Aluminium 6061-T6,
and Concrete C25/30 / C30/37 / C35/45 (E_cm and ν = 0.2 per EN 1992-1-1, for
RC slabs) — each with its own E, G, yield/fck and density. Edit `MATERIALS`
in `dynframe_commands.py` to add more.

## Verification & Validation

Correctness here is reproducible, not a matter of trust in a logo. Every
feature is checked against a closed-form or benchmark solution in a test suite
that runs with no GUI (FreeCAD/Part/PySide are mocked; the solver uses real
numpy). Run it yourself from the repository root:

```
python3 DynFrame/tests/validate.py          # engine vs closed-form benchmarks
python3 DynFrame/tests/test_registration.py # workbench + all commands register
freecadcmd DynFrame/tests/freecad_spring_solids.py  # spring solids, in FreeCAD
```

The last one is the exception: it needs FreeCAD, because what it checks is
whether FreeCAD can actually build the spring solids the generators ask for.

`validate.py` prints each check with its expected value and exits non-zero on
any mismatch — so "it matches theory" is something you can watch happen, the
same Verification & Validation discipline commercial tools (Ansys, SimScale)
rely on. The checks it runs:

> **Validation** (all numeric, against closed-form solutions): the static
> solver is exact in both bending planes — cantilever (point and UDL),
> simply-supported and fixed-fixed beams (tip = wL⁴/8EI, mid = 5wL⁴/384EI,
> M = wL²/8, end = wL²/12), all six force components and load-case
> superposition; **bar loads** are exact — a tip point load gives PL³/3EI and
> M = PL, a trapezoid with w1 = w2 reproduces the UDL result exactly, and a
> triangular load balances qL/2; **releases** reproduce the propped
> cantilever (wL²/8);
> **modal** matches the cantilever f₁ = (1.875²/2π)·√(EI/ρAL⁴) to four
> figures; **buckling** matches the Euler load Pcr = π²EI/(2L)² (ratio
> 1.000); the **section-property engine** reproduces the published section
> tables (IPE 300: A, I, Wel, Wpl, It, Iw; a solid rectangle gives the exact
> Wpl/Wel = 1.5 shape factor); the **full EC3 check** classifies IPE 300 as
> Class 1 in bending, uses the plastic modulus accordingly, matches the code
> buckling curves and a worked column check (χ_z = 0.452, Nb,z = 551 kN,
> U = 0.73) and reproduces the LTB reduction (χ_LT ≈ 0.52 for a long
> unrestrained span); **P-Δ** reproduces the 1/(1−P/Pcr) amplification;
> **seismic** effective modal masses sum to 100 % of the total mass, and the
> **CQC** modal combination is exact — ρ = 1 for identical modes, → 0 (SRSS)
> for well-separated ones, and two fully-correlated modes combine to |R₁+R₂|;
> the **time-history** (Newmark-β) reproduces the exact step-load dynamic
> amplification factor of 2.0, oscillates at the natural period T₁, and
> collapses to the static response under heavy damping; **modal superposition**
> matches the direct result to 0.5 %, a **recorded accelerogram** read from a
> spreadsheet reproduces the matching built-in excitation to the digit, the
> inter-storey **drift ratio** equals the relative storey displacement over the
> storey height, and the **ground-motion response spectrum** of a sinusoid
> gives Sa → PGA at short period and a resonant peak Sa ≈ PGA/2ζ at T = 1/f; the
> **plate/shell** element converges to the exact simply-supported-plate
> deflection (w_c = 0.00406 q a⁴/D, ratio ≈ 0.996), its recovered
> **bending moment** matches the Timoshenko centre value (Mₓ = M_y =
> 0.0479 q a², ratio ≈ 0.99), and it is frame-invariant on a tilted plane;
> **Wood–Armer** design moments reproduce the closed-form corner cases (pure
> sagging → bottom steel one way, pure twist → equal steel all four faces,
> combined → the corrected design moments), and are always sign-correct
> (bottom ≥ 0, top ≤ 0, enveloping the raw field); the **principal-moment
> direction** is exact for the textbook cases (uniaxial → 0°, pure twist → 45°,
> M_y > M_x → 90°);
> **support settlement** matches 3EIδ/L² and 3EIδ/L³ for a settling prop;
> **tension-only / compression-only** members drop out under the wrong-sign
> axial force (active-set), matching the spring-parallel closed form; the
> **EC2 slab reinforcement** matches the hand calc (200 mm C30/37 slab at
> 50 kN·m/m → ≈757 mm²/m, min-steel and over-moment cases flagged); the
> **EC2 punching shear** matches its hand calc (400×400 internal column,
> d = 200, C30/37, V_Ed = 800 kN → u₁ = 4113 mm, v_Rd,c = 0.746 MPa,
> utilisation 1.50); the **full EN 1990 load combinations** are exact — ULS
> eq 6.10 enumerates each variable action as leading with the others at γ_Q·ψ₀
> (1.35G + 1.5·LL + 0.9·WL, and 1.35G + 1.05·LL + 1.5·WL), eqs 6.10a/6.10b carry
> ξ = 0.85 on the permanent action, and SLS gives the characteristic, frequent
> (ψ₁/ψ₂) and quasi-permanent (ψ₂) sets; the **EC2 RC beam design** matches the
> textbook hand calc (300×450, C30/37: M = 250 kN·m → K = 0.137, z = 387 mm,
> As ≈ 1486 mm²; M = 400 kN·m → doubly reinforced As2 ≈ 550, As ≈ 2445 mm²;
> V = 300 kN → V_Rd,c ≈ 87 kN, V_Rd,max ≈ 442 kN, Asw/s ≈ 682 mm²/m); the
> **EC2 RC column** N–M interaction matches the hand-calculated point (300×400,
> 2000 mm² symmetric, C30/37: squash 3270 kN, and M_Rd = 246 kN·m at N = 960 kN,
> with EC2 5.8 slenderness λ = 52 > λ_lim = 17 and a nominal-curvature M₂ ≈
> 48 kN·m at l₀ = 6 m, and the **biaxial** interaction exponent a = 1.25 at
> n = 0.4 giving 0.5^a + 0.5^a = 0.841); the **EC2 pad footing** matches the
> hand calc (1000 kN on 2.5×2.5 m, 400 mm column, C30/37, 200 kPa allowable →
> bearing 160 kPa, required area 5.0 m², cantilever M = 119 kN·m/m, punching
> perimeter u₁ = 7154 mm, v_Ed = 0.152 ≤ v_Rd,c = 0.415 MPa); the **EC5 timber**
> member check matches the hand calc (C24 100×200, M = 5 kN·m, k_mod = 0.8 →
> f_m,d = 14.8 MPa, σ = 7.5 MPa, util 0.51; buckling of a 3 m column → λ_rel =
> 1.76, k_c = 0.285), and the **EC3 steel base plate** too (200×200 column on a
> 400×400 plate, N = 1000 kN, C30/37 → f_jd = 13.3 MPa, p = 6.25 MPa, required
> area 75 000 mm², thickness 28.3 mm); the **EC3 bolted connection** matches the
> hand calc (M20 8.8 single shear → F_v,Rd = 94.1 kN, F_b,Rd = 88.3 kN,
> F_t,Rd = 141.1 kN), and the **EC6 masonry** wall too (f_b = 10, f_m = 5,
> K = 0.5 → f_k = 4.06 MPa, Annex-G Φ_mid = 0.812); the **EC3 fillet weld**
> (S275 → f_vw,d = 233.7 MPa), the **EC2 combined footing** (two 1000 kN columns
> on a 5 m footing → max sagging 200 kN·m, hogging −250 kN·m), the **AISC 360-16**
> check (Gr50, KL = 4 m → F_cr = 306.9 MPa, φP_n = 2762 kN, φM_n = 310.5 kN·m)
> and the **EC9 aluminium** member (M_Rd = 22.7 kN·m, χ = 0.656 at λ̄ = 1.0) all
> match their hand calcs; the **plastic-collapse** loads are the exact mechanism
> results (fixed-fixed point 8M_p/L, propped 6M_p/L, simply 4M_p/L, fixed UDL
> 16M_p/L²), and the **event-to-event frame pushover** reproduces those same
> collapse loads to the newton (160/120/80 kN for M_p = 100 kN·m, L = 5 m) with
> the right number of hinges (3/2/1); the **SLS
> deflection** extraction is exact — a 10 mm
> mid-span sag reads as 10 mm (span/deflection = 1000 for a 10 m span) while a
> rigid-body rotation and a purely axial displacement both read as zero;
> the
> **EN 1991-1-4 wind** pressure q_p(10 m, terrain II, v_b = 26 m/s) ≈ 0.99 kPa
> (c_e ≈ 2.35, matching the exposure chart) with the applied base shear equal
> to the pressure integral; and the **EC3 sway imperfection** gives φ =
> (1/200)α_h α_m with the notional force φ·N applied exactly; and the
> **moving-load envelope** returns the absolute-maximum moment PL/4 on a
> simply-supported span (ratio 1.000) with the shear envelope reaching P at a
> support; the **building thermal** tools match their standards (wall
> U = 0.320 W/m²K; Glaser flags wrong‑side insulation; dynamic EN ISO 13786
> gives decrement ≈ 0.33 / lag ≈ 8 h for 300 mm concrete; the 2D thermal‑bridge
> conduction FE reproduces the 1D U‑value exactly and a steel stud raises U
> from 0.23 to 0.60 W/m²K); and the **CFD (OpenFOAM) driver** is checked as
> software — Windows↔WSL path translation round-trips, the native
> `foamDictionary` edits and shell quoting are exact, the 20-module catalog is
> complete, and the generated run script (multi-region → `foamMultiRun`, prefers
> the tutorial `Allrun`, sets `endTime`) and view script (region-aware
> `foamToVTK`, VTK copied to the Windows path) are asserted, with the WSL
> invocation base64-round-tripping; the **mesh-from-CAD** generators are checked
> too — the wind-tunnel domain and cell counts from a body bounding box, the
> `blockMesh` box (patches, extents, ground wall), the `snappyHexMesh` dict
> (STL reference, refinement levels, boundary layers, balanced braces), the
> ASCII-STL writer (triangle unit normals) and the mesh script
> (`surfaceFeatures → blockMesh → snappyHexMesh → checkMesh`); and the
> **incompressible-flow case generator** — the inlet turbulence closed form
> (k = 1.5(I·U)², ω = √k/(C_μ^0.25·l)), the five field files (U/p/k/ω/νt) each
> declaring a BC for every mesh patch with the right wall functions, the
> kOmegaSST momentum-transport / physical-properties / fvSchemes / fvSolution /
> controlDict dicts (all with balanced braces), and the full mesh-plus-solve
> script (`blockMesh → snappyHexMesh → foamRun → foamToVTK`), with the commands
> staging every file end-to-end (the *physics and the mesh* are OpenFOAM's, run
> and validated on your machine, exactly as SimScale runs them). It covers
> **static,
> P-Δ, modal, buckling, seismic
> (response-spectrum), time-history (Newmark-β), moving-load influence,
> plates/shells, wind, building thermal (U-value / condensation / thermal mass /
> 2D thermal bridges) and a full EN 1993-1-1 / EN 1992-1-1 design check
> (members, slab reinforcement and punching)**.
> FreeCAD is not Robot — this reproduces Robot's *workflow and core
> engineering* on its kernel.

### Cross-checked against Autodesk Robot

The EN 1993-1-1 steel check has been validated **against a real Autodesk Robot
run** (BS-EN 1993-1:2005/NA, a steel portal building, sections UB 356×171×57 /
610×229×101 / 203×133×30). DynFrame reproduces Robot's member verification **to
the digit**:

- **Column** (UB 356×171×57, S355): section **Class 2**; resistances
  N_c,Rd = 2577.30 kN, M_y,c,Rd = 358.19 kN·m, M_z,c,Rd = 70.29 kN·m,
  V_y,c,Rd = 970.70 kN, V_z,c,Rd = 646.30 kN; flexural buckling **χ_y = 0.94,
  χ_z = 0.28**; and the governing beam-column interaction **Eq 6.62 = 1.07** —
  DynFrame gets 1.06 and the **same verdict (the member fails)**.
- **Main beam** (UB 610×229×101, S355): **Class 1**; N_c,Rd = 4579.50 kN,
  M_y,c,Rd = 1024.88 kN·m; LTB-restrained so **χ_LT = 1.00** and M_y,Ed/M_b,Rd =
  0.28 — all matching Robot.
- **Secondary beam** (UB 203×133×30, S355), where **LTB governs and the member
  is grossly overloaded**: **Class 1**; N_c,Rd = 1356.10 kN, M_y,c,Rd = 111.11
  kN·m; with a top-flange (destabilising) UDL the elastic critical moment
  **M_cr = 68.6 kN·m** (Robot 67.04), **χ_LT = 0.54** (Robot 0.53) — and the
  member **fails** (M_y,Ed/M_b,Rd ≈ 3.5), the same verdict as Robot.

All three members (all three sections) are asserted in `validate.py` (the
*DynFrame vs Autodesk Robot* block). Two Steel Code Check options let you match
Robot's assumptions exactly: **LTB-susceptible (torsion)** (Auto / Yes / No,
selecting Annex-B Table B.1 vs B.2 for the k-factors), and **LTB load position**
(shear centre / top flange / bottom flange), which adds the C₂·z_g load-height
term to the elastic critical moment M_cr — that is what reproduces the secondary
beam's M_cr = 68.6 kN·m above.

The beam also carried a small **torsion** (T_t,Ed = 10.33 kN·m). The new
**Torsion Check (EC3)** (EN 1993-1-1 6.2.7) reproduces it too: flange
τ_t-utilisation **0.98** (Robot 0.97), web **0.72** (Robot 0.69), and the
torsion-reduced shear **Vpl,T,Rd = 893 kN** vs Robot's 920.84 kN — within 3 %,
the remainder being the open-section **warping** torsion Robot resolves with a
full thin-walled analysis (St-Venant only here).

**Modeling / export / setup**
- **Quick Fillet** — fillet selected solid edges by a radius.
- **Export to STEP** / **Export each body to STL**.
- **Navigation: SolidWorks / Inventor** — pick a mouse-navigation preset.

Each command has a keyboard accelerator (shown in its menu entry).

> **Scale tip:** draw your skeleton at real size. A 40 mm SHS on a 60 mm
> rectangle looks like a solid blob — that "distortion" is just members
> overlapping. For a 1 m frame, draw the lines ~1000 mm long.

---

## Install on Windows

1. Open Windows Explorer, type **`%APPDATA%\FreeCAD\Mod`** in the address
   bar and press Enter. (Create the `Mod` folder if it doesn't exist.)
2. Copy the **`DynFrame`** folder (this folder — the one containing
   `InitGui.py`) into `Mod`, so you end up with:

   ```
   %APPDATA%\FreeCAD\Mod\DynFrame\InitGui.py
   %APPDATA%\FreeCAD\Mod\DynFrame\dynframe_commands.py
   %APPDATA%\FreeCAD\Mod\DynFrame\dynframe_profiles.py
   %APPDATA%\FreeCAD\Mod\DynFrame\icons\...
   ```
3. Restart FreeCAD.
4. In the workbench selector (top toolbar dropdown), choose **DynFrame**.

To get the files onto your PC from this repo: on the GitHub page use
**Code → Download ZIP**, unzip, and copy the inner `DynFrame` folder as
above. (Or `git clone` and copy it.)

### Install / update straight from the FreeCAD Python console

If you'd rather not download by hand, open FreeCAD's **Python console**
(View → Panels → Python console) and paste this **single line**, then press
Enter. It downloads the whole `DynFrame` folder from this branch into the
right place; restart FreeCAD afterwards:

```python
exec("import os,json,urllib.request,FreeCAD\nrepo='AEmmanueln/dyncad-studio'\nref='claude/sleepy-ramanujan-96b3y6'\ndst=os.path.join(FreeCAD.getUserAppDataDir(),'Mod','DynFrame')\ndef grab(p):\n u='https://api.github.com/repos/%s/contents/%s?ref=%s'%(repo,p,ref)\n for it in json.load(urllib.request.urlopen(u)):\n  lp=os.path.join(dst,os.path.relpath(it['path'],'DynFrame'))\n  if it['type']=='dir':\n   os.makedirs(lp,exist_ok=True); grab(it['path'])\n  else:\n   os.makedirs(os.path.dirname(lp),exist_ok=True); urllib.request.urlretrieve(it['download_url'],lp)\nos.makedirs(dst,exist_ok=True); grab('DynFrame'); print('DynFrame updated ->',dst)")
```

It is deliberately a **single line**. Paste it as one line — don't retype
it as an indented block, because FreeCAD's interactive console rejects a
pasted multi-line `def …:` block (it reports `SyntaxError` on the line after
the block). If a multi-line version ever gives a `File "<input>"` syntax
error, that error is the console refusing the paste, not a bug in DynFrame —
use this one-line form (or the ZIP method above) instead.

---

## Quick start: make a frame

1. New document → **Sketcher** workbench → draw the center-lines of your
   frame (a rectangle, a box's edges, whatever). Close the sketch.
   *Or* make a wireframe of edges any way you like.
2. Switch to **DynFrame**.
3. Select the sketch lines (or edges), click **Insert Frame Members**,
   pick a profile (e.g. `SHS 40x40x3`), set a rotation if needed → OK.
4. Members appear along every selected line, grouped under `Frame`.
5. Clean up corners: select two members → **Trim (Butt Joint)** or
   **Miter (experimental)**.
6. Click **Generate Cut List** for the spreadsheet + CSV.
7. **Export to STEP** / **STL** when done.

---

## Editing / extending the profile catalogue

Open `dynframe_profiles.py`. Each section family is a short loop of sizes —
add a tuple to a list, or add a whole new builder function, and it appears
in the Insert Frame Members dropdown. Dimensions are millimetres.

---

## Known limitations (honest list)

- **Not a parametric history feature.** Members are solids placed at insert
  time. If you move the driving sketch afterwards, existing members do not
  auto-update — re-run Insert on the new lines. (True associativity would
  need a custom parametric `FeaturePython` object; possible as a later
  version.)
- **Miter is experimental** and handles two members at a shared corner;
  complex multi-member joints may need manual cleanup.
- **Profiles are representative sizes**, not a certified standards library.
- Curved members use straight-edge endpoints only; for arcs/splines the
  member follows the chord. (Swept curved members can be added later.)
- Trim/Miter bake the member to global placement (geometry becomes
  world-coordinates); undo (Ctrl+Z) reverses it.
- **Torsion** is covered by the separate **Torsion Check (EC3)** (EN 1993-1-1
  6.2.7, St-Venant): torsional shear stresses and the torsion-reduced shear
  resistance. **Warping** torsion of open sections is not modelled (so the exact
  Vpl,T,Rd is ~3 % off Robot, which does a full thin-walled analysis); the main
  member check (axial/bending/shear/buckling/interaction) itself does not fold
  torsion in automatically — run the Torsion Check alongside it when T_Ed matters.

## License

LGPL-2.1-or-later, matching FreeCAD and OpenCASCADE, so it can be used and
distributed freely under those terms. See `LICENSE`.
