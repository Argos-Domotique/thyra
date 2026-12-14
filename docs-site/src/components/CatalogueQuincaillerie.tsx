import {useState, type ReactNode} from 'react';
import fiches from '@site/static/porte/catalogue.json';
import Apercu3D from './Apercu3D';
import stylesApercu from './apercu3D.module.css';
import styles from './catalogueQuincaillerie.module.css';

// Les fiches sont écrites par modele/generer.py (modele/porte/catalogue.py) ;
// le modèle 3D de chacune est un nœud de catalogue.glb, ses extras la fiche.
type Fiche = (typeof fiches)[number];
const MODELES = '/porte/catalogue.glb';

function Article({f, onVoir}: {f: Fiche; onVoir: () => void}): ReactNode {
  return (
    <section id={`fiche-${f.reference}`} className={styles.fiche}>
      <header className={styles.entete}>
        <h3 className={styles.titre}>{f.designation}</h3>
        <code>{f.reference}</code>
        <button type="button" className={stylesApercu.bouton} onClick={onVoir}>
          Voir en 3D
        </button>
      </header>
      <dl className={styles.champs}>
        <dt>Cotes</dt>
        <dd>
          <ul className={styles.cotes}>
            {f.cotes.map((c) => (
              <li key={c.cote}>
                {c.cote} : {c.valeur}
              </li>
            ))}
          </ul>
        </dd>
        <dt>Matière</dt>
        <dd>{f.matiere}</dd>
        <dt>Norme</dt>
        <dd>{f.norme}</dd>
        <dt>Pour le chercher ailleurs</dt>
        <dd>
          <code>{f.recherche}</code>
        </dd>
        <dt>Article cité</dt>
        <dd>
          {f.lien ? (
            <a href={f.lien} target="_blank" rel="noopener noreferrer">
              {f.article}
            </a>
          ) : (
            f.article
          )}
          {f.conditionnement && <> — vendu par {f.conditionnement}</>}
          {f.vendeur && <> ({f.vendeur})</>}
        </dd>
      </dl>
    </section>
  );
}

/**
 * Le catalogue de quincaillerie : une fiche par article de la liste d’achat
 * (cotes, matière, norme, mots pour le chercher ailleurs, article cité), à
 * l’ancre « #fiche-<repère> » que donne le tableau Quincaillerie ; « Voir en
 * 3D » ouvre son modèle.
 */
export default function CatalogueQuincaillerie(): ReactNode {
  const [choix, setChoix] = useState<Fiche | null>(null);
  return (
    <>
      {fiches.map((f) => (
        <Article key={f.reference} f={f} onVoir={() => setChoix(f)} />
      ))}
      {choix && (
        <Apercu3D
          src={MODELES}
          titre={choix.designation}
          garder={(d) => d.reference === choix.reference}
          onFermer={() => setChoix(null)}>
          <dl className={stylesApercu.fiche}>
            <dt>Repère</dt>
            <dd>
              <code>{choix.reference}</code>
            </dd>
            {choix.cotes.map((c) => (
              <div key={c.cote}>
                <dt>{c.cote}</dt>
                <dd>{c.valeur}</dd>
              </div>
            ))}
            <dt>Matière</dt>
            <dd>{choix.matiere}</dd>
            <dt>Norme</dt>
            <dd>{choix.norme}</dd>
          </dl>
        </Apercu3D>
      )}
    </>
  );
}
