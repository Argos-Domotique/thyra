/**
 * Les petites vues 3D de la notice « Monter la porte » : sous l’image de
 * chaque sous-étape, une vue par pièce et par article de visserie cités,
 * affichée d’emblée, qui se tourne à la souris (ticket #26).
 *
 * Toutes ces vues partagent **un seul contexte WebGL** pour la page : un
 * rendu three.js hors de l’écran dessine la scène d’une vue, puis l’image est
 * recopiée sur le canevas 2D de la vue. Les navigateurs limitent le nombre de
 * contextes WebGL d’une page (une quinzaine) : une vue par canevas WebGL en
 * perdrait au fil des sous-étapes. Chaque .glb n’est lu qu’une fois
 * (`chargerGlbUneFois`) et ses nœuds sont copiés, géométrie et matériaux
 * partagés. Rien ne tourne seul : une vue ne se redessine qu’à sa taille
 * changée (onglet affiché, fenêtre redimensionnée) ou quand on la tourne ; une
 * vue cachée (onglet inactif) a une taille nulle et ne se dessine pas.
 */
import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';
import type {Texture, WebGLRenderer} from 'three';

import {chargerGlbUneFois} from './scene3D';
import styles from './vuePiece.module.css';

/** Les extras glTF d’un nœud (userData de three.js). */
export type Donnees = Record<string, unknown>;

type RenduPartage = {
  THREE: typeof import('three');
  renderer: WebGLRenderer;
  environnement: Texture;
};

// Les vues montées, à redessiner si le contexte WebGL est perdu puis rendu.
const vues = new Set<() => void>();
let rendu: Promise<RenduPartage> | null = null;

function eclairage(THREE: typeof import('three'), renderer: WebGLRenderer, RoomEnvironment: new () => import('three').Scene): Texture {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  return texture;
}

/** Le rendu three.js unique de la page, créé à la première vue. */
function renduPartage(): Promise<RenduPartage> {
  rendu ??= (async () => {
    const THREE = await import('three');
    const {RoomEnvironment} = await import('three/examples/jsm/environments/RoomEnvironment.js');
    const canevas = document.createElement('canvas');
    const renderer = new THREE.WebGLRenderer({canvas: canevas, antialias: true});
    renderer.setPixelRatio(1);
    const partage: RenduPartage = {THREE, renderer, environnement: eclairage(THREE, renderer, RoomEnvironment)};
    canevas.addEventListener('webglcontextlost', (e) => e.preventDefault());
    canevas.addEventListener('webglcontextrestored', () => {
      partage.environnement = eclairage(THREE, renderer, RoomEnvironment);
      vues.forEach((dessiner) => dessiner());
    });
    return partage;
  })();
  return rendu;
}

type Props = {
  /** Chemin du .glb sous static/, ex. « /porte/porte-350x450.glb ». */
  src: string;
  /** Le nœud à montrer, choisi sur ses extras : le premier qui convient. */
  garder: (donnees: Donnees) => boolean;
  /** Ce que montre la vue, pour les lecteurs d’écran. */
  titre: string;
};

function Vue({url, garder, titre}: Omit<Props, 'src'> & {url: string}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const [etat, setEtat] = useState<string | null>('Chargement…');

  useEffect(() => {
    const element = canevas.current;
    const contexte = element?.getContext('2d');
    if (!element || !contexte) return undefined;
    let abandon = false;
    let nettoyer = () => {};

    (async () => {
      try {
        const [partage, gltf] = await Promise.all([renduPartage(), chargerGlbUneFois(url)]);
        if (abandon) return;
        const {THREE, renderer} = partage;
        const {OrbitControls} = await import('three/examples/jsm/controls/OrbitControls.js');
        if (abandon) return;

        gltf.scene.updateMatrixWorld(true);
        const trouves: import('three').Object3D[] = [];
        gltf.scene.traverse((n) => {
          if ((n as {isMesh?: boolean}).isMesh && garder(n.userData ?? {})) trouves.push(n);
        });
        const noeud = trouves[0];
        if (!noeud) {
          setEtat('Pas de vue 3D pour cette pièce.');
          return;
        }

        const scene = new THREE.Scene();
        scene.background = new THREE.Color(0xe4edf4);
        scene.environmentIntensity = 0.6;
        scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7f70, 1.2));
        const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
        soleil.position.set(1, 2, 1.5);
        scene.add(soleil);
        // Une copie (géométrie et matériaux partagés), orientée comme posée.
        const copie = noeud.clone();
        noeud.matrixWorld.decompose(copie.position, copie.quaternion, copie.scale);
        scene.add(copie);

        // Recul calé sur la sphère qui l’entoure : la pièce reste entière dans
        // la vue quel que soit le sens où on la tourne.
        const camera = new THREE.PerspectiveCamera(35, 1, 0.001, 100);
        const sphere = new THREE.Box3().setFromObject(copie).getBoundingSphere(new THREE.Sphere());
        const rayon = sphere.radius || 0.005;
        const recul = (rayon / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2))) * 1.05;
        const direction = new THREE.Vector3(0.55, 0.4, 0.75).normalize();
        camera.position.copy(sphere.center).addScaledVector(direction, recul);
        camera.near = recul / 100;
        camera.far = recul * 100;

        // Tourner seulement : la molette fait défiler la page, pas la vue.
        const controles = new OrbitControls(camera, element);
        controles.enableZoom = false;
        controles.enablePan = false;
        controles.target.copy(sphere.center);
        controles.update();

        const dessiner = () => {
          const {clientWidth: l, clientHeight: h} = element;
          if (l === 0 || h === 0 || partage.renderer.getContext().isContextLost()) return;
          const ratio = Math.min(window.devicePixelRatio || 1, 2);
          const largeur = Math.round(l * ratio);
          const hauteur = Math.round(h * ratio);
          if (element.width !== largeur || element.height !== hauteur) {
            element.width = largeur;
            element.height = hauteur;
          }
          const taillePartagee = renderer.getSize(new THREE.Vector2());
          if (taillePartagee.x !== largeur || taillePartagee.y !== hauteur) {
            renderer.setSize(largeur, hauteur, false);
          }
          camera.aspect = l / h;
          camera.updateProjectionMatrix();
          scene.environment = partage.environnement;
          renderer.render(scene, camera);
          // Recopié tout de suite, avant que le navigateur n’efface le tampon.
          contexte.drawImage(renderer.domElement, 0, 0, largeur, hauteur, 0, 0, largeur, hauteur);
        };
        controles.addEventListener('change', dessiner);
        const observateur = new ResizeObserver(dessiner);
        observateur.observe(element);
        vues.add(dessiner);
        setEtat(null);
        dessiner();

        nettoyer = () => {
          vues.delete(dessiner);
          observateur.disconnect();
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
    // garder suit la pièce de la vue : la vue se remonte (key) pour une autre pièce.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url]);

  return (
    <div className={styles.cadre}>
      <canvas
        ref={canevas}
        className={styles.canevas}
        role="img"
        aria-label={`Vue 3D : ${titre}. Glisser pour la tourner.`}
        title="Glisser pour tourner"
      />
      {etat && <div className={styles.etat}>{etat}</div>}
    </div>
  );
}

/** Une pièce (ou un article) seule en 3D, dans une petite vue qui se tourne à la souris. */
export default function VuePiece({src, ...reste}: Props): ReactNode {
  const url = useBaseUrl(src);
  return (
    <BrowserOnly fallback={<div className={styles.cadre} />}>{() => <Vue url={url} {...reste} />}</BrowserOnly>
  );
}
