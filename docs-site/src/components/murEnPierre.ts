/**
 * Un mur de pierres calcaires équarries, en assises irrégulières, joints au
 * mortier de chaux un peu creusés : la matière du mur de l’accueil, calculée
 * dans le navigateur (aucune image à télécharger). Deux textures carrées qui
 * se répètent sans raccord : la couleur et le relief (hauteur, pour le
 * `bumpMap` de three.js). Le tirage est fixe (même mur à chaque visite).
 */
import type {CanvasTexture} from 'three';

/** Côté du motif, en mètres de mur. */
export const COTE_MOTIF_M = 1.3;
const PIXELS = 1024;
const PX_PAR_M = PIXELS / COTE_MOTIF_M;

/** Tirage pseudo-aléatoire à graine (mulberry32). */
function tirage(graine: number): () => number {
  let a = graine >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Bruit de valeur qui se répète sur le motif : `cellules` par côté. */
function bruit(cellules: number, hasard: () => number): (x: number, y: number) => number {
  const grille = Float32Array.from({length: cellules * cellules}, () => hasard());
  const lisse = (t: number) => t * t * (3 - 2 * t);
  return (x, y) => {
    const fx = (x / PIXELS) * cellules;
    const fy = (y / PIXELS) * cellules;
    const x0 = Math.floor(fx);
    const y0 = Math.floor(fy);
    const tx = lisse(fx - x0);
    const ty = lisse(fy - y0);
    const v = (i: number, j: number) =>
      grille[(((j % cellules) + cellules) % cellules) * cellules + (((i % cellules) + cellules) % cellules)];
    const a = v(x0, y0) + (v(x0 + 1, y0) - v(x0, y0)) * tx;
    const b = v(x0, y0 + 1) + (v(x0 + 1, y0 + 1) - v(x0, y0 + 1)) * tx;
    return a + (b - a) * ty;
  };
}

type Pierre = {debut: number; longueur: number; teinte: [number, number, number]; bosse: number};
type Assise = {haut: number; hauteur: number; pierres: Pierre[]};

// Calcaires clairs, du crème au gris chaud (sRGB).
const TEINTES: [number, number, number][] = [
  [196, 178, 148],
  [172, 155, 128],
  [210, 196, 170],
  [150, 138, 118],
  [186, 166, 134],
  [160, 150, 136],
  [200, 184, 156],
  [140, 128, 110],
  [178, 160, 122],
];
const MORTIER: [number, number, number] = [204, 194, 174];
const JOINT_PX = 0.015 * PX_PAR_M; // largeur d’un joint

/** Des assises de 12 à 24 cm, des pierres de 20 à 55 cm, qui bouclent sur le motif. */
function appareil(hasard: () => number): Assise[] {
  const hauteurs: number[] = [];
  let total = 0;
  while (total < PIXELS * 0.92) {
    const h = (0.12 + hasard() * 0.12) * PX_PAR_M;
    hauteurs.push(h);
    total += h;
  }
  const echelle = PIXELS / total;
  let haut = 0;
  return hauteurs.map((h0) => {
    const hauteur = h0 * echelle;
    const pierres: Pierre[] = [];
    const longueurs: number[] = [];
    let somme = 0;
    while (somme < PIXELS * 0.9) {
      const l = (0.2 + hasard() * 0.35) * PX_PAR_M;
      longueurs.push(l);
      somme += l;
    }
    const k = PIXELS / somme;
    let x = hasard() * PIXELS; // décalage de l’assise : les joints ne s’alignent pas
    for (const l of longueurs) {
      pierres.push({
        debut: x,
        longueur: l * k,
        teinte: TEINTES[Math.floor(hasard() * TEINTES.length)],
        bosse: 0.75 + hasard() * 0.25,
      });
      x += l * k;
    }
    const assise = {haut, hauteur, pierres};
    haut += hauteur;
    return assise;
  });
}

/** Les deux textures du mur (couleur en sRGB, relief en niveaux de gris). */
export function texturesMur(THREE: typeof import('three')): {couleur: CanvasTexture; relief: CanvasTexture} {
  const hasard = tirage(20261211);
  const assises = appareil(hasard);
  const grain = bruit(200, hasard);
  const nuage = bruit(12, hasard);
  const bosses = bruit(28, hasard);
  const bord = bruit(36, hasard);
  const bordFin = bruit(110, hasard);
  const taches = bruit(40, hasard);

  const couleur = new Uint8ClampedArray(PIXELS * PIXELS * 4);
  const relief = new Uint8ClampedArray(PIXELS * PIXELS * 4);
  const biseau = 0.022 * PX_PAR_M; // arrondi des arêtes de pierre

  let a = 0;
  for (let y = 0; y < PIXELS; y++) {
    while (a < assises.length - 1 && y >= assises[a + 1].haut) a++;
    const assise = assises[a];
    const dy = Math.min(y - assise.haut, assise.haut + assise.hauteur - y);
    for (let x = 0; x < PIXELS; x++) {
      // La pierre de l’assise sous ce pixel (les pierres bouclent sur le motif).
      let pierre = assise.pierres[0];
      let dx = 0;
      for (const p of assise.pierres) {
        const local = (((x - p.debut) % PIXELS) + PIXELS) % PIXELS;
        if (local < p.longueur) {
          pierre = p;
          dx = Math.min(local, p.longueur - local);
          break;
        }
      }
      // Arêtes irrégulières : la distance au joint ondule.
      const d =
        Math.min(dx, dy) - JOINT_PX / 2 + (bord(x, y) - 0.5) * 14 + (bordFin(x, y) - 0.5) * 4;
      const g = grain(x, y);
      const n = nuage(x, y);
      const b = bosses(x, y);
      const t = taches(x, y);
      const dans = Math.max(0, Math.min(1, d / biseau));
      const forme = dans * dans * (3 - 2 * dans);

      // Relief : la pierre bombée au-dessus du joint, bosselée, piquée de grain.
      const h =
        0.2 + forme * (0.45 * pierre.bosse + 0.25 * b + 0.08 * n) + (g - 0.5) * 0.1 * (0.4 + forme);
      // Couleur : la teinte de la pierre, nuancée, un peu tachée ; le joint
      // sableux ; une ombre au fond du joint.
      const ombre = 0.74 + 0.26 * forme;
      const nuance =
        0.86 + 0.18 * n + 0.1 * (b - 0.5) + (g - 0.5) * 0.08 - Math.max(0, t - 0.72) * 0.45;
      const mortier = 0.92 + (g - 0.5) * 0.16;
      const i = (y * PIXELS + x) * 4;
      for (let c = 0; c < 3; c++) {
        const pierreC = pierre.teinte[c] * nuance;
        const jointC = MORTIER[c] * mortier;
        couleur[i + c] = (jointC + (pierreC - jointC) * forme) * ombre;
      }
      couleur[i + 3] = 255;
      const v = Math.max(0, Math.min(255, h * 255));
      relief[i] = relief[i + 1] = relief[i + 2] = v;
      relief[i + 3] = 255;
    }
  }

  const texture = (donnees: Uint8ClampedArray, srgb: boolean) => {
    const canevas = document.createElement('canvas');
    canevas.width = canevas.height = PIXELS;
    canevas.getContext('2d')!.putImageData(new ImageData(donnees, PIXELS, PIXELS), 0, 0);
    const t = new THREE.CanvasTexture(canevas);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(1 / COTE_MOTIF_M, 1 / COTE_MOTIF_M);
    t.anisotropy = 8;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  return {couleur: texture(couleur, true), relief: texture(relief, false)};
}
