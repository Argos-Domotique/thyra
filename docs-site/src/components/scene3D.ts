/**
 * La scène de la vue 3D (Vue3D), copiée d’alektor : la scène three.js éclairée, la caméra,
 * les contrôles (glisser pour tourner, molette pour zoomer, clic droit pour
 * déplacer), le rendu à la demande qui suit la taille du canevas, le chargement
 * d’un .glb et le cadrage d’un objet. three.js n’est importé qu’à l’appel :
 * le rendu côté serveur de Docusaurus n’en voit rien.
 */
import type {Object3D, PerspectiveCamera, Scene, Texture, WebGLRenderer} from 'three';
import type {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import type {GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js';

export type Scene3D = {
  THREE: typeof import('three');
  renderer: WebGLRenderer;
  scene: Scene;
  camera: PerspectiveCamera;
  controles: OrbitControls;
  /** Rend une image (la scène ne se redessine qu’à la demande). */
  dessiner: () => void;
  /** Recale le rendu et la caméra sur la taille du canevas, puis dessine. */
  ajuster: () => void;
  /** Libère le rendu, les contrôles et l’observateur de taille. */
  nettoyer: () => void;
};

/** Une scène sur le canevas : fond clair, lumière d’environnement douce (une
 *  pièce neutre floutée éclaire chaque face et donne un reflet aux métaux :
 *  sans elle, l’acier sort noir) et ciel/sol, caméra et contrôles. */
export async function ouvrirScene(element: HTMLCanvasElement): Promise<Scene3D> {
  const THREE = await import('three');
  const {OrbitControls} = await import('three/examples/jsm/controls/OrbitControls.js');
  const {RoomEnvironment} = await import('three/examples/jsm/environments/RoomEnvironment.js');

  const renderer = new THREE.WebGLRenderer({canvas: element, antialias: true});
  renderer.setPixelRatio(window.devicePixelRatio);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xe4edf4);
  const camera = new THREE.PerspectiveCamera(40, 1, 0.005, 200);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const environnement: Texture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  scene.environment = environnement;
  scene.environmentIntensity = 0.6;
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7f70, 1.2));

  const controles = new OrbitControls(camera, element);
  const dessiner = () => renderer.render(scene, camera);
  controles.addEventListener('change', dessiner);

  const ajuster = () => {
    const {clientWidth: l, clientHeight: h} = element;
    if (l === 0 || h === 0) return;
    renderer.setSize(l, h, false);
    camera.aspect = l / h;
    camera.updateProjectionMatrix();
    dessiner();
  };
  const observateur = new ResizeObserver(ajuster);
  observateur.observe(element);

  const nettoyer = () => {
    observateur.disconnect();
    controles.dispose();
    environnement.dispose();
    renderer.dispose();
  };
  return {THREE, renderer, scene, camera, controles, dessiner, ajuster, nettoyer};
}

/** Un glTF binaire (.glb), lu par le chargeur de three.js. */
export async function chargerGlb(src: string): Promise<GLTF> {
  const {GLTFLoader} = await import('three/examples/jsm/loaders/GLTFLoader.js');
  return new GLTFLoader().loadAsync(src);
}

// Un .glb n’est lu qu’une fois par page, quelle que soit la vue qui le
// demande : les vues en copient les nœuds (géométrie et matériaux partagés)
// sans toucher au fichier chargé.
const fichiers = new Map<string, Promise<GLTF>>();

/** Le .glb lu une seule fois par page (relu après un échec). */
export function chargerGlbUneFois(url: string): Promise<GLTF> {
  let promesse = fichiers.get(url);
  if (!promesse) {
    promesse = chargerGlb(url);
    promesse.catch(() => fichiers.delete(url));
    fichiers.set(url, promesse);
  }
  return promesse;
}

/** Les extras glTF d’un nœud (userData de three.js). */
export type Donnees = Record<string, unknown>;

/** Une copie (géométrie et matériaux partagés), orientée comme posée, du
 *  premier maillage que `garder` choisit sur ses extras ; null s’il n’y en a
 *  pas. Le fichier chargé reste intact pour la vue suivante. */
export function copierNoeud(gltf: GLTF, garder: (donnees: Donnees) => boolean): Object3D | null {
  gltf.scene.updateMatrixWorld(true);
  const trouves: Object3D[] = [];
  gltf.scene.traverse((n) => {
    if ((n as {isMesh?: boolean}).isMesh && garder(n.userData ?? {})) trouves.push(n);
  });
  const noeud = trouves[0];
  if (!noeud) return null;
  const copie = noeud.clone();
  noeud.matrixWorld.decompose(copie.position, copie.quaternion, copie.scale);
  return copie;
}

/** Vise le centre de l’objet et recule la caméra de `recul` fois sa taille
 *  dans la direction donnée (depuis le centre). Rend le centre et la taille
 *  (diagonale de la boîte englobante). */
export function cadrer(
  {THREE, camera, controles}: Scene3D,
  objet: Object3D,
  direction: [number, number, number],
  recul = 1,
): {centre: InstanceType<typeof THREE.Vector3>; taille: number} {
  const boite = new THREE.Box3().setFromObject(objet);
  const centre = boite.getCenter(new THREE.Vector3());
  const taille = boite.getSize(new THREE.Vector3()).length();
  controles.target.copy(centre);
  camera.position
    .copy(centre)
    .add(new THREE.Vector3(...direction).multiplyScalar(taille * recul));
  camera.near = taille / 100;
  camera.far = taille * 100;
  camera.updateProjectionMatrix();
  controles.update();
  return {centre, taille};
}
