import {useEffect, useRef, useState, type ReactNode} from 'react';
import BrowserOnly from '@docusaurus/BrowserOnly';
import {useBaseUrlUtils} from '@docusaurus/useBaseUrl';

import {cadrer, chargerGlb, ouvrirScene} from './scene3D';
import styles from './vue3D.module.css';

/** Un préréglage et son glTF binaire sous static/, ex. « /porte/porte-350x450.glb ». */
export type Prereglage = {nom: string; src: string};

type Props = {prereglages: Prereglage[]};

// nom : celui du nœud three.js, unique ; libelle : celui du glTF, avec ses
// espaces (le chargeur les remplace par « _ » dans le nom du nœud).
type Groupe = {nom: string; libelle: string; visible: boolean};

/**
 * Vue 3D de la porte, à faire tourner (glisser), zoomer (molette) et déplacer
 * (clic droit). Le choix du préréglage, au-dessus, recharge la vue. Chaque
 * nœud racine du glTF est un groupe (Cadre, Guidage, Vantail, Capot, Boîtier…) que
 * l’on affiche ou masque. Inspirée de la vue 3D d’alektor (docs-site), réduite :
 * ni sélection de pièce, ni étapes de montage, ni terrain.
 */
function Visionneuse({prereglages}: {prereglages: {nom: string; url: string}[]}): ReactNode {
  const canevas = useRef<HTMLCanvasElement>(null);
  const racines = useRef(new Map<string, {visible: boolean}>());
  const rendre = useRef<() => void>(() => {});
  const [choix, setChoix] = useState(0);
  const [groupes, setGroupes] = useState<Groupe[]>([]);
  const [etat, setEtat] = useState<string | null>('Chargement de la vue 3D…');
  const url = prereglages[choix]?.url;

  useEffect(() => {
    const element = canevas.current;
    if (!element || !url) return undefined;
    let abandon = false;
    let nettoyer = () => {};
    setEtat('Chargement de la vue 3D…');

    (async () => {
      const vue = await ouvrirScene(element);
      if (abandon) {
        vue.nettoyer();
        return;
      }
      nettoyer = vue.nettoyer;
      const {THREE, scene, dessiner, ajuster} = vue;
      const soleil = new THREE.DirectionalLight(0xfff4e0, 1.6);
      scene.add(soleil, soleil.target);
      rendre.current = dessiner;
      try {
        const gltf = await chargerGlb(url);
        if (abandon) return;
        scene.add(gltf.scene);
        // Les masquages en cours suivent d’un préréglage à l’autre.
        const masques = new Set(groupes.filter((g) => !g.visible).map((g) => g.libelle));
        const libelle = (n: {name: string}) => {
          const indice = gltf.parser.associations.get(n as never)?.nodes;
          return (indice !== undefined && gltf.parser.json.nodes?.[indice]?.name) || n.name;
        };
        racines.current = new Map(gltf.scene.children.map((n) => [n.name, n]));
        setGroupes(
          gltf.scene.children.map((n) => {
            n.visible = !masques.has(libelle(n));
            return {nom: n.name, libelle: libelle(n), visible: n.visible};
          }),
        );
        // Vue du côté protégé (le mécanisme), un peu de haut et de biais.
        const {centre, taille} = cadrer(vue, gltf.scene, [0.45, 0.35, 1.1]);
        soleil.target.position.copy(centre);
        soleil.position.copy(centre).add(new THREE.Vector3(0.5, 1, 0.7).multiplyScalar(taille));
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
    // Les groupes ne sont lus qu’au chargement d’un préréglage.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url]);

  const basculer = (nom: string) => {
    const groupe = groupes.find((g) => g.nom === nom);
    if (!groupe) return;
    const visible = !groupe.visible;
    const noeud = racines.current.get(nom);
    if (noeud) noeud.visible = visible;
    setGroupes((avant) => avant.map((g) => (g.nom === nom ? {...g, visible} : g)));
    requestAnimationFrame(() => rendre.current());
  };

  return (
    <div className={styles.vue}>
      <fieldset className={styles.prereglages}>
        <legend>Préréglage</legend>
        {prereglages.map((p, i) => (
          <label key={p.nom}>
            <input
              type="radio"
              name="prereglage"
              checked={i === choix}
              onChange={() => setChoix(i)}
            />
            {p.nom}
          </label>
        ))}
      </fieldset>
      <div className={styles.cadre}>
        <canvas
          ref={canevas}
          key={url}
          className={styles.canevas}
          aria-label={`Vue 3D de la porte ${prereglages[choix]?.nom ?? ''}`}
        />
        {groupes.length > 0 && (
          <fieldset className={styles.groupes}>
            {groupes.map((g) => (
              <label key={g.nom}>
                <input type="checkbox" checked={g.visible} onChange={() => basculer(g.nom)} />
                {g.libelle}
              </label>
            ))}
          </fieldset>
        )}
        {etat && <div className={styles.etat}>{etat}</div>}
      </div>
    </div>
  );
}

export default function Vue3D({prereglages}: Props): ReactNode {
  const {withBaseUrl} = useBaseUrlUtils();
  const urls = prereglages.map((p) => ({nom: p.nom, url: withBaseUrl(p.src)}));
  return (
    <BrowserOnly fallback={<div className={styles.cadre} />}>
      {() => <Visionneuse prereglages={urls} />}
    </BrowserOnly>
  );
}
