import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import useBaseUrl from '@docusaurus/useBaseUrl';
import type {Object3D} from 'three';
import type {GLTF} from 'three/examples/jsm/loaders/GLTFLoader.js';

import {cadrer, chargerGlb, ouvrirScene} from './scene3D';
import styles from './apercu3D.module.css';

/** Les extras glTF d’un nœud (userData de three.js). */
export type Donnees = Record<string, unknown>;

type Props = {
  /** Chemin du .glb sous static/, ex. « /porte/porte-350x450.glb ». */
  src: string;
  titre: string;
  /** Les nœuds à montrer, choisis sur leurs extras. */
  garder: (donnees: Donnees) => boolean;
  onFermer: () => void;
  /** La fiche, à côté de la vue. */
  children?: ReactNode;
};

// Un .glb n’est lu qu’une fois par page, quel que soit l’aperçu ouvert.
const fichiers = new Map<string, Promise<GLTF>>();
function charger(url: string): Promise<GLTF> {
  let promesse = fichiers.get(url);
  if (!promesse) {
    promesse = chargerGlb(url);
    promesse.catch(() => fichiers.delete(url));
    fichiers.set(url, promesse);
  }
  return promesse;
}

/** La vue tournante des nœuds gardés, seuls, à leur place relative. Elle
 *  tourne seule jusqu’au premier geste ; ensuite on la tourne (glisser), la
 *  zoome (molette) et la déplace (clic droit) comme la vue 3D. */
function Vue({url, garder}: {url: string; garder: Props['garder']}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const [etat, setEtat] = useState<string | null>('Chargement de la vue 3D…');

  useEffect(() => {
    const element = canevas.current;
    if (!element) return undefined;
    let abandon = false;
    let nettoyer = () => {};

    (async () => {
      const vue = await ouvrirScene(element);
      if (abandon) {
        vue.nettoyer();
        return;
      }
      const {THREE, renderer, scene, controles, ajuster} = vue;
      const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
      soleil.position.set(1, 2, 1.5);
      scene.add(soleil);
      nettoyer = () => {
        renderer.setAnimationLoop(null);
        vue.nettoyer();
      };
      try {
        const gltf = await charger(url);
        if (abandon) return;
        gltf.scene.updateMatrixWorld(true);
        const gardes: Object3D[] = [];
        gltf.scene.traverse((n) => {
          if ((n as {isMesh?: boolean}).isMesh && garder(n.userData ?? {})) gardes.push(n);
        });
        if (!gardes.length) {
          setEtat('Rien à montrer dans la vue 3D.');
          return;
        }
        // Des copies (géométrie et matériaux partagés) à leur place dans le
        // modèle : le fichier chargé reste intact pour l’aperçu suivant.
        const groupe = new THREE.Group();
        for (const n of gardes) {
          const copie = n.clone();
          n.matrixWorld.decompose(copie.position, copie.quaternion, copie.scale);
          groupe.add(copie);
        }
        scene.add(groupe);
        cadrer(vue, groupe, [0.55, 0.4, 0.75], 1.4);
        controles.autoRotate = true;
        controles.autoRotateSpeed = 3;
        renderer.setAnimationLoop(() => controles.update());
        controles.addEventListener('start', () => {
          controles.autoRotate = false;
          renderer.setAnimationLoop(null);
        });
        setEtat(null);
        ajuster();
      } catch {
        if (!abandon) setEtat('La vue 3D n’a pas pu être chargée.');
      }
    })();

    return () => {
      abandon = true;
      nettoyer();
    };
    // garder est choisi à l’ouverture : la fenêtre se remonte pour un autre choix.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url]);

  return (
    <div className={styles.cadre}>
      <canvas ref={canevas} className={styles.canevas} />
      {etat && <div className={styles.etat}>{etat}</div>}
    </div>
  );
}

function Fenetre({url, titre, garder, onFermer, children}: Omit<Props, 'src'> & {url: string}): ReactNode {
  const fenetre = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialogue = fenetre.current;
    if (dialogue && !dialogue.open) dialogue.showModal();
  }, []);
  return (
    <dialog
      ref={fenetre}
      className={styles.fenetre}
      aria-label={titre}
      onClose={onFermer}
      onClick={(e) => e.target === e.currentTarget && onFermer()}>
      <header className={styles.entete}>
        <h3 className={styles.titre}>{titre}</h3>
        <button type="button" className={styles.fermer} aria-label="Fermer" onClick={onFermer}>
          ×
        </button>
      </header>
      <div className={styles.contenu}>
        <Vue url={url} garder={garder} />
        {children}
      </div>
    </dialog>
  );
}

/**
 * Une fenêtre qui montre en 3D une partie d’un .glb : les nœuds que `garder`
 * choisit sur leurs extras (une pièce de la porte, un article du catalogue),
 * seuls, avec leur fiche à côté. Échap, la croix ou un clic hors de la
 * fenêtre la ferment.
 */
export default function Apercu3D({src, ...reste}: Props): ReactNode {
  const url = useBaseUrl(src);
  return <BrowserOnly>{() => <Fenetre url={url} {...reste} />}</BrowserOnly>;
}
