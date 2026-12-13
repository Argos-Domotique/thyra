import type {ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import cartes from '@site/static/porte/cartes-comparees.json';
import fabrication from '@site/static/electronique/fabrication/fabrication.json';
import styles from './carteElectronique.module.css';

// cartes-comparees.json est écrit par modele/generer.py (porte/comparaison.py),
// fabrication.json par electronique/generer.py.

type Comparaison = (typeof cartes.comparaison)[number];

const euros = (x: number) =>
  `${x.toLocaleString('fr-FR', {minimumFractionDigits: 0, maximumFractionDigits: 0})} €`;
const date = (iso: string) => iso.split('-').reverse().join('/');
const portes = (n: number) => (n === 1 ? 'une porte' : 'trois portes');

/** Les deux façons côte à côte : prix pour une et trois portes, travail, outils. */
export function ComparerCartes(): ReactNode {
  const prix = (c: Comparaison, facon: 'main' | 'commandee') => (
    <td>
      <strong>≈ {euros(c.cartes_eur[facon])}</strong>
      {facon === 'commandee' && ' + port'}
    </td>
  );
  return (
    <>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th />
              <th>Câblées à la main</th>
              <th>Commandées toutes faites</th>
            </tr>
          </thead>
          <tbody>
            {cartes.comparaison.map((c) => (
              <tr key={c.portes}>
                <th>Les cartes, pour {portes(c.portes)}</th>
                {prix(c, 'main')}
                {prix(c, 'commandee')}
              </tr>
            ))}
            {cartes.comparaison.map((c) =>
              Object.entries(c.total_eur).map(([nom, t]) => (
                <tr key={`${c.portes} ${nom}`}>
                  <th>
                    Toutes les pièces, {portes(c.portes)} {nom.replace(/ /g, '\u00a0')}
                  </th>
                  <td>≈ {euros(t.main)}</td>
                  <td>≈ {euros(t.commandee)} + port</td>
                </tr>
              )),
            )}
            <tr>
              <th>Le travail qui reste</th>
              <td>Percer, souder une soixantaine de pièces, relier leurs trous au dos par des fils, tout contrôler.</td>
              <td>Souder six supercondensateurs et un bornier (14 soudures), enficher l’ESP32 et la pile, contrôler.</td>
            </tr>
            <tr>
              <th>La charge de la réserve</th>
              <td>Une cellule après l’autre.</td>
              <td>Les six ensemble, surveillées au multimètre.</td>
            </tr>
            <tr>
              <th>Les outils</th>
              <td>Fer à souder, étain, pince à dénuder, multimètre, perceuse, scie.</td>
              <td>Fer à souder, étain, pince à dénuder, multimètre.</td>
            </tr>
            <tr>
              <th>Déjà essayées ?</th>
              <td>Non.</td>
              <td>Non : ni commandées, ni essayées.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>
        Prix TTC. Cartes à commander : devis calculé le {date(cartes.releve_le)} depuis les tarifs publiés du
        fabricant, TVA et forfait de douane compris. Le port vers la France n’est pas connu. Le prix pour trois portes suppose une seule commande : en
        essayer une d’abord en fait deux, donc environ deux fois le prix pour une porte. Outillage non compris. Articles de la version à
        la main : prix relevés à partir du {date(cartes.prix_des_cartes_a_la_main_releves_le)}, port non compris.
      </p>
    </>
  );
}

const CIRCUITS: Record<string, string> = {principale: 'Carte principale', reserve: 'Carte de la réserve'};

/** Le devis poste par poste, ce qui est estimé et ce que personne ne publie. */
export function DevisCartes(): ReactNode {
  const [une, trois] = cartes.comparaison;
  const montant = (x: number | null) =>
    x === null ? 'non connu' : `${x.toLocaleString('fr-FR', {minimumFractionDigits: 2})} €`;
  return (
    <>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th>Poste</th>
              <th>Une porte ({une.cartes_equipees} cartes de chaque)</th>
              <th>Trois portes ({trois.cartes_equipees} cartes de chaque)</th>
              <th>D’où vient le prix</th>
            </tr>
          </thead>
          <tbody>
            {une.devis.postes.map((p, i) => (
              <tr key={`${p.circuit} ${p.poste}`}>
                <td>
                  {CIRCUITS[p.circuit]} : {p.poste.replace(/ de \d+ cartes$/, '').replace(/^./, (x) => x.toLowerCase())}
                </td>
                <td className={styles.nombre}>{montant(p.eur)}</td>
                <td className={styles.nombre}>{montant(trois.devis.postes[i].eur)}</td>
                <td>{p.nature}</td>
              </tr>
            ))}
            <tr>
              <td>TVA (20 %)</td>
              <td className={styles.nombre}>{montant(une.devis.tva_eur)}</td>
              <td className={styles.nombre}>{montant(trois.devis.tva_eur)}</td>
              <td>calculée</td>
            </tr>
            <tr>
              <td>Douane et frais de traitement européens</td>
              <td className={styles.nombre}>{montant(une.devis.douane_eur)}</td>
              <td className={styles.nombre}>{montant(trois.devis.douane_eur)}</td>
              <td>publié ; compté pour deux articles</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>Non connus, à lire avant de payer :</p>
      <ul>
        {cartes.non_connus.map((n) => (
          <li key={n.quoi}>
            <strong>{n.quoi}</strong> : {n.note}.
          </li>
        ))}
      </ul>
      <p>1 € = {cartes.euro_en_dollars.toLocaleString('fr-FR')} $. « Estimé » : le fabricant ne publie pas ce prix.</p>
    </>
  );
}

const ROLES = [
  ['gerbers.zip', 'le dessin du circuit (Gerber)'],
  ['composants.csv', 'la liste des composants (BOM)'],
  ['positions.csv', 'leur place sur la carte (CPL)'],
];

/** Les trois fichiers de chaque carte, à envoyer au fabricant. */
export function FichiersCartes(): ReactNode {
  const base = useBaseUrl('/electronique/fabrication/');
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            <th>Fichier</th>
            {fabrication.circuits.map((c) => (
              <th key={c.nom}>
                {c.remplace} ({c.largeur_mm} × {c.hauteur_mm} mm)
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROLES.map(([fin, role]) => (
            <tr key={fin}>
              <td>{role}</td>
              {fabrication.circuits.map((c) => {
                const fichier = c.fichiers.find((f) => f.endsWith(fin));
                return (
                  <td key={c.nom}>
                    <a href={`${base}${fichier}`} download>
                      {fichier}
                    </a>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
