/**
 * L’accueil du site en 3D (ticket #24) :
 *
 * - `AnimationPorte` : la porte posée sur un mur de pierre, percé du passage
 *   comme dans la notice (le cadre s’appuie contre le mur, vu du côté
 *   protégé), qui s’ouvre et se ferme en boucle : les nœuds marqués
 *   `suit_le_vantail` dans le .glb (vantail, crémaillère, boudin, aimant)
 *   glissent de `course_mm` vers le côté de rangement. L’animation s’arrête
 *   quand l’onglet est caché, quand elle sort de l’écran ou sur le bouton
 *   pause ; avec « réduire les animations », elle reste à l’arrêt et le bouton
 *   la lance.
 * - `VuePorte` : la porte seule, à tourner et à zoomer.
 *
 * Les deux partagent **un seul contexte WebGL** : un rendu three.js hors de
 * l’écran dessine chaque vue dans le coin de son tampon (qui ne fait que
 * grandir), puis l’image est recopiée sur le canevas 2D de la vue, comme les
 * vues de la notice (`VuePiece`). Le .glb n’est lu qu’une fois
 * (`chargerGlbUneFois`) et chaque vue en copie les nœuds. La matière du mur
 * est calculée dans le navigateur (`murEnPierre`) : aucune image à charger.
 */
import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';
import type {Camera, Object3D, Scene, Texture, WebGLRenderer} from 'three';

import {texturesMur} from './murEnPierre';
import {chargerGlbUneFois} from './scene3D';
import styles from './porteAccueil.module.css';

type RenduPartage = {
  THREE: typeof import('three');
  renderer: WebGLRenderer;
  environnement: Texture;
};

// Les vues montées, à redessiner si le contexte WebGL est perdu puis rendu.
const vues = new Set<() => void>();
let rendu: Promise<RenduPartage> | null = null;

async function eclairage(THREE: typeof import('three'), renderer: WebGLRenderer): Promise<Texture> {
  const {RoomEnvironment} = await import('three/examples/jsm/environments/RoomEnvironment.js');
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  return texture;
}

/** Le rendu three.js unique de la page, créé à la première vue. */
function renduPartage(): Promise<RenduPartage> {
  rendu ??= (async () => {
    const THREE = await import('three');
    const canevas = document.createElement('canvas');
    const renderer = new THREE.WebGLRenderer({canvas: canevas, antialias: true});
    renderer.setPixelRatio(1);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    const partage: RenduPartage = {THREE, renderer, environnement: await eclairage(THREE, renderer)};
    canevas.addEventListener('webglcontextlost', (e) => e.preventDefault());
    canevas.addEventListener('webglcontextrestored', async () => {
      partage.environnement = await eclairage(THREE, renderer);
      vues.forEach((dessiner) => dessiner());
    });
    return partage;
  })();
  rendu.catch(() => {
    rendu = null;
  });
  return rendu;
}

/**
 * Rend la scène à la taille du canevas 2D et l’y recopie. Le tampon partagé
 * ne fait que grandir ; la vue occupe son coin bas-gauche (origine de WebGL).
 */
function rendreSur(
  {THREE, renderer}: RenduPartage,
  element: HTMLCanvasElement,
  contexte: CanvasRenderingContext2D,
  scene: Scene,
  camera: Camera & {aspect: number; updateProjectionMatrix: () => void},
  ratioMax: number,
): void {
  const {clientWidth: l, clientHeight: h} = element;
  if (l === 0 || h === 0 || renderer.getContext().isContextLost()) return;
  const ratio = Math.min(window.devicePixelRatio || 1, ratioMax);
  const largeur = Math.round(l * ratio);
  const hauteur = Math.round(h * ratio);
  if (element.width !== largeur || element.height !== hauteur) {
    element.width = largeur;
    element.height = hauteur;
  }
  const tampon = renderer.getSize(new THREE.Vector2());
  if (tampon.x < largeur || tampon.y < hauteur) {
    renderer.setSize(Math.max(tampon.x, largeur), Math.max(tampon.y, hauteur), false);
    renderer.getSize(tampon);
  }
  renderer.setViewport(0, 0, largeur, hauteur);
  renderer.setScissor(0, 0, largeur, hauteur);
  renderer.setScissorTest(true);
  camera.aspect = l / h;
  camera.updateProjectionMatrix();
  renderer.render(scene, camera);
  // Recopié tout de suite, avant que le navigateur n’efface le tampon.
  contexte.drawImage(renderer.domElement, 0, tampon.y - hauteur, largeur, hauteur, 0, 0, largeur, hauteur);
}

/** Les données que la scène du .glb publie (extras de la scène). */
type DonneesPorte = {
  passage_mm: {largeur: number; hauteur: number};
  cote_rangement: 'gauche' | 'droite';
  course_mm: number;
  appui_mur_y_mm: number;
};

/** La porte du .glb, copiée (géométrie et matériaux partagés), et ses données. */
async function copierPorte(url: string): Promise<{porte: Object3D; donnees: DonneesPorte}> {
  const gltf = await chargerGlbUneFois(url);
  const porte = gltf.scene.clone(true);
  return {porte, donnees: gltf.scene.userData as DonneesPorte};
}

// --- Animation ---------------------------------------------------------------

// Le cycle, en secondes : fermée, ouverture, ouverte, fermeture. Bien plus
// vite que la vraie porte (35 à 40 s par course), pour se voir d’un coup d’œil.
const FERMEE = 1.6;
const COURSE = 4.2;
const OUVERTE = 1.8;
const CYCLE = FERMEE + COURSE + OUVERTE + COURSE;

/** La part de la course faite au temps `t` (0 fermée, 1 ouverte). */
export function partOuverte(t: number): number {
  const lisse = (x: number) => x * x * (3 - 2 * x);
  let r = ((t % CYCLE) + CYCLE) % CYCLE;
  if (r < FERMEE) return 0;
  r -= FERMEE;
  if (r < COURSE) return lisse(r / COURSE);
  r -= COURSE;
  if (r < OUVERTE) return 1;
  r -= OUVERTE;
  return 1 - lisse(r / COURSE);
}

/** Le mur percé du passage, derrière le cadre, et le jour qu’on voit au travers. */
function construireMur(THREE: typeof import('three'), d: DonneesPorte): Object3D {
  const L = d.passage_mm.largeur / 1000;
  const H = d.passage_mm.hauteur / 1000;
  const face = -d.appui_mur_y_mm / 1000; // glTF : z = −y du modèle
  const epaisseur = 0.3;

  const contour = new THREE.Shape();
  contour.moveTo(-2.5, -1.2);
  contour.lineTo(L + 3, -1.2);
  contour.lineTo(L + 3, 2.2);
  contour.lineTo(-2.5, 2.2);
  contour.closePath();
  const trou = new THREE.Path();
  trou.moveTo(0, 0);
  trou.lineTo(0, H);
  trou.lineTo(L, H);
  trou.lineTo(L, 0);
  trou.closePath();
  contour.holes.push(trou);
  const geometrie = new THREE.ExtrudeGeometry(contour, {depth: epaisseur, bevelEnabled: false});
  const {couleur, relief} = texturesMur(THREE);
  const matiere = new THREE.MeshStandardMaterial({
    map: couleur,
    bumpMap: relief,
    bumpScale: 2.2,
    roughness: 0.95,
    metalness: 0,
  });
  const mur = new THREE.Mesh(geometrie, matiere);
  mur.position.z = face - epaisseur;
  mur.receiveShadow = true;
  mur.castShadow = true;

  // Au travers de l’ouverture : le jour, de l’autre côté du mur.
  const ciel = document.createElement('canvas');
  ciel.width = 4;
  ciel.height = 256;
  const c = ciel.getContext('2d')!;
  const degrade = c.createLinearGradient(0, 0, 0, 256);
  degrade.addColorStop(0, '#f7f5ee');
  degrade.addColorStop(0.45, '#eef0e2');
  degrade.addColorStop(0.62, '#d3dcb8');
  degrade.addColorStop(1, '#b4c294');
  c.fillStyle = degrade;
  c.fillRect(0, 0, 4, 256);
  const jour = new THREE.CanvasTexture(ciel);
  jour.colorSpace = THREE.SRGBColorSpace;
  const fond = new THREE.Mesh(
    new THREE.PlaneGeometry(8, 6),
    new THREE.MeshBasicMaterial({map: jour, toneMapped: false}),
  );
  fond.position.set(L / 2, 0.6, face - epaisseur - 2);

  const groupe = new THREE.Group();
  groupe.add(mur, fond);
  return groupe;
}

function Animation({url}: {url: string}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const reduire = useRef(
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  );
  const [lecture, setLecture] = useState(!reduire.current);
  const [etat, setEtat] = useState<string | null>('Chargement de la porte…');
  const commande = useRef<(enLecture: boolean) => void>(() => {});

  useEffect(() => {
    const element = canevas.current;
    const contexte = element?.getContext('2d');
    if (!element || !contexte) return undefined;
    let abandon = false;
    let nettoyer = () => {};

    (async () => {
      try {
        const [partage, {porte, donnees}] = await Promise.all([renduPartage(), copierPorte(url)]);
        if (abandon) return;
        const {THREE} = partage;

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0xd9d3c7);
        scene.environmentIntensity = 0.35;
        scene.add(new THREE.HemisphereLight(0xf4f1ea, 0x6d6256, 0.45));
        // Un jour rasant venu d’en haut à gauche : il dessine le relief des
        // pierres et l’ombre du cadre sur le mur.
        const soleil = new THREE.DirectionalLight(0xffeed6, 2.4);
        soleil.castShadow = true;
        soleil.shadow.mapSize.set(2048, 2048);
        soleil.shadow.radius = 4;
        soleil.shadow.bias = -0.0004;
        soleil.shadow.normalBias = 0.004;
        scene.add(soleil, soleil.target);

        porte.traverse((n) => {
          if ((n as {isMesh?: boolean}).isMesh) {
            n.castShadow = true;
            n.receiveShadow = true;
          }
        });
        scene.add(porte, construireMur(THREE, donnees));

        // Les pièces qui suivent le vantail, et leur place porte fermée.
        const mobiles: {noeud: Object3D; x: number}[] = [];
        porte.traverse((n) => {
          if (n.userData?.suit_le_vantail) mobiles.push({noeud: n, x: n.position.x});
        });
        const sens = donnees.cote_rangement === 'gauche' ? -1 : 1;
        const course = (sens * donnees.course_mm) / 1000;
        const poser = (part: number) => {
          for (const {noeud, x} of mobiles) noeud.position.x = x + course * part;
        };

        // Cadrage : la porte entière (vantail rangé compris) et du mur autour.
        const boite = new THREE.Box3().setFromObject(porte);
        const centre = boite.getCenter(new THREE.Vector3());
        const taille = boite.getSize(new THREE.Vector3());
        centre.y -= taille.y * 0.04;
        soleil.position.copy(centre).add(new THREE.Vector3(-1.6, 1.2, 0.9));
        soleil.target.position.copy(centre);
        const ombre = soleil.shadow.camera;
        ombre.left = ombre.bottom = -1.2;
        ombre.right = ombre.top = 1.2;
        ombre.near = 0.1;
        ombre.far = 5;
        const camera = new THREE.PerspectiveCamera(28, 1, 0.05, 20);
        const direction = new THREE.Vector3(-0.2, 0.16, 1).normalize();
        const cadrer = () => {
          // Recul pour que la porte tienne dans la moitié de la largeur et les
          // deux tiers de la hauteur.
          const demiV = THREE.MathUtils.degToRad(camera.fov / 2);
          const demiH = Math.atan(Math.tan(demiV) * camera.aspect);
          const recul = Math.max(
            taille.x / 0.62 / 2 / Math.tan(demiH),
            taille.y / 0.72 / 2 / Math.tan(demiV),
          );
          camera.position.copy(centre).addScaledVector(direction, recul);
          camera.lookAt(centre);
        };

        let aspect = 0;
        const dessiner = () => {
          const {clientWidth: l, clientHeight: h} = element;
          if (h > 0 && l / h !== aspect) {
            aspect = l / h;
            camera.aspect = aspect;
            cadrer();
          }
          scene.environment = partage.environnement;
          rendreSur(partage, element, contexte, scene, camera, 1.5);
        };

        // La boucle : elle ne tourne qu’en lecture, à l’écran, onglet affiché.
        let enLecture = !reduire.current;
        let visible = true;
        // À l’arrêt sans avoir tourné : la porte à mi-course, pour qu’on voie
        // qu’elle coulisse.
        let temps = enLecture ? 0 : FERMEE + COURSE / 2;
        let precedent: number | null = null;
        let image = 0;
        const tourne = () => enLecture && visible && !document.hidden;
        const boucle = (t: number) => {
          image = 0;
          if (!tourne()) {
            precedent = null;
            return;
          }
          if (precedent !== null) temps += Math.min((t - precedent) / 1000, 0.1);
          precedent = t;
          poser(partOuverte(temps));
          dessiner();
          image = requestAnimationFrame(boucle);
        };
        const relancer = () => {
          if (tourne() && !image) image = requestAnimationFrame(boucle);
        };
        commande.current = (lire) => {
          enLecture = lire;
          relancer();
        };
        const surVisibilite = () => {
          precedent = null;
          relancer();
        };
        document.addEventListener('visibilitychange', surVisibilite);
        const observateurEcran = new IntersectionObserver(([entree]) => {
          visible = entree.isIntersecting;
          precedent = null;
          relancer();
        });
        observateurEcran.observe(element);
        const redessiner = () => {
          poser(partOuverte(temps));
          dessiner();
        };
        const observateurTaille = new ResizeObserver(redessiner);
        observateurTaille.observe(element);
        vues.add(redessiner);
        redessiner();
        setEtat(null);
        relancer();

        nettoyer = () => {
          if (image) cancelAnimationFrame(image);
          vues.delete(redessiner);
          document.removeEventListener('visibilitychange', surVisibilite);
          observateurEcran.disconnect();
          observateurTaille.disconnect();
          scene.clear();
        };
      } catch {
        if (!abandon) setEtat('L’animation n’a pas pu être chargée.');
      }
    })();

    return () => {
      abandon = true;
      commande.current = () => {};
      nettoyer();
    };
  }, [url]);

  useEffect(() => {
    commande.current(lecture);
  }, [lecture]);

  return (
    <div className={styles.animation}>
      <canvas
        ref={canevas}
        className={`${styles.canevas} ${etat ? '' : styles.pret}`}
        role="img"
        aria-label="La porte posée sur un mur de pierre : le vantail glisse vers la zone de rangement, puis revient fermer le passage."
      />
      {etat && <div className={styles.etat}>{etat}</div>}
      {!etat && (
        <button
          type="button"
          className={styles.lecture}
          onClick={() => setLecture((l) => !l)}
          aria-pressed={lecture}
          title={lecture ? 'Mettre l’animation en pause' : 'Lancer l’animation'}>
          <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
            {lecture ? (
              <path d="M4 3h3v10H4zM9 3h3v10H9z" fill="currentColor" />
            ) : (
              <path d="M5 3l8 5-8 5z" fill="currentColor" />
            )}
          </svg>
          <span>{lecture ? 'Pause' : 'Lecture'}</span>
        </button>
      )}
    </div>
  );
}

// --- Vue à manipuler ---------------------------------------------------------

function Vue({url}: {url: string}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const [etat, setEtat] = useState<string | null>('Chargement de la vue 3D…');
  const recentrer = useRef<() => void>(() => {});

  useEffect(() => {
    const element = canevas.current;
    const contexte = element?.getContext('2d');
    if (!element || !contexte) return undefined;
    let abandon = false;
    let nettoyer = () => {};

    (async () => {
      try {
        const [partage, {porte}] = await Promise.all([renduPartage(), copierPorte(url)]);
        if (abandon) return;
        const {THREE} = partage;
        const {OrbitControls} = await import('three/examples/jsm/controls/OrbitControls.js');
        if (abandon) return;

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0xe9edf1);
        scene.environmentIntensity = 0.6;
        scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7f70, 1.2));
        const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
        scene.add(soleil, soleil.target, porte);

        // Vue du côté protégé (le mécanisme), un peu de haut et de biais.
        const boite = new THREE.Box3().setFromObject(porte);
        const centre = boite.getCenter(new THREE.Vector3());
        const taille = boite.getSize(new THREE.Vector3()).length();
        soleil.target.position.copy(centre);
        soleil.position.copy(centre).add(new THREE.Vector3(0.5, 1, 0.7).multiplyScalar(taille));
        const camera = new THREE.PerspectiveCamera(35, 1, taille / 100, taille * 100);
        camera.position.copy(centre).add(new THREE.Vector3(0.45, 0.35, 1.1).multiplyScalar(taille));

        const controles = new OrbitControls(camera, element);
        controles.target.copy(centre);
        controles.minDistance = taille * 0.25;
        controles.maxDistance = taille * 4;
        controles.update();
        controles.saveState();
        // La molette ne zoome qu’une fois la vue prise en main : sinon elle
        // fait défiler la page, qui passe par-dessus la vue.
        controles.enableZoom = false;
        const prendre = () => {
          controles.enableZoom = true;
        };
        const lacher = () => {
          controles.enableZoom = false;
        };
        element.addEventListener('pointerdown', prendre);
        element.addEventListener('pointerleave', lacher);

        const dessiner = () => {
          scene.environment = partage.environnement;
          rendreSur(partage, element, contexte, scene, camera, 2);
        };
        controles.addEventListener('change', dessiner);
        recentrer.current = () => {
          controles.reset();
          dessiner();
        };
        const observateur = new ResizeObserver(dessiner);
        observateur.observe(element);
        vues.add(dessiner);
        setEtat(null);
        dessiner();

        nettoyer = () => {
          vues.delete(dessiner);
          observateur.disconnect();
          element.removeEventListener('pointerdown', prendre);
          element.removeEventListener('pointerleave', lacher);
          controles.dispose();
          scene.clear();
        };
      } catch {
        if (!abandon) setEtat('La vue 3D n’a pas pu être chargée.');
      }
    })();

    return () => {
      abandon = true;
      nettoyer();
    };
  }, [url]);

  return (
    <div className={styles.vue}>
      <canvas
        ref={canevas}
        className={`${styles.canevas} ${etat ? '' : styles.pret}`}
        role="img"
        aria-label="Vue 3D de la porte. Glisser pour la tourner ; cliquer puis molette, ou pincer, pour zoomer."
      />
      {etat && <div className={styles.etat}>{etat}</div>}
      {!etat && (
        <>
          <p className={styles.aide}>Glisser pour tourner · cliquer puis molette, ou pincer, pour zoomer</p>
          <button type="button" className={styles.recentrer} onClick={() => recentrer.current()}>
            Recentrer
          </button>
        </>
      )}
    </div>
  );
}

type Props = {
  /** Le .glb de la porte sous static/, ex. « /porte/porte-350x450.glb ». */
  src: string;
};

/** La porte sur son mur, qui s’ouvre et se ferme en boucle. */
export function AnimationPorte({src}: Props): ReactNode {
  const url = useBaseUrl(src);
  return (
    <BrowserOnly fallback={<div className={styles.animation} />}>{() => <Animation url={url} />}</BrowserOnly>
  );
}

/** La porte seule, à tourner et à zoomer. */
export function VuePorte({src}: Props): ReactNode {
  const url = useBaseUrl(src);
  return <BrowserOnly fallback={<div className={styles.vue} />}>{() => <Vue url={url} />}</BrowserOnly>;
}
