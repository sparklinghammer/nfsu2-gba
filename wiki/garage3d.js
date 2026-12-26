/* The garage viewer of the "Models and textures" page: the room, the camera and the 18 cars of Need for Speed
   Underground 2 (GBA), with every look the garage sells. No library and no network: the data are scripts written by
   scripts/export_garage_viewer.py, whose docstring describes them. Nothing of the game is in this file.

   Two looks share the state, the atlas and the palette:
   - console: the game's own way. The page of 240 x 160 palette indices is drawn here with the renderer's whole
     numbers (scripts/sector_pixels_model.py for the floor, entity_pixels_model.py for the models), so that its bytes
     are the game's, and enlarged by whole pixels. It needs no graphics card;
   - sharp: the same models, order and camera drawn by the graphics card at the canvas's resolution.

   Units are the game's: 80 a metre, x to the car's right, y down, z to its nose; a turn is 0x4000. */
(() => {
"use strict";

const PAGE_WIDTH = 240, PAGE_HEIGHT = 160, ATLAS_WIDTH = 256, ATLAS_HEIGHT = 200;
const CAR = [-34 / 256, 0, -12340 / 256];       // the car's exact place; scene.car is this, floored
const REFRESH_MS = 1000 / 59.7275;
const NEAR = 16, FAR = 2000;                    // the sharp look's; the nearest car is some 30 units from the eye
const FORMAT = 2;                               // of the data files
const PALETTE_ONLY = new Set(["paint", "tint"]);
const COMMAND = "python -I scripts/export_garage_viewer.py --rom ROM.gba";

const TEXTS = {
  en: {
    stage: "3D view of the garage", loading: "Loading the garage…",
    missing: "The garage's data are not here. They come from the cartridge and are never published. " +
      "From the project's root, with your own dump, run:",
    damaged: "A file of the garage's data is damaged or was made by another version of the script. " +
      "From the project's root, with your own dump, make them again:",
    noGl: "This browser gives no WebGL 2: only the console's rendering can be shown.",
    noInflate: "This browser is too old for the 3D garage (no DecompressionStream).",
    broken: "The garage could not be started: ", lost: "The graphics card was lost; the garage will come back.",
    previousCar: "Previous car", nextCar: "Next car", car: "Car", livery: "livery",
    kinds: { paint: "Paint", vinyl: "Vinyl", front_bumper: "Front bumper", rear_bumper: "Rear bumper",
      side_skirt: "Side skirt", spoiler: "Spoiler", hood_scoop: "Hood scoop", roof_scoop: "Roof scoop",
      tint: "Window tint", rim: "Rims", neon: "Neon" },
    menus: { aerodynamics: "Aerodynamics", accessories: "Accessories" },
    looks: "What to change", controls: "View controls", notHere: "not on this car",
    none: "Stock", previous: "Previous", next: "Next", choices: "Choices",
    ofCars: (n, all) => `Car ${n} of ${all}`, open: "available from the start",
    wins: n => `opens at ${n} career wins`, miles: n => `opens past ${n} miles driven`,
    fixedLivery: "This NFS car keeps its livery: the game's garage changes nothing on it.",
    noKit: "This NFS car keeps its body: the game gives it no bumpers and no side skirts.",
    stock: "Stock car", random: "Random look", pause: "Pause", turn: "Turn", nearer: "Nearer", farther: "Farther",
    higher: "Raise the camera", lower: "Lower the camera", camera: "Game camera", sharp: "Sharp", console: "Console",
    style: "Rendering", captions: "Game texts",
    save: "PNG", saveTitle: "Save the picture", full: "Full screen", small: "Leave full screen",
    help: "Drag to turn. Click the view first, then: wheel or + and − to zoom, arrows to turn and to raise the " +
      "camera, Q and E for the previous and next choice, C for the next car (Shift+C: previous), R random, " +
      "P pause, G game camera, T the game's texts, F full screen. On a touch screen, pinch to zoom.",
  },
  fr: {
    stage: "Vue 3D du garage", loading: "Chargement du garage…",
    missing: "Les données du garage ne sont pas là. Elles viennent de la cartouche et ne sont jamais publiées. " +
      "Depuis la racine du projet, avec votre propre copie, lancez :",
    damaged: "Un fichier des données du garage est abîmé ou vient d'une autre version du script. " +
      "Depuis la racine du projet, avec votre propre copie, refaites-les :",
    noGl: "Ce navigateur n'offre pas WebGL 2 : seul le rendu de la console peut être montré.",
    noInflate: "Ce navigateur est trop ancien pour le garage en 3D (pas de DecompressionStream).",
    broken: "Le garage n'a pas pu démarrer : ", lost: "La carte graphique a été perdue ; le garage va revenir.",
    previousCar: "Voiture précédente", nextCar: "Voiture suivante", car: "Voiture", livery: "livrée",
    kinds: { paint: "Peinture", vinyl: "Vinyle", front_bumper: "Pare-chocs avant", rear_bumper: "Pare-chocs arrière",
      side_skirt: "Bas de caisse", spoiler: "Spoiler", hood_scoop: "Prise d'air capot", roof_scoop: "Prise d'air toit",
      tint: "Teinte des vitres", rim: "Jantes", neon: "Néon" },
    menus: { aerodynamics: "Aérodynamique", accessories: "Accessoires" },
    looks: "Ce que l'on change", controls: "Commandes de la vue", notHere: "pas sur cette voiture",
    none: "D'origine", previous: "Précédent", next: "Suivant", choices: "Choix",
    ofCars: (n, all) => `Voiture ${n} sur ${all}`, open: "disponible dès le début",
    wins: n => `s'ouvre à ${n} victoires en carrière`, miles: n => `s'ouvre après ${n} miles parcourus`,
    fixedLivery: "Cette voiture NFS garde sa livrée : le garage du jeu ne lui change rien.",
    noKit: "Cette voiture NFS garde sa caisse : le jeu ne lui donne ni pare-chocs ni bas de caisse.",
    stock: "D'origine", random: "Au hasard", pause: "Pause", turn: "Tourner", nearer: "Plus près",
    farther: "Plus loin", higher: "Monter la caméra", lower: "Baisser la caméra", camera: "Caméra du jeu",
    sharp: "Net", console: "Console", style: "Rendu", captions: "Textes du jeu",
    save: "PNG", saveTitle: "Enregistrer l'image",
    full: "Plein écran", small: "Quitter le plein écran",
    help: "Glissez pour tourner. Cliquez d'abord la vue, puis : molette ou + et − pour zoomer, flèches pour " +
      "tourner et lever la caméra, Q (ou A) et E pour le choix précédent et suivant, C pour la voiture " +
      "suivante (Maj+C : précédente), R au hasard, P pause, G caméra du jeu, T textes du jeu, F plein " +
      "écran. Sur un écran tactile, pincez pour zoomer.",
  },
};

// --- The data ---------------------------------------------------------------------------

const waiting = new Map();                      // by file name, who gets its record
const files = new Map();                        // by file name, the promise of the unpacked file

async function inflate(text) {
  const bytes = Uint8Array.from(atob(text), letter => letter.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"));
  return new Response(stream).arrayBuffer();
}

const damaged = name => Object.assign(new Error(`${name}.js`), { damaged: true });

/** A data file, asked for once: its record, with its unpacked block in `block`. */
function load(folder, name) {
  if (!files.has(name)) {
    const received = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      waiting.set(name, resolve);
      script.onerror = () => reject(Object.assign(new Error(`${name}.js`), { missing: true }));
      script.onload = () => { script.remove(); reject(damaged(name)); };        // nothing, once the record is there
      script.src = `${folder}${name}.js`;
      document.head.append(script);
    });
    const file = received.then(async record => {
      const block = record.format === FORMAT && await inflate(record.data).catch(() => null);
      if (block?.byteLength !== record.bytes) throw damaged(name);
      delete record.data;
      return Object.assign(record, { block });
    });
    file.catch(() => files.delete(name));       // a later try starts again
    files.set(name, file);
  }
  return files.get(name);
}

const ARRAYS = { u8: Uint8Array, i8: Int8Array, u16: Uint16Array, i16: Int16Array };
const arrayOf = (file, pointer) => new ARRAYS[pointer.type](file.block, pointer.at, pointer.count);

function pictureOf(file, [at, width, height, key]) {
  return { texels: new Uint8Array(file.block, at, width * height), width, height, key };
}

/** A model's polygons: at each corner x, y, z and u, v, 32,768 for the atlas's whole width or height. */
function modelOf(file, pointers) {
  const points = arrayOf(file, pointers.points), places = arrayOf(file, pointers.places);
  const corners = arrayOf(file, pointers.corners), polygons = [];
  let at = 0;
  for (const size of arrayOf(file, pointers.sizes)) {
    const polygon = [];
    for (let k = 0; k < size; k++, at += 2) {
      const point = 3 * corners[at], place = 2 * corners[at + 1];
      polygon.push([points[point], points[point + 1], points[point + 2], places[place], places[place + 1]]);
    }
    polygons.push(polygon);
  }
  return polygons;
}

// --- The car's atlas and the palette -----------------------------------------------------

const wornPicture = (common, car, number) =>
  car.pictures[number] ? pictureOf(car, car.pictures[number]) : pictureOf(common, common.pictures[number]);

function paste(atlas, common, car, list, rule) {
  for (const [x, y, number] of list) {
    const { texels, width, height, key } = wornPicture(common, car, number);
    for (let row = 0, k = 0; row < height; row++) {
      for (let column = 0; column < width; column++, k++) {
        const at = (y + row) * ATLAS_WIDTH + x + column;      // past the right edge: on in the next row, as in the game
        if (texels[k] === key || at >= atlas.length) continue;
        const under = atlas[at], inside = under >= rule.low && under <= rule.high;
        if (rule.when === "always" || (rule.when === "inside" ? inside : under !== 0 && !inside)) {
          atlas[at] = texels[k] + rule.add;
        }
      }
    }
  }
}

const based = (value, bases) => value < 16 ? value + bases[0] : value < 32 ? value + bases[1] : value;

/** The car's atlas dressed with a look, byte for byte the one the game makes. */
function dress(common, car, look) {
  const atlas = pictureOf(car, car.atlas).texels.slice();
  const pasteParts = afterBases => {
    for (const rule of common.paste) {
      const levels = car.parts[rule.kind], level = look[rule.kind];
      if (rule.after_bases === afterBases && level && levels) {
        paste(atlas, common, car, levels[Math.min(level, levels.length) - 1], rule);
      }
    }
  };
  paste(atlas, common, car, car.livery, { when: "always", add: 0 });
  pasteParts(false);
  for (let k = 0; k < atlas.length; k++) atlas[k] = based(atlas[k], common.bases);
  pasteParts(true);
  const rim = wornPicture(common, car, common.rims[look.rim]), { first, last, add } = common.rim;
  for (const [x, y] of car.wheels) {
    for (let row = first; row <= last; row++) {
      for (let column = first; column <= last; column++) {
        const value = rim.texels[row * rim.width + column];
        if (value !== rim.key) atlas[(y + row) * ATLAS_WIDTH + x + column] = value + add;
      }
    }
  }
  return atlas;
}

function sine(angle) {
  const half = Math.trunc(16384 * Math.sin(Math.PI * (angle & 0x1FFF) / 0x2000));
  return angle & 0x2000 ? -half : half;
}

const glassLight = (glass, angle) =>
  Math.max(glass.least, Math.min(glass.most, Math.abs(sine(angle) >> glass.shift)));

const mapChannels = (colour, change) =>
  change(colour & 31) | change(colour >> 5 & 31) << 5 | change(colour >> 10 & 31) << 10;

const paintShades = (common, paint) => arrayOf(common, common.paints).slice(16 * paint + 1, 16 * paint + 16);

/** The 256 colours (BGR555) for a look; `angle` is the garage's: less the view's heading. */
function paletteOf(common, look, angle, shades = paintShades(common, look.paint)) {
  const { glass } = common, palette = arrayOf(common, common.palette).slice();
  palette.set(shades, 0xD1);
  palette.fill(0, 0x9B, 0xA0);
  if (look.neon) palette.set(arrayOf(common, common.neons).subarray(5 * look.neon - 5, 5 * look.neon), 0x9B);
  const tint = arrayOf(common, common.paints)[16 * look.tint + glass.colour];
  glass.entries.forEach((entry, k) => {
    const light = glassLight(glass, angle + 0x1000 * k);
    palette[entry] = mapChannels(tint, channel => (channel << 3) * light >> 8);
  });
  return palette;
}

function rgbaOf(palette) {
  const rgba = new Uint8Array(4 * palette.length);
  palette.forEach((colour, k) => {
    for (let c = 0; c < 3; c++) rgba[4 * k + c] = Math.floor((colour >> 5 * c & 31) * 255 / 31);
    rgba[4 * k + 3] = 255;
  });
  return rgba;
}

// --- The console's page ------------------------------------------------------------------

const { imul, floor } = Math;

/** The renderer's table: entry n is 2^24 / (n + 1), so whatever is divided by n through it is divided by n + 1. */
const BY = Int32Array.from({ length: 0x7FFF }, (_, n) => floor(2 ** 24 / (n + 1)));

const over = (value, by, shift) => floor(value * BY[by] / 2 ** shift) | 0;      // a long product
const turned = (x, z, { sin, cos }) => [imul(x, cos) - imul(z, sin) >> 14, imul(x, sin) + imul(z, cos) >> 14];

const horizonOf = (camera, height) =>
  camera.horizon - (height - camera.height) * camera.horizon_shift[0] / camera.horizon_shift[1];

/** The eye for a view {heading, distance, height, focal}. */
function eyeOf({ camera, turn }, view) {
  const angle = view.heading * 2 * Math.PI / turn, sin = Math.sin(angle), cos = Math.cos(angle);
  return {
    sin, cos, focal: view.focal, horizon: horizonOf(camera, view.height),
    x: CAR[0] - sin * view.distance, y: -view.height, z: CAR[2] - cos * view.distance + camera.pivot_ahead,
  };
}

/** The same in the game's whole numbers, the sine and the cosine in 16384ths. The eye's place is summed in 256ths of
    a unit with them: from the exact sines it would now and then fall in the next unit. */
function wholeEyeOf(scene, view) {
  const eye = eyeOf(scene, view), sin = sine(view.heading), cos = sine(view.heading + scene.turn / 4);
  const away = -Math.round(256 * view.distance), place = (from, by) => 256 * from + (imul(by, away) >> 14) >> 8;
  for (const name of ["focal", "horizon", "y"]) eye[name] = floor(eye[name]);
  return Object.assign(eye, { sin, cos, x: place(CAR[0], sin), z: place(CAR[2] + scene.camera.pivot_ahead, cos) });
}

/** The room's floor, sector by sector: cut at the near depth, projected, then cut to the window's sides. */
function drawFloor(page, common, eye) {
  const { scene } = common, { near, centre } = scene.camera, [left, top, , bottom] = scene.window;
  const [, width] = common.floor.lit, bits = Math.log2(width), { texels } = pictureOf(common, common.floor.lit);
  for (const sector of common.room) {
    const seen = sector.map(([x, z, u, v]) => [...turned(x - eye.x, z - eye.z, eye), u, v]), polygon = [];
    seen.forEach((start, k) => {
      let end = seen[(k + 1) % seen.length];
      if (start[1] < near && end[1] < near) return;
      const cut = start[1] < near || end[1] < near;
      const part = BY[Math.abs(end[1] - start[1])] * (near - Math.min(start[1], end[1])) % 2 ** 32;
      const moved = (value, to, way) => value + way * floor((to - value) * way * part / 2 ** 24) | 0;
      const ends = [];
      if (start[1] < near) ends.push(start.map((value, n) => n === 1 ? near : moved(value, end[n], 1)));
      else if (cut) end = end.map((value, n) => n === 1 ? near : moved(value, start[n], -1));
      for (const [across, depth, u, v] of [...ends, end]) {
        const scale = imul(BY[depth], eye.focal) >> 7;
        polygon.push([centre + (imul(across >> 1, scale) >> 16),
          eye.horizon + (imul(-eye.y >> 1, scale) >> 16), BY[depth],
          over(u << bits >> 7, depth, 8), over(v << bits + 1 >> 7, depth, 8)]);
      }
    });
    drawFlat(page, cutSides(polygon, left, scene.car_right), top, bottom, texels, bits);
  }
}

function cutSides(polygon, left, right) {
  const kept = [], moved = (one, two, bound) => {
    const part = imul(BY[Math.abs(two[0] - one[0])], Math.abs(bound - one[0]));
    return one.map((value, n) => n ? value + floor((two[n] - value) * part / 2 ** 24) | 0 : bound);
  };
  polygon.forEach((end, k) => {
    let start = polygon[(k || polygon.length) - 1];
    if (start[0] < left && end[0] < left || start[0] > right && end[0] > right) return;
    if (start[0] < left || start[0] > right) start = moved(start, end, start[0] < left ? left : right);
    kept.push(start);
    if (end[0] < left || end[0] > right) kept.push(moved(end, start, end[0] < left ? left : right));
  });
  return kept;
}

/** A level polygon from its highest point down; its points are x, y, the depth's inverse, u and v over the depth. */
function drawFlat(page, points, top, bottom, texels, bits) {
  if (!points.length) return;
  const heights = points.map(point => point[1]), first = Math.min(...heights), last = Math.max(...heights);
  if (first === last || last <= top || first >= bottom) return;
  let edges = points.length, y = first;
  const side = (at, step) => {                    // the next edge that goes down: its values, their steps a row
    let start, end, rows;
    if (points[at][1] >= bottom) return null;
    do {
      start = points[at];
      at = (at + step + points.length) % points.length;
      if (--edges < 0) return null;
      end = points[at];
      rows = end[1] < top ? 0 : end[1] - start[1];
    } while (rows <= 0);
    const steps = [imul(end[0] - start[0], BY[rows] >> 8),
      ...[2, 3, 4].map(n => over(end[n] - start[n], rows, 24))];
    const above = Math.max(0, top - start[1]);
    y = start[1] + above;
    const values = [start[0] << 16, start[2], start[3], start[4]].map((value, n) => value + imul(steps[n], above) | 0);
    return { at, values, steps, rows: rows - above };
  };
  const from = heights.indexOf(first);
  let one = { at: from, rows: 0 }, two = { at: from, rows: 0 };
  for (; y < bottom; y++) {
    if (--one.rows <= 0 && !(one = side(one.at, -1))) return;
    if (--two.rows <= 0 && !(two = side(two.at, 1))) return;
    const start = one.values[0] >> 17, count = (two.values[0] + 0x1FFFF >> 17) - start;      // two pixels a texel
    if (count > 0) flatRow(page, y * PAGE_WIDTH + 2 * start, count, one.values, two.values, texels, bits);
    for (const edge of [one, two]) edge.values = edge.values.map((value, n) => value + edge.steps[n] | 0);
  }
}

/** A row of the floor: past 32 texels, its place is worked out again every 16. */
function flatRow(page, to, count, [, inverse, u, v], [, lastInverse, lastU, lastV], texels, bits) {
  const scale = BY[count] >> 8, long = count > 32, height = texels.length >> bits;
  const place = (value, by) => imul(value >> 8, BY[Math.max(0, by >> 4)]) >> 4;
  const change = imul(lastInverse - inverse, scale) >> 12;
  const du = imul(lastU - u >> 8, scale) >> 4, dv = imul(lastV - v >> 8, scale) >> 4;
  let atU = place(u, inverse), atV = place(v, inverse);
  while (count > 0) {
    let stepU, stepV, nextU = 0, nextV = 0;
    if (long) {
      inverse += change; u += du; v += dv;
      [nextU, nextV] = [place(u, inverse), place(v, inverse)];
      [stepU, stepV] = [nextU - atU >> 4, nextV - atV >> 4];
    } else {
      stepU = imul(place(lastU, lastInverse) - atU >> 8, scale) >> 8;
      stepV = imul(place(lastV, lastInverse) - atV >> 8, scale) >> 8;
    }
    for (const end = to + 2 * (long ? Math.min(count, 16) : count); to < end; to += 2, atU += stepU, atV += stepV) {
      page[to] = page[to + 1] = texels[(atV >> 15 & height - 1) << bits | atU >> 15 & (1 << bits) - 1];
    }
    if (!long) return;
    [atU, atV] = [nextU, nextV];
    count -= 16;
  }
}

/** Draw a model at `place` from the car's: whole polygons, in the list's order, texels straight across the page. */
function drawModel(page, scene, polygons, atlas, eye, place) {
  const [left, top, , bottom] = scene.window, right = scene.car_right, [carX, carY, carZ] = scene.car;
  const [originX, originZ] = turned(carX - eye.x, carZ - eye.z, eye), [ownX, ownZ] = turned(place[0], place[2], eye);
  const height = carY - eye.y + place[1];
  for (const polygon of polygons) {
    let corners = [];
    for (const [px, py, pz, u, v] of polygon) {
      const [x, z] = turned(px, pz, eye), depth = originZ + ownZ + z;
      if (depth < 0 || depth > 0x6000) return;
      const scale = imul(BY[depth], eye.focal) >> 8;
      corners.push([scene.camera.centre + (imul(scale, originX + ownX + x) >> 16),
        eye.horizon + (imul(scale, height + py) >> 16), u, v]);
    }
    const [[x0, y0], [x1, y1], [x2, y2]] = corners;
    if ((x2 - x0) * (y1 - y0) < (x1 - x0) * (y2 - y0)) continue;  // its back
    const across = corners.filter(([x]) => x >= left && x < right).length;
    const down = corners.filter(([, y]) => y >= top && y < bottom).length, all = corners.length;
    if (!across || !down) continue;
    if (across < all) corners = cutTo(corners, left, right, 0);
    if (down < all) corners = cutTo(corners, top, bottom, 1);
    if (corners.length) drawPolygon(page, corners, atlas);
  }
}

/** Cut a polygon to a band of the page, across (axis 0) or down (axis 1). */
function cutTo(corners, low, high, axis) {
  const outside = point => point[axis] < low || point[axis] > high;
  const moved = (one, two) => {
    const bound = one[axis] < low ? low : high;
    const part = imul(Math.abs(bound - one[axis]), BY[Math.abs(two[axis] - one[axis])] >> 8);
    return one.map((value, n) => n === axis ? bound : value + (imul(two[n] - value, part) >> 16));
  };
  return corners.flatMap((start, k) => {
    const end = corners[(k + 1) % corners.length];
    if (start[axis] < low && end[axis] < low || start[axis] > high && end[axis] > high) return [];
    const one = outside(start) ? moved(start, end) : start;
    return outside(end) ? [one, moved(end, one)] : [one];
  });
}

function drawPolygon(page, corners, atlas) {
  const count = corners.length, first = Math.min(...corners.map(corner => corner[1]));
  const from = corners.findIndex(corner => corner[1] === first);
  let edges = count;
  const side = (at, step) => {                    // the next edge that goes down: x in 65536ths, u and v in 256ths
    const start = at;
    let rows, before;
    do {
      before = at;
      at = (at + step + count) % count;
      rows = corners[at][1] - corners[start][1];
      if (--edges < 0 || rows < 0) return null;
    } while (!rows);
    const inverse = BY[rows] >> 8, [x, , u, v] = corners[before], [endX, , endU, endV] = corners[at];
    const texelU = u * ATLAS_WIDTH >> 7, texelV = v * ATLAS_HEIGHT >> 7;
    return { at, rows, x: x << 16, u: texelU, v: texelV, dx: imul(endX - x, inverse),
      du: imul((endU * ATLAS_WIDTH >> 7) - texelU, inverse) >> 16,
      dv: imul((endV * ATLAS_HEIGHT >> 7) - texelV, inverse) >> 16 };
  };
  let right = { at: from, rows: 0 }, left = { at: from, rows: 0 };
  for (let row = first; ; row++) {
    if (--right.rows <= 0 && !(right = side(right.at, -1))) return;
    if (--left.rows <= 0 && !(left = side(left.at, 1))) return;
    if (right.x > left.x) {
      const start = left.x >> 16, wide = (right.x + 0xFFFF >> 16) - start, inverse = BY[wide] >> 8;
      const du = imul(right.u - left.u, inverse) >> 16, dv = imul(right.v - left.v, inverse) >> 16;
      let { u, v } = left;
      for (let at = row * PAGE_WIDTH + start, end = at + wide; at < end; at++, u += du, v += dv) {
        page[at] = atlas[(v >> 8) * ATLAS_WIDTH + (u >> 8)];
      }
    }
    for (const edge of [right, left]) { edge.x = edge.x + edge.dx | 0; edge.u += edge.du; edge.v += edge.dv; }
  }
}

/** The models of a look in the order they are drawn: there is no depth buffer, in either rendering. From the exact
    front, the game's shortest turn comes out as 0 and the spoiler is drawn as from behind. */
function modelsInOrder(scene, view, body, spoiler, place) {
  if (!spoiler) return [[body, [0, 0, 0]]];
  const turned = view.heading % scene.turn, shortest = Math.min(turned, scene.turn - turned);
  const both = [[body, [0, 0, 0]], [spoiler, place]];
  return shortest > scene.spoiler_first_past && shortest !== scene.turn / 2 ? both.reverse() : both;
}

// --- The interface's page: the game's frame, fonts and icons ------------------------------

/** A page of indices where 0 is nothing, to be laid over the view. */
class Overlay {
  constructor(common) {
    this.common = common;
    this.page = new Uint8Array(PAGE_WIDTH * PAGE_HEIGHT);
    this.glyphs = arrayOf(common, common.interface.glyphs);
    this.fonts = {};
    for (const [name, font] of Object.entries(common.interface.fonts)) {
      this.fonts[name] = { ...font, widths: arrayOf(common, font.widths), drops: arrayOf(common, font.drops),
        cells: arrayOf(common, font.cells) };
    }
  }

  put(pointer, x, y) {
    const { texels, width, height } = pictureOf(this.common, pointer);
    for (let k = 0; k < texels.length; k++) {
      if (texels[k]) this.page[(y + Math.floor(k / width)) * PAGE_WIDTH + x + k % width] = texels[k];
    }
    return height;
  }

  advance(font, letter) {
    const glyph = this.glyphs[letter.charCodeAt(0)];
    return (glyph === undefined || glyph === 255 ? 0 : font.widths[glyph]) + font.spacing;
  }

  width(text, name = "small") {
    return [...text].reduce((sum, letter) => sum + this.advance(this.fonts[name], letter), 0);
  }

  text(text, x, y, colour = "white", name = "small") {
    const font = this.fonts[name], add = this.common.interface.colours[colour];
    for (const letter of text) {
      const glyph = this.glyphs[letter.charCodeAt(0)];
      if (glyph && glyph !== 255) {
        for (let row = 0; row < font.height; row++) {
          for (let column = 0; column < font.widths[glyph]; column++) {
            const texel = font.cells[(glyph * font.height + row) * font.width + column], across = x + column;
            if (texel && across >= 0 && across < PAGE_WIDTH) {
              this.page[(y + font.drops[glyph] + row) * PAGE_WIDTH + across] = texel + add;
            }
          }
        }
      }
      x += this.advance(font, letter);
    }
  }

  /** The garage's screen. `choice`: the name shown between the arrows, `step` its number and `fitted` the line below;
      returns where the arrows are. */
  draw({ title, counter, car, row, choice, step, fitted }) {
    const { icons, frame_top, frame_bottom } = this.common.interface;
    this.page.fill(0);
    this.put(frame_top, 0, 0);
    this.put(frame_bottom, 0, PAGE_HEIGHT - frame_bottom[2]);
    this.text(title, 20, 3, "white", "large");
    this.text(counter, 208 - this.width(counter), 5);
    this.put(icons.car, 214, 3);
    this.text(row, 230 - this.width(row), 146);
    if (car) this.text(car, 8, 28, "red");
    if (!choice) return null;
    const left = 120 - (this.width(choice) >> 1), right = left + this.width(choice);
    this.text(choice, left, 116);
    this.put(icons.fitted, left - 16, 114);
    this.text(String(step), left - 12, 116);
    if (fitted) this.text(fitted, 120 - (this.width(fitted) >> 1), 128, "red");
    this.put(icons.left, left - 30, 115);
    this.put(icons.right, right + 2, 115);
    return { left: left - 30, right: right + 2, top: 115 };
  }
}

// --- WebGL ------------------------------------------------------------------------------

const SAMPLING = `#version 300 es
precision highp float; precision highp int;
uniform sampler2D uTexels, uPalette;
uniform ivec2 uSize;
uniform bool uKeyed;                              // index 0 is nothing
out vec4 colour;
vec4 texel(ivec2 at) {
  int index = int(texelFetch(uTexels, clamp(at, ivec2(0), uSize - 1), 0).r * 255. + .5);
  return uKeyed && index == 0 ? vec4(0) : vec4(texelFetch(uPalette, ivec2(index, 0), 0).rgb, 1);
}
vec4 smoothed(vec2 at, vec2 pixel) {              // square texels, whose edges blend over one pixel of the screen
  at -= .5;
  ivec2 a = ivec2(floor(at));
  vec2 t = clamp((fract(at) - .5) / clamp(pixel, .001, 1.) + .5, 0., 1.);
  return mix(mix(texel(a), texel(a + ivec2(1, 0)), t.x), mix(texel(a + ivec2(0, 1)), texel(a + 1), t.x), t.y);
}`;

const WHOLE_VIEW = `#version 300 es
void main() { gl_Position = vec4(vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1., 0, 1); }`;

const PROGRAMS = {
  // A page of indices over the whole canvas.
  page: [WHOLE_VIEW, `${SAMPLING}
uniform vec2 uCanvas;
uniform bool uExact;
void main() {
  vec2 pixel = vec2(uSize) / uCanvas;
  vec2 at = vec2(gl_FragCoord.x, uCanvas.y - gl_FragCoord.y) * pixel;
  colour = uExact ? texel(ivec2(at)) : smoothed(at, pixel);
}`],
  // The floor, found from the pixel: no polygon is needed.
  floor: [WHOLE_VIEW, `#version 300 es
precision highp float;
uniform sampler2D uFloor;
uniform vec2 uCanvas;
uniform vec3 uEye;
uniform vec4 uView;                               // sine, cosine, focal, horizon
uniform vec2 uHalf;                               // half the floor's side, and its texture's width in units
out vec4 colour;
void main() {
  vec2 at = vec2(gl_FragCoord.x, uCanvas.y - gl_FragCoord.y) * ${PAGE_HEIGHT}. / uCanvas.y;
  float drop = max(at.y - uView.w, .05), depth = -uEye.y * uView.z / drop - 1.;
  float across = (at.x - ${PAGE_WIDTH / 2}.) * (depth + 1.) / uView.z;
  vec2 ground = uEye.xz + vec2(across * uView.y + depth * uView.x, depth * uView.y - across * uView.x);
  vec3 lit = texture(uFloor, vec2(abs(ground.x) / uHalf.y, (ground.y + uHalf.x) / (2. * uHalf.x))).rgb;
  bool outside = at.y <= uView.w || max(abs(ground.x), abs(ground.y)) > uHalf.x;
  colour = vec4(outside ? vec3(0) : lit, 1);
}`],
  // The car: the game's projection, a level view whose horizon slides (no pitch).
  car: [`#version 300 es
layout(location = 0) in vec3 aPoint;
layout(location = 1) in vec2 aPlace;
uniform vec3 uFrom;                               // the model's place from the eye
uniform vec4 uView;
centroid out vec2 place;
void main() {
  vec3 at = aPoint + uFrom;
  float across = at.x * uView.y - at.z * uView.x, w = at.x * uView.x + at.z * uView.y + 1.;
  gl_Position = vec4(across * uView.z / ${PAGE_WIDTH / 2}.,
    -(at.y * uView.z + (uView.w - ${PAGE_HEIGHT / 2}.) * w) / ${PAGE_HEIGHT / 2}.,
    (${FAR + NEAR}. * w - ${2 * FAR * NEAR}.) / ${FAR - NEAR}., w);
  place = aPlace * vec2(${ATLAS_WIDTH}, ${ATLAS_HEIGHT}) / 32768.;
}`, `${SAMPLING}
centroid in vec2 place;
void main() { colour = smoothed(place, fwidth(place)); }`],
};

class Screen {
  constructor(canvas, common) {
    this.canvas = canvas;
    this.common = common;
    this.gl = canvas.getContext("webgl2", { alpha: false, antialias: true, depth: false });
    if (!this.gl) throw Object.assign(new Error("WebGL 2"), { noGl: true });
    this.build();
  }

  /** Everything the graphics card holds; built again when it comes back from a loss. */
  build() {
    const { gl } = this;
    this.models = new Map();
    this.programs = {};
    for (const [name, sources] of Object.entries(PROGRAMS)) this.programs[name] = this.program(...sources);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    this.textures = { atlas: this.texture(), page: this.texture(), palette: this.texture(), floor: this.texture() };
    const floor = pictureOf(this.common, this.common.floor.lit), colours = rgbaOf(paletteOf(this.common,
      { paint: 0, tint: 0, neon: 0 }, 0)), rgba = new Uint8Array(4 * floor.texels.length);
    floor.texels.forEach((index, k) => rgba.set(colours.subarray(4 * index, 4 * index + 4), 4 * k));
    gl.bindTexture(gl.TEXTURE_2D, this.textures.floor);          // its colours never change: it can be smoothed whole
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, floor.width, floor.height, 0, gl.RGBA, gl.UNSIGNED_BYTE, rgba);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    const sharper = gl.getExtension("EXT_texture_filter_anisotropic");
    if (sharper) gl.texParameteri(gl.TEXTURE_2D, sharper.TEXTURE_MAX_ANISOTROPY_EXT, 8);
  }

  program(...sources) {
    const { gl } = this, program = gl.createProgram();
    sources.forEach((source, k) => {
      const shader = gl.createShader(k ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    });
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS) && !gl.isContextLost()) {
      throw new Error(gl.getProgramInfoLog(program) || gl.getShaderInfoLog(gl.getAttachedShaders(program)[1]));
    }
    const uniforms = {};
    for (let k = 0; k < (gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS) || 0); k++) {
      const { name } = gl.getActiveUniform(program, k);
      uniforms[name] = gl.getUniformLocation(program, name);
    }
    return { program, uniforms };
  }

  texture() {
    const { gl } = this, texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    for (const [names, value] of [[["WRAP_S", "WRAP_T"], gl.CLAMP_TO_EDGE],
      [["MIN_FILTER", "MAG_FILTER"], gl.NEAREST]]) {
      for (const name of names) gl.texParameteri(gl.TEXTURE_2D, gl[`TEXTURE_${name}`], value);
    }
    return texture;
  }

  indices(name, texels, width) {
    const { gl } = this;
    gl.bindTexture(gl.TEXTURE_2D, this.textures[name]);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, width, texels.length / width, 0, gl.RED, gl.UNSIGNED_BYTE, texels);
  }

  palette(colours) {
    const { gl } = this;
    gl.bindTexture(gl.TEXTURE_2D, this.textures.palette);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, rgbaOf(colours));
  }

  /** A model's triangles, in the list's order. */
  model(polygons) {
    const { gl } = this;
    if (!this.models.has(polygons)) {
      const corners = polygons.flatMap(polygon =>
        polygon.length === 4 ? [0, 1, 2, 0, 2, 3].map(k => polygon[k]) : polygon);
      const array = gl.createVertexArray();
      gl.bindVertexArray(array);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(corners.flat()), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 20, 0);
      gl.enableVertexAttribArray(1);
      gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 20, 12);
      gl.bindVertexArray(null);
      this.models.set(polygons, { array, count: corners.length });
    }
    return this.models.get(polygons);
  }

  use(name, texels, width, height) {
    const { gl } = this, { program, uniforms } = this.programs[name];
    gl.useProgram(program);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, this.textures.palette);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.textures[texels]);
    gl.uniform1i(uniforms.uPalette ?? null, 1);
    gl.uniform2i(uniforms.uSize ?? null, width, height);
    gl.uniform2f(uniforms.uCanvas ?? null, this.canvas.width, this.canvas.height);
    return uniforms;
  }

  /** Lay the page texture over the canvas; `exact`: whole pixels, and index 0 is a colour. */
  drawPage(exact) {
    const { gl } = this, uniforms = this.use("page", "page", PAGE_WIDTH, PAGE_HEIGHT);
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.uniform1i(uniforms.uKeyed, !exact);
    gl.uniform1i(uniforms.uExact, exact);
    if (!exact) gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.disable(gl.BLEND);
  }

  /** The sharp look: floor, then the models in the game's order, then the interface. */
  drawScene(eye, models) {
    const { gl, canvas } = this, { scene } = this.common, scale = canvas.height / PAGE_HEIGHT;
    const top = Math.round(scene.window[1] * scale), bottom = Math.round(scene.window[3] * scale);
    const view = [eye.sin, eye.cos, eye.focal, eye.horizon];
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.SCISSOR_TEST);
    gl.scissor(0, canvas.height - bottom, canvas.width, bottom - top);
    let uniforms = this.use("floor", "floor");
    gl.uniform3f(uniforms.uEye, eye.x, eye.y, eye.z);
    gl.uniform4fv(uniforms.uView, view);
    gl.uniform2f(uniforms.uHalf, scene.floor.half, this.common.floor.lit[1] * scene.floor.texel);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    uniforms = this.use("car", "atlas", ATLAS_WIDTH, ATLAS_HEIGHT);
    gl.uniform4fv(uniforms.uView, view);
    gl.enable(gl.CULL_FACE);
    for (const [polygons, place] of models) {
      const { array, count } = this.model(polygons);
      gl.uniform3f(uniforms.uFrom, CAR[0] + place[0] - eye.x, CAR[1] + place[1] - eye.y, CAR[2] + place[2] - eye.z);
      gl.bindVertexArray(array);
      gl.drawArrays(gl.TRIANGLES, 0, count);
    }
    gl.bindVertexArray(null);
    gl.disable(gl.CULL_FACE);
    gl.disable(gl.SCISSOR_TEST);
    this.drawPage(false);
  }
}

/** The console's look without WebGL: the same page, laid on a plain canvas. */
class PlainScreen {
  constructor(canvas) {
    this.context = canvas.getContext("2d");
    this.small = element("canvas", { width: PAGE_WIDTH, height: PAGE_HEIGHT });
  }

  palette(colours) { this.colours = new Uint32Array(rgbaOf(colours).buffer); }
  indices(name, texels) { if (name === "page") this.page = texels; }

  drawPage() {
    const image = new ImageData(PAGE_WIDTH, PAGE_HEIGHT), { canvas } = this.context;
    new Uint32Array(image.data.buffer).set(Uint32Array.from(this.page, index => this.colours[index]));
    this.small.getContext("2d").putImageData(image, 0, 0);
    this.context.imageSmoothingEnabled = false;       // a canvas forgets it when it is resized
    this.context.drawImage(this.small, 0, 0, canvas.width, canvas.height);
  }
}

// --- The page's elements ------------------------------------------------------------------

function element(tag, attributes = {}, ...children) {
  const made = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (name === "onclick") made.addEventListener("click", value);
    else if (value !== undefined) made.setAttribute(name, value);
  }
  made.append(...children);
  return made;
}

/** One stop for the Tab key in a group; the arrows go through its buttons. */
function arrowKeys(group) {
  group.addEventListener("keydown", event => {
    const step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    const buttons = [...group.querySelectorAll("button")], at = buttons.indexOf(document.activeElement);
    if (at < 0 || !(step || event.key === "Home" || event.key === "End")) return;
    event.preventDefault();
    const to = event.key === "Home" ? 0 : event.key === "End" ? buttons.length - 1 : at + step;
    const button = buttons[(to + buttons.length) % buttons.length];
    button.focus();
    button.click();
  });
}

const mod = (value, by) => (value % by + by) % by;
const clamp = (value, [least, most]) => Math.max(least, Math.min(most, value));

class Viewer {
  constructor(root) {
    this.root = root;
    this.folder = root.dataset.files;
    this.language = document.documentElement.lang.startsWith("fr") ? "fr" : "en";
    this.words = TEXTS[this.language];
    this.still = matchMedia("(prefers-reduced-motion: reduce)");
    this.looks = new Map();                       // each car keeps its own look, as in a profile
    this.kind = "paint";
    this.sharp = true;
    this.captions = false;                        // the game's texts, which stand before the car's bumpers
    this.turning = !this.still.matches;
    this.resumeAt = 0;                            // the view turns by itself again from then on
    this.pointers = new Map();
    this.stale = { atlas: true, overlay: true, palette: "" };
    this.message = element("div", { class: "g3d-message", role: "status" });
    this.canvas = element("canvas", { "aria-hidden": "true" });
    this.stage = element("div", { class: "g3d-stage", tabindex: "0", role: "application",
      "aria-label": this.words.stage, "aria-describedby": "g3d-help" }, this.canvas, this.message);
    this.view = element("div", { class: "g3d-view" }, this.stage);
    root.replaceChildren(this.view);
    this.say(this.words.loading);
    // Nothing is loaded before the section is near, nor drawn while it is away.
    new IntersectionObserver(entries => {
      this.near = entries[entries.length - 1].isIntersecting;
      if (this.near && !this.started) { this.started = true; this.start(); }
      this.request();
    }, { rootMargin: "300px" }).observe(root);
    if (this.hashed()) root.closest("section").scrollIntoView();
  }

  say(text, code) {
    this.message.replaceChildren(...text ? [element("p", {}, text)] : [], ...code ? [element("code", {}, code)] : []);
    this.message.hidden = !text;
  }

  fail(error) {
    if (error.missing || error.damaged) this.say(error.missing ? this.words.missing : this.words.damaged, COMMAND);
    else this.say(this.words.broken + error.message);
  }

  async start() {
    if (!window.DecompressionStream) { this.say(this.words.noInflate); return; }
    try {
      this.common = await load(this.folder, "common");
      const { scene } = this.common, { camera } = scene;
      this.scene = scene;
      this.stepMs = camera.refreshes_a_step * REFRESH_MS;
      this.pose = { heading: 0x1800, distance: camera.distance, height: camera.height, focal: camera.focal };
      this.kinds = new Map(this.common.kinds.map(kind => [kind.id, kind]));
      this.fields = [...this.common.kinds].sort((a, b) => a.field - b.field).map(kind => kind.id);
      this.spoilers = this.common.spoilers.map(model => modelOf(this.common, model));
      this.overlay = new Overlay(this.common);
      try { this.screen = new Screen(this.canvas, this.common); }
      catch (error) {
        if (!error.noGl) throw error;
        this.screen = new PlainScreen(this.canvas);
        this.plain = true;
      }
      this.build();
      this.listen();
      const asked = this.readHash() || { car: this.common.list[0] };
      await this.showCar(asked.car, asked.look);
      const still = document.getElementById("garage-still");           // the picture that stands for this garage
      if (still) still.hidden = true;
    } catch (error) { this.fail(error); }
  }

  // --- The look --------------------------------------------------------------------------

  stockLook(car) {
    return Object.fromEntries(this.fields.map(kind => [kind, kind === "paint" ? this.common.cars[car].paint : 0]));
  }

  get look() { return this.looks.get(this.car); }
  takes(kind) { return this.common.cars[this.car].takes.includes(kind); }

  carName(number) {
    const car = this.common.cars[number];
    return `${car.name[this.language]}${car.nfs ? " NFS" : ""}${car.livery ? ` (${this.words.livery})` : ""}`;
  }

  /** A readable name: the paints' own, "Vinyl 12" for what the game only numbers. */
  choiceName(kind, level) {
    const { labels, swatches } = this.kinds.get(kind);
    if (swatches && kind !== "neon") return labels[this.language][level];
    return level ? `${this.words.kinds[kind]} ${level}` : this.words.none;
  }

  async showCar(car, look) {
    this.asked = car;
    this.select.value = car;
    let file;
    try { file = await load(this.folder, `car${String(car).padStart(2, "0")}`); }
    catch (error) {
      if (this.asked !== car) return;               // it was no longer wanted
      if (this.file) this.select.value = this.asked = this.car;
      throw error;
    }
    if (this.asked !== car) return;                 // another car was asked for in the meantime
    const opening = !this.file;
    this.fadeFrom(this.shades);
    Object.assign(this, { car, file, body: file.body ??= modelOf(file, file.model) });
    if (look) this.looks.set(car, look);
    else if (!this.looks.has(car)) this.looks.set(car, this.stockLook(car));
    if (!this.still.matches) {
      this.pose.focal = opening ? this.scene.camera.focal_opening : this.scene.camera.focal_new_car;
    }
    if (!this.lost) this.say("");
    this.changed(!opening);
  }

  stepCar(by) {
    const { list } = this.common, at = list.indexOf(this.asked);
    this.showCar(list[mod(at + by, list.length)]).catch(error => this.fail(error));
  }

  choose(level) {
    if (!this.file || !this.takes(this.kind) || level === this.look[this.kind]) return;
    if (this.kind === "paint") this.fadeFrom(this.shades);
    this.look[this.kind] = level;
    this.changed(true, this.kind);
  }

  stepChoice(by) {
    if (this.file) this.choose(mod(this.look[this.kind] + by, this.kinds.get(this.kind).wins.length));
  }

  open(kind) {
    this.kind = kind;
    this.stale.overlay = true;
    this.lookAt(this.kinds.get(kind).heading);
    this.fill();
    this.request();
  }

  stock() {
    if (!this.file) return;
    this.fadeFrom(this.shades);
    this.looks.set(this.car, this.stockLook(this.car));
    this.changed(true);
  }

  random() {
    if (!this.file) return;
    const { takes } = this.common.cars[this.car];
    if (!takes.length) return;
    this.fadeFrom(this.shades);
    for (const kind of takes) this.look[kind] = Math.floor(Math.random() * this.kinds.get(kind).wins.length);
    this.changed(true);
  }

  /** The car or its look has changed: `kind` alone when it is known. */
  changed(write, kind) {
    if (!PALETTE_ONLY.has(kind)) this.stale.atlas = true;
    this.stale.overlay = true;
    this.stale.palette = "";
    if (write) this.writeHash();
    this.fill();
    this.request();
  }

  fadeFrom(shades) { this.fade = shades && !this.still.matches ? { from: shades, start: performance.now() } : null; }

  /** The paint's 15 shades now: a new paint takes 8 steps of the game to come. */
  shadesAt(now) {
    const to = paintShades(this.common, this.look.paint), steps = this.scene.paint_fade_steps;
    const step = this.fade ? Math.floor((now - this.fade.start) / this.stepMs) : steps;
    if (step >= steps) { this.fade = null; return to; }
    return to.map((colour, k) => {
      const from = this.fade.from[k];
      return [0, 5, 10].reduce((sum, at) => {
        const first = from >> at & 31, last = colour >> at & 31;
        return sum | first + Math.trunc((last - first) * Math.max(0, step) / steps) << at;
      }, 0);
    });
  }

  // --- The address: #garage=car.levels, in the order of the game's profile ------------------

  hashed() { return /^#garage=([\d.]+)(&view=console)?$/.exec(location.hash); }

  readHash() {
    const match = this.hashed();
    if (!match) return null;
    const [car, ...levels] = match[1].split(".").map(Number);
    if (!this.common.cars[car]) return null;
    const look = this.stockLook(car);
    this.fields.forEach((kind, k) => {
      const known = levels[k] < this.kinds.get(kind).wins.length;
      if (known && this.common.cars[car].takes.includes(kind)) look[kind] = levels[k];
    });
    this.setSharp(!match[2]);
    return { car, look };
  }

  writeHash() {
    if (!this.file) return;
    clearTimeout(this.writing);                     // once for a run of changes: browsers limit how often it is written
    this.writing = setTimeout(() => {
      const levels = this.fields.map(kind => this.look[kind]);
      const hash = `#garage=${[this.car, ...levels].join(".")}${this.sharp ? "" : "&view=console"}`;
      try { history.replaceState(history.state, "", hash); } catch { /* the look is only not kept in the address */ }
    }, 250);
  }

  // --- The panel -------------------------------------------------------------------------

  button(text, title, onclick, more = {}) {
    return element("button", { type: "button", title, "aria-label": title, onclick, ...more }, text);
  }

  build() {
    const { words, common } = this, { cars, list } = common;
    this.select = element("select", { "aria-label": words.car }, ...list.map(car =>
      element("option", { value: car }, this.carName(car))));
    this.select.addEventListener("change", () =>
      this.showCar(Number(this.select.value)).catch(error => this.fail(error)));
    this.carInfo = element("p", { class: "g3d-info" });
    this.tabs = element("div", { class: "g3d-tabs", role: "tablist", "aria-label": words.looks });
    let menu = "top";
    for (const kind of common.kinds) {
      if (kind.menu !== menu) {
        menu = kind.menu;
        this.tabs.append(element("span", { class: "g3d-menu", "aria-hidden": "true" }, words.menus[menu]));
      }
      this.tabs.append(element("button", { type: "button", role: "tab", id: `g3d-tab-${kind.id}`,
        "aria-controls": "g3d-choices", "data-kind": kind.id, onclick: () => this.open(kind.id) },
        words.kinds[kind.id], element("small", { "aria-hidden": "true" })));
    }
    arrowKeys(this.tabs);
    this.choice = element("strong", { "aria-live": "polite" });
    this.choiceInfo = element("p", { class: "g3d-info" });
    this.grid = element("div", { class: "g3d-grid", role: "radiogroup", "aria-label": words.choices });
    arrowKeys(this.grid);
    this.choiceRow = element("div", { class: "g3d-row" },
      this.button("‹", words.previous, () => this.stepChoice(-1)), this.choice,
      this.button("›", words.next, () => this.stepChoice(1)));
    this.randomButton = this.button(words.random, words.random, () => this.random());
    this.stockButton = this.button(words.stock, words.stock, () => this.stock());
    const panel = element("div", { class: "g3d-panel" },
      element("div", { class: "g3d-row" }, this.button("‹", words.previousCar, () => this.stepCar(-1)), this.select,
        this.button("›", words.nextCar, () => this.stepCar(1))),
      this.carInfo, this.tabs,
      element("div", { class: "g3d-choices", id: "g3d-choices", role: "tabpanel" },
        this.choiceRow, this.choiceInfo, this.grid),
      element("div", { class: "g3d-row g3d-actions" }, this.stockButton, this.randomButton));

    const camera = this.scene.camera;
    this.turnButton = this.button("", words.turn, () => this.setTurning(!this.turning));
    this.sharpButton = this.button(words.sharp, words.sharp, () => this.setSharp(true, true));
    this.consoleButton = this.button(words.console, words.console, () => this.setSharp(false, true));
    this.captionsButton = this.button(words.captions, words.captions, () => this.setCaptions(!this.captions));
    this.fullButton = this.button(words.full, words.full, () => this.toggleFull());
    this.fullButton.hidden = !document.fullscreenEnabled;
    this.view.append(
      element("div", { class: "g3d-bar", role: "group", "aria-label": words.controls }, this.turnButton,
        this.button("−", words.farther, () => this.move(0, camera.distance_step)),
        this.button("+", words.nearer, () => this.move(0, -camera.distance_step)),
        this.button("↑", words.higher, () => this.move(0, 0, 2 * camera.height_step)),
        this.button("↓", words.lower, () => this.move(0, 0, -2 * camera.height_step)),
        this.button(words.camera, words.camera, () => this.resetCamera()),
        element("span", { class: "g3d-pair", role: "group", "aria-label": words.style },
          this.sharpButton, this.consoleButton), this.captionsButton,
        ...this.root.dataset.exhibition ? [] : [this.button(words.save, words.saveTitle, () => this.save())],
        this.fullButton),
      element("p", { class: "g3d-help", id: "g3d-help" }, `${this.plain ? `${words.noGl} ` : ""}${words.help}`));
    this.sharpButton.disabled = Boolean(this.plain);
    this.root.append(panel);
    this.setTurning(this.turning);
    this.setSharp(this.sharp);
    this.setCaptions(this.captions);
    this.carCount = cars.length;
  }

  gate({ wins, miles }) {
    return miles ? this.words.miles(miles) : wins ? this.words.wins(wins) : this.words.open;
  }

  /** Bring the panel up to date with the car, the look and the open row. */
  fill() {
    if (!this.file) return;
    const { words, common, kind } = this, car = common.cars[this.car], taken = this.takes(kind);
    this.select.value = this.car;
    this.carInfo.textContent =
      `${words.ofCars(common.list.indexOf(this.car) + 1, this.carCount)} · ${this.gate(car)}`;
    for (const tab of this.tabs.querySelectorAll("button")) {
      const id = tab.dataset.kind, open = id === kind, takes = this.takes(id), level = this.look[id];
      tab.setAttribute("aria-selected", open);
      tab.tabIndex = open ? 0 : -1;
      tab.classList.toggle("off", !takes);
      const mark = tab.querySelector("small"), { swatches } = this.kinds.get(id);
      const swatch = takes && (id === "neon" ? swatches[level - 1] : swatches?.[level]);
      mark.textContent = !takes ? "×" : swatch ? "" : level || "–";
      mark.style.background = swatch || "";
      tab.setAttribute("aria-label", `${words.kinds[id]}: ${takes ? this.choiceName(id, level) : words.notHere}`);
      if (open) this.grid.parentElement.setAttribute("aria-labelledby", tab.id);
    }
    this.randomButton.disabled = this.stockButton.disabled = !car.takes.length;
    this.choiceRow.hidden = this.grid.hidden = !taken;
    if (!taken) {
      this.choice.textContent = "";
      this.choiceInfo.textContent = car.livery ? words.fixedLivery : words.noKit;
      return;
    }
    const level = this.look[kind], name = this.choiceName(kind, level);
    this.choice.textContent = name;
    this.choiceInfo.textContent = `${level + 1} / ${this.kinds.get(kind).wins.length} · ` +
      this.gate({ wins: this.kinds.get(kind).wins[level] });
    this.fillGrid(level);
  }

  fillGrid(level) {
    const { kind, grid, look } = this, { swatches, wins } = this.kinds.get(kind);
    const spoilerWears = kind === "spoiler" ? this.fields.map(field => look[field] * (field !== "spoiler")).join() : "";
    const key = swatches ? kind : [kind, this.car, look.paint, spoilerWears].join();
    if (this.gridKey !== key) {
      this.gridKey = key;
      const palette = rgbaOf(paletteOf(this.common, look, 0));
      const focus = grid.contains(document.activeElement);
      grid.classList.toggle("wide", !swatches && kind !== "rim");
      grid.style.setProperty("--paint", `rgb(${palette.subarray(4 * 0xD8, 4 * 0xD8 + 3).join()})`);
      grid.replaceChildren(...wins.map((_, k) => {
        const name = this.choiceName(kind, k), colour = kind === "neon" ? swatches[k - 1] : swatches?.[k];
        const button = element("button", { type: "button", role: "radio", title: name, "aria-label": name,
          onclick: () => this.choose(k) });
        if (colour) button.style.background = colour;
        else button.append(this.thumbnail(kind, k, palette) || "–");
        if (!colour && k) button.append(element("small", {}, k));
        return button;
      }));
      if (focus) grid.children[level].focus();
    }
    [...grid.children].forEach((button, k) => {
      button.setAttribute("aria-checked", k === level);
      button.tabIndex = k === level ? 0 : -1;
    });
    const shown = grid.children[level];             // scroll the list alone, never the page
    const above = shown.offsetTop - grid.offsetTop;
    if (above < grid.scrollTop || above + shown.offsetHeight > grid.scrollTop + grid.clientHeight) {
      grid.scrollTop = above - (grid.clientHeight - shown.offsetHeight) / 2;
    }
  }

  /** A small picture of a part, drawn from what the car would wear; nothing for the stock one. */
  thumbnail(kind, level, palette) {
    let texels, width, x0 = 0, y0 = 0, x1, y1, key = 0;
    if (kind === "spoiler") {
      if (!level) return null;
      if (level === 1 || !this.spoilerAtlas) this.spoilerAtlas = dress(this.common, this.file, this.look);
      const view = { heading: 0x700, distance: 160, height: 65, focal: 170 }, eye = wholeEyeOf(this.scene, view);
      texels = new Uint8Array(PAGE_WIDTH * PAGE_HEIGHT);
      width = PAGE_WIDTH;
      drawModel(texels, this.scene, this.spoilers[level - 1], this.spoilerAtlas, eye, [0, 0, 20]);
      [x0, y0, x1, y1] = [width, PAGE_HEIGHT, 0, 0];
      texels.forEach((texel, k) => {
        if (!texel) return;
        const x = k % width, y = Math.floor(k / width);
        x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + 1); y1 = Math.max(y1, y + 1);
      });
    } else {
      const number = kind === "rim" ? this.common.rims[level] : level && this.file.parts[kind][level - 1][0][2];
      if (!number) return null;
      const picture = wornPicture(this.common, this.file, number);
      ({ texels, width, key } = picture);
      [x1, y1] = [width, picture.height];
      if (kind === "rim") {
        x0 = y0 = this.common.rim.first;
        x1 = y1 = this.common.rim.last + 1;
      }
    }
    const canvas = element("canvas", { width: x1 - x0, height: y1 - y0, "aria-hidden": "true" });
    const image = new ImageData(x1 - x0, y1 - y0);
    for (let y = y0, at = 0; y < y1; y++) {
      for (let x = x0; x < x1; x++, at += 4) {
        const texel = texels[y * width + x];
        if (texel !== key) {
          const entry = kind === "rim" ? texel + this.common.rim.add : based(texel, this.common.bases);
          image.data.set(palette.subarray(4 * entry, 4 * entry + 4), at);
        }
      }
    }
    canvas.getContext("2d").putImageData(image, 0, 0);
    return canvas;
  }

  // --- The camera ------------------------------------------------------------------------

  /** By hand: the view then stays still as long as the game leaves it. */
  move(turn, away, up = 0) {
    const { camera } = this.scene, { pose } = this;
    pose.heading = mod(pose.heading + turn, this.scene.turn);
    pose.distance = clamp(pose.distance + away, camera.distances);
    pose.height = clamp(pose.height + up, camera.heights);
    if (turn) this.target = null;
    this.rest(camera.wait);
    this.request();
  }

  rest(steps) { this.resumeAt = performance.now() + steps * this.stepMs; }

  /** Turn to what a row changes, as the game does, but by the shortest way. */
  lookAt(heading) {
    if (this.still.matches) this.pose.heading = heading;
    else this.target = heading;
    this.rest(this.scene.camera.wait_level);
  }

  resetCamera() {
    const { distance, height, focal } = this.scene.camera;
    Object.assign(this.pose, { distance, height, focal });
    this.lookAt(this.kinds.get(this.kind).heading);
    this.request();
  }

  setTurning(turning) {
    this.turning = turning;
    this.turnButton.textContent = turning ? this.words.pause : this.words.turn;
    this.turnButton.title = this.turnButton.textContent;
    this.turnButton.setAttribute("aria-label", this.turnButton.textContent);
    if (turning) { this.target = null; this.resumeAt = 0; }
    this.request();
  }

  setCaptions(captions) {
    this.captions = captions;
    this.captionsButton.setAttribute("aria-pressed", captions);
    this.stale.overlay = true;
    this.request();
  }

  setSharp(sharp, write) {
    this.sharp = sharp &&= !this.plain;
    this.sharpButton.setAttribute("aria-pressed", sharp);
    this.consoleButton.setAttribute("aria-pressed", !sharp);
    if (write) this.writeHash();
    this.layout();
  }

  // --- Drawing ---------------------------------------------------------------------------

  /** Size the canvas: the stage's own resolution, or the console's page enlarged by a whole number. */
  layout() {
    const { clientWidth: width, clientHeight: height } = this.stage, dense = window.devicePixelRatio || 1;
    if (!width) return;
    if (this.sharp) {
      const scale = Math.min(dense, 2);
      this.canvas.width = Math.round(width * scale);
      this.canvas.height = Math.round(height * scale);
      this.canvas.style.width = this.canvas.style.height = "100%";
    } else {
      const times = Math.max(1, Math.floor(Math.min(width * dense / PAGE_WIDTH, height * dense / PAGE_HEIGHT) + .01));
      this.canvas.width = times * PAGE_WIDTH;
      this.canvas.height = times * PAGE_HEIGHT;
      this.canvas.style.width = `${times * PAGE_WIDTH / dense}px`;
      this.canvas.style.height = `${times * PAGE_HEIGHT / dense}px`;
    }
    this.stale.overlay = true;                      // the page texture serves both looks
    if (this.file && this.near && !this.lost) this.draw(performance.now());      // a canvas resized is black
  }

  request() {
    if (this.waitingFrame || !this.near || !this.file || this.lost) return;
    clearTimeout(this.timer);
    this.waitingFrame = requestAnimationFrame(now => {
      this.waitingFrame = 0;
      const moving = this.animate(now);
      this.draw(now);
      this.last = moving || this.fade ? now : 0;
      if (this.last) this.request();
      else if (this.turning && !this.pointers.size) {
        this.timer = setTimeout(() => this.request(), this.resumeAt - now + 1);
      }
    });
  }

  /** Move the view for the time gone by; false when it rests. */
  animate(now) {
    const { camera, turn } = this.scene, { pose } = this;
    const steps = this.last ? Math.min(now - this.last, 100) / this.stepMs : 0;
    let moving = false;
    if (pose.focal < camera.focal) {
      pose.focal = Math.min(camera.focal, pose.focal + camera.focal_step * steps);
      moving = true;
    }
    if (this.target != null) {
      const left = mod(this.target - pose.heading + turn / 2, turn) - turn / 2;
      if (Math.abs(left) < 8) { pose.heading = this.target; this.target = null; }
      else pose.heading = mod(pose.heading + left * (1 - (1 - 2 ** -camera.ease_shift) ** steps), turn);
      moving = true;
    } else if (this.turning && !this.pointers.size && now >= this.resumeAt) {
      pose.heading = mod(pose.heading - camera.turn_by_itself * steps, turn);
      moving = true;
    }
    return moving;
  }

  drawOverlay() {
    const { common, language, kind } = this;
    const held = this.held, level = this.look[kind];       // the game hides its texts while the view is moved by hand
    const { name, labels, wins, swatches } = this.kinds.get(kind), first = swatches && kind !== "neon" ? 0 : 1;
    this.arrows = this.overlay.draw({
      title: common.texts.TEXT_GARAGE[language], counter: `${common.list.indexOf(this.car) + 1}/${this.carCount}`,
      car: held && this.captions ? "" : common.cars[this.car].name[language], row: name[language],
      choice: held || !this.captions || !this.takes(kind) ? "" : labels[language][level],
      step: level < first ? 0 : new Set(wins.slice(first, level + 1)).size,       // which of the career's lots it is in
      fitted: level < first ? "" : common.texts.TEXT_UPGRADE_INSTALLED[language],
    });
  }

  draw(now) {
    const { common, scene, screen, stale, look } = this;
    if (stale.atlas) {
      this.atlas = dress(common, this.file, look);
      screen.indices("atlas", this.atlas, ATLAS_WIDTH);
      stale.atlas = false;
    }
    const view = { ...this.pose, heading: this.sharp ? this.pose.heading : Math.floor(this.pose.heading) };
    const angle = mod(-Math.round(view.heading), scene.turn);
    this.shades = this.shadesAt(now);
    const key = [glassLight(common.glass, angle), glassLight(common.glass, angle + 0x1000), ...this.shades].join();
    if (stale.palette !== key) {
      screen.palette(paletteOf(common, look, angle, this.shades));
      stale.palette = key;
    }
    const spoiler = look.spoiler && this.spoilers[look.spoiler - 1];
    const models = modelsInOrder(scene, view, this.body, spoiler, this.file.spoiler);
    const newOverlay = stale.overlay;
    if (newOverlay) this.drawOverlay();
    stale.overlay = false;
    if (this.sharp) {
      if (newOverlay) screen.indices("page", this.overlay.page, PAGE_WIDTH);
      screen.drawScene(eyeOf(scene, view), models);
    } else {
      screen.indices("page", this.consolePage(view, models), PAGE_WIDTH);
      screen.drawPage(true);
    }
  }

  consolePage(view, models) {
    const page = new Uint8Array(PAGE_WIDTH * PAGE_HEIGHT).fill(this.scene.ground_index);
    const eye = wholeEyeOf(this.scene, view);
    drawFloor(page, this.common, eye);
    for (const [polygons, place] of models) drawModel(page, this.scene, polygons, this.atlas, eye, place);
    this.overlay.page.forEach((index, k) => { if (index) page[k] = index; });
    return page;
  }

  save() {
    if (!this.file) return;
    this.draw(performance.now());                   // the canvas is only sure to hold its picture in this same task
    this.canvas.toBlob(blob => {
      const link = element("a", { href: URL.createObjectURL(blob), download: `garage-car${this.car}.png` });
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
  }

  toggleFull() {
    if (document.fullscreenElement) document.exitFullscreen();
    else this.root.requestFullscreen().catch(() => {});
  }

  // --- Mouse, touch and keyboard -----------------------------------------------------------

  listen() {
    const { stage, pointers } = this;
    new ResizeObserver(() => this.layout()).observe(stage);
    document.addEventListener("fullscreenchange", () => {
      const text = document.fullscreenElement ? this.words.small : this.words.full;
      this.fullButton.textContent = this.fullButton.title = text;
      this.fullButton.setAttribute("aria-label", text);
    });
    window.addEventListener("hashchange", () => {
      const asked = this.readHash();
      if (asked) this.showCar(asked.car, asked.look).catch(error => this.fail(error));
    });
    this.still.addEventListener("change", () => { if (this.still.matches) this.setTurning(false); });
    this.canvas.addEventListener("webglcontextlost", event => {
      event.preventDefault();
      this.lost = true;
      this.say(this.words.lost);
    });
    this.canvas.addEventListener("webglcontextrestored", () => {
      this.lost = false;
      this.stale = { atlas: true, overlay: true, palette: "" };
      try { this.screen.build(); this.say(""); this.request(); } catch (error) { this.fail(error); }
    });

    stage.addEventListener("pointerdown", event => {
      if (event.button) return;
      stage.setPointerCapture(event.pointerId);
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      this.travel = pointers.size > 1 ? Infinity : 0;
    });
    stage.addEventListener("pointermove", event => {
      const before = pointers.get(event.pointerId);
      if (!before) {
        stage.style.cursor = this.arrowAt(event) ? "pointer" : "";
        return;
      }
      const spread = () => {
        const [a, b] = [...pointers.values()];
        return b ? Math.hypot(a.x - b.x, a.y - b.y) : 0;
      };
      const dx = event.clientX - before.x, dy = event.clientY - before.y, wide = spread();
      pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
      this.travel += Math.abs(dx) + Math.abs(dy);
      if (this.travel < 4) return;
      if (!this.held) { this.held = true; this.stale.overlay = true; }
      if (wide) this.move(0, this.pose.distance * (wide / Math.max(1, spread()) - 1));
      else this.move(dx / stage.clientWidth * this.scene.turn / 2, 0, dy / stage.clientHeight * 144);
    });
    const release = event => {
      if (!pointers.delete(event.pointerId) || pointers.size) return;
      if (this.held) { this.held = false; this.stale.overlay = true; }
      else if (event.type === "pointerup") this.stepChoice(this.arrowAt(event));
      this.request();
    };
    for (const name of ["pointerup", "pointercancel"]) stage.addEventListener(name, release);
    // The wheel zooms only once the view was clicked: before that, it is the page that scrolls.
    stage.addEventListener("wheel", event => {
      if (document.activeElement !== stage && !document.fullscreenElement) return;
      event.preventDefault();
      this.move(0, Math.sign(event.deltaY) * Math.min(24, Math.abs(event.deltaY) / 4));
    }, { passive: false });
    stage.addEventListener("keydown", event => this.key(event));
  }

  /** -1 or 1 on one of the page's two arrows, else 0. */
  arrowAt(event) {
    if (!this.arrows) return 0;
    const box = this.canvas.getBoundingClientRect(), scale = PAGE_WIDTH / box.width;
    const x = (event.clientX - box.left) * scale, y = (event.clientY - box.top) * scale;
    const on = left => x >= left - 3 && x < left + 19 && y >= this.arrows.top - 4 && y < this.arrows.top + 20;
    return on(this.arrows.left) ? -1 : on(this.arrows.right) ? 1 : 0;
  }

  key(event) {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const { camera } = this.scene, act = {
      ArrowLeft: () => this.move(-camera.turn_by_hand, 0), ArrowRight: () => this.move(camera.turn_by_hand, 0),
      ArrowUp: () => this.move(0, 0, camera.height_step), ArrowDown: () => this.move(0, 0, -camera.height_step),
      "+": () => this.move(0, -camera.distance_step), "=": () => this.move(0, -camera.distance_step),
      "-": () => this.move(0, camera.distance_step),
      q: () => this.stepChoice(-1), a: () => this.stepChoice(-1), e: () => this.stepChoice(1),
      c: () => this.stepCar(event.shiftKey ? -1 : 1), r: () => this.random(), g: () => this.resetCamera(),
      p: () => this.setTurning(!this.turning), t: () => this.setCaptions(!this.captions), f: () => this.toggleFull(),
    }[event.key.length === 1 ? event.key.toLowerCase() : event.key];
    if (!act) return;
    event.preventDefault();
    act();
  }
}

// `viewers` and `parts` serve the checks and the console.
window.Garage3D = {
  receive(name, record) { waiting.get(name)?.(record); },
  viewers: [], parts: { load, dress, paletteOf, modelOf, modelsInOrder },
};
for (const root of document.querySelectorAll(".g3d[data-files]")) window.Garage3D.viewers.push(new Viewer(root));
})();
