import {useState, type ReactNode} from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import cartes from '@site/static/porte/cartes-comparees.json';
import tutoriel from './commanderCartes.json';
import notice from './noticeMontage.module.css';
import styles from './commanderPasAPas.module.css';

// Le texte, les réglages et les montants relevés sont dans commanderCartes.json ;
// les captures du site du fabricant, sous static/img/commande/.

type Ecran = {
  titre: string;
  sur_le_site: boolean;
  verifie: boolean;
  image?: string;
  alt?: string;
  texte?: string;
  bloc?: string;
  gestes?: string[];
  notes?: string[];
  reglages?: string[][];
  mots?: string[][];
};
type Etape = {titre: string; ecrans: Ecran[]};

const ETAPES = tutoriel.etapes as Etape[];
const PAGES = ETAPES.flatMap((e, i) => e.ecrans.map((ecran, j) => ({etape: e, numero: i + 1, ecran, rang: j + 1})));

const date = (iso: string) => iso.split('-').reverse().join('/');
const euros = (x: number) =>
  `${x.toLocaleString('fr-FR', {minimumFractionDigits: 2, maximumFractionDigits: 2})} €`;

/** Le texte du JSON : **gras**, `fichier` et [lien](adresse). */
function Texte({children}: {children: string}): ReactNode {
  return children.split(/(\*\*.+?\*\*|`.+?`|\[.+?\]\(.+?\))/).map((bout, i) => {
    if (bout.startsWith('**')) return <strong key={i}>{bout.slice(2, -2)}</strong>;
    if (bout.startsWith('`')) return <code key={i}>{bout.slice(1, -1)}</code>;
    const lien = /^\[(.+)\]\((.+)\)$/.exec(bout);
    return lien ? (
      <Link key={i} to={lien[2]}>
        {lien[1]}
      </Link>
    ) : (
      bout
    );
  });
}

const devis = cartes.comparaison[0].devis.commandee;
const supercondensateurs = devis.postes
  .filter((p) => /supercondensateurs/.test(p.poste))
  .reduce((t, p) => t + p.eur, 0);

/** Ce qu’une porte coûtera, d’après le devis de la page. */
function Budget(): ReactNode {
  return (
    <p>
      Budget pour une porte : environ <strong>{euros(cartes.comparaison[0].cartes_eur.commandee)}</strong>, TVA et port
      compris, dont {euros(supercondensateurs)} hors taxes de supercondensateurs, payés à part. C’est notre devis du{' '}
      {date(cartes.releve_le)} ; l’étape 8 le compare au prix du site.
    </p>
  );
}

/** Le panier relevé sur le site, poste par poste, contre le même panier du devis. */
function Comparaison(): ReactNode {
  const {paiements} = tutoriel.releve;
  // Les supercondensateurs s’achètent à part : ils ne sont pas dans ce panier.
  const marchandise = devis.marchandise_eur - supercondensateurs;
  const taux = devis.tva_eur / devis.marchandise_eur;
  const port = devis.port_eur / (1 + taux);
  const tva = (marchandise + port) * taux;
  const enEuros = (usd: number) => euros(usd / cartes.euro_en_dollars);
  const lignes: [string, string, (p: (typeof paiements)[number]) => number][] = [
    ['Les cartes (Merchandise Total)', euros(marchandise), (p) => p.marchandise_usd],
    ['Port, hors TVA (Shipping Estimate)', euros(port), (p) => p.port_usd],
    ['TVA (Value-Added Tax)', euros(tva), (p) => p.tva_usd],
    ['Douane : frais européens (Union Handling Fee)', 'non connus', (p) => p.frais_europeens_usd],
    ['Avance des taxes (Disbursement Fee)', 'non connue', (p) => p.avance_usd],
    ['Total à payer (Grand Total)', euros(marchandise + port + tva), (p) => p.total_usd],
  ];
  return (
    <>
      <h4>Le prix du site, comparé au devis de cette page</h4>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th>Deux cartes de chaque, sans supercondensateurs</th>
              <th>Devis du {date(cartes.releve_le)}</th>
              {paiements.map((p) => (
                <th key={p.transporteur}>
                  Site, {p.transporteur}, le {date(tutoriel.releve.date)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lignes.map(([nom, prevu, lire]) => (
              <tr key={nom}>
                <td>{nom}</td>
                <td className={styles.nombre}>{prevu}</td>
                {paiements.map((p) => (
                  <td key={p.transporteur} className={styles.nombre}>
                    {enEuros(lire(p))} ({lire(p).toLocaleString('fr-FR', {minimumFractionDigits: 2})} $)
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Lu juste avant de payer, une adresse en France enregistrée. Le site n’ajoutait aucun droit de douane à ce
        panier, seulement les frais européens. 1 € = {cartes.euro_en_dollars.toLocaleString('fr-FR')} $.
      </p>
    </>
  );
}

const BLOCS: Record<string, () => ReactNode> = {budget: Budget, comparaison: Comparaison};

function Capture({image, alt}: {image: string; alt: string}): ReactNode {
  const src = useBaseUrl(`/img/commande/${image}.webp`);
  return (
    <figure className={styles.capture}>
      <a href={src} target="_blank" rel="noopener" title="Agrandir la capture">
        <img className={notice.image} src={src} alt={alt} />
      </a>
      <figcaption>
        Capture du site de JLCPCB, le {date(tutoriel.captures_du)}. Cliquer pour agrandir.
      </figcaption>
    </figure>
  );
}

function VueEcran({ecran}: {ecran: Ecran}): ReactNode {
  const Bloc = ecran.bloc ? BLOCS[ecran.bloc] : undefined;
  return (
    <>
      {!ecran.verifie && (
        <p className={styles.nonVerifie}>
          <strong>Non vérifié</strong> : nous n’avons rien payé, donc pas vu cette partie se dérouler.
        </p>
      )}
      {ecran.texte && (
        <p>
          <Texte>{ecran.texte}</Texte>
        </p>
      )}
      {ecran.image && <Capture image={ecran.image} alt={ecran.alt ?? ''} />}
      {ecran.gestes && (
        <ol className={notice.consignes}>
          {ecran.gestes.map((g) => (
            <li key={g}>
              <Texte>{g}</Texte>
            </li>
          ))}
        </ol>
      )}
      {ecran.notes && (
        <ul className={notice.consignes}>
          {ecran.notes.map((n) => (
            <li key={n}>
              <Texte>{n}</Texte>
            </li>
          ))}
        </ul>
      )}
      {Bloc && <Bloc />}
      {ecran.reglages && (
        <>
          <h4>Chaque réglage de cet écran</h4>
          <div className={styles.defilement}>
            <table>
              <thead>
                <tr>
                  <th>Réglage</th>
                  <th>Que mettre</th>
                  <th>Ce que c’est</th>
                </tr>
              </thead>
              <tbody>
                {ecran.reglages.map(([nom, valeur, sens]) => (
                  <tr key={nom}>
                    <td>{nom}</td>
                    <td>{valeur.startsWith('Ne pas toucher') ? valeur : <strong>{valeur}</strong>}</td>
                    <td>{sens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {ecran.mots && (
        <details>
          <summary>Les mots de cet écran, expliqués</summary>
          <dl className={styles.mots}>
            {ecran.mots.map(([mot, sens]) => (
              <div key={mot}>
                <dt>{mot}</dt>
                <dd>{sens}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </>
  );
}

/**
 * Commander les cartes, un écran à la fois, comme la notice « Monter la
 * porte » : la barre est au-dessus, les boutons ne bougent pas d’un écran à
 * l’autre. La liste déroulante mène droit à une étape, pour s’y remettre.
 */
export default function CommanderPasAPas(): ReactNode {
  const [indice, setIndice] = useState(0);
  const {etape, numero, ecran, rang} = PAGES[indice];
  const derniere = PAGES.length - 1;
  const aller = (pas: number) => setIndice((i) => Math.min(derniere, Math.max(0, i + pas)));
  return (
    <div>
      <nav className={notice.navigation} aria-label="Étapes de la commande">
        <button
          type="button"
          className="button button--secondary"
          aria-label="Écran précédent"
          disabled={indice <= 0}
          onClick={() => aller(-1)}>
          ‹ Précédent
        </button>
        <span className={notice.position} aria-live="polite">
          Étape {numero} sur {ETAPES.length} · {rang}/{etape.ecrans.length}
        </span>
        <button
          type="button"
          className="button button--primary"
          aria-label="Écran suivant"
          disabled={indice >= derniere}
          onClick={() => aller(1)}>
          Suivant ›
        </button>
      </nav>
      <label className={styles.choix}>
        Aller à l’étape{' '}
        <select
          value={numero}
          onChange={(e) => setIndice(PAGES.findIndex((p) => p.numero === Number(e.target.value)))}>
          {ETAPES.map((e, i) => (
            <option key={e.titre} value={i + 1}>
              {i + 1}. {e.titre}
            </option>
          ))}
        </select>
      </label>
      <section className={notice.etape}>
        <h3 className={notice.titre}>
          <span className={notice.numero}>{numero}</span> {etape.titre}
        </h3>
        <p className={notice.sousTitre}>{ecran.titre}</p>
        {/* La clé referme « Les mots de cet écran » en changeant d’écran. */}
        <VueEcran key={indice} ecran={ecran} />
      </section>
    </div>
  );
}
