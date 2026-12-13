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

// Les trois façons (modele/porte/notice.py, FACONS), de la plus longue à la plus courte.
const FACONS = {main: 'Câblées à la main', nue: 'Circuits nus à souder', commandee: 'Commandées toutes faites'};
type Facon = keyof typeof FACONS;
const COLONNES = Object.keys(FACONS) as Facon[];

/** Les trois façons côte à côte : prix pour une et trois portes, travail, outils. */
export function ComparerCartes(): ReactNode {
  // Sans forfait de douane, le droit ordinaire n’est pas connu d’avance.
  const reste = (c: Comparaison, f: Facon) => (f !== 'main' && c.devis[f].douane_eur === null ? ' + douane' : '');
  return (
    <>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th />
              {COLONNES.map((f) => (
                <th key={f}>{FACONS[f]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {cartes.comparaison.map((c) => (
              <tr key={c.portes}>
                <th>Les cartes, pour {portes(c.portes)}</th>
                {COLONNES.map((f) => (
                  <td key={f}>
                    <strong>≈ {euros(c.cartes_eur[f])}</strong>
                    {reste(c, f)}
                  </td>
                ))}
              </tr>
            ))}
            {cartes.comparaison.map((c) =>
              Object.entries(c.total_eur).map(([nom, t]) => (
                <tr key={`${c.portes} ${nom}`}>
                  <th>
                    Toutes les pièces, {portes(c.portes)} {nom.replace(/ /g, '\u00a0')}
                  </th>
                  {COLONNES.map((f) => (
                    <td key={f}>
                      ≈ {euros(t[f])}
                      {reste(c, f)}
                    </td>
                  ))}
                </tr>
              )),
            )}
            <tr>
              <th>Le travail qui reste</th>
              <td>Percer, souder une soixantaine de pièces, relier leurs trous au dos par des fils, tout contrôler.</td>
              <td>Souder les mêmes pièces, chacune à sa place imprimée. Aucun fil entre elles. Contrôler.</td>
              <td>Rien à souder sur les cartes : enficher l’ESP32 et la pile, contrôler.</td>
            </tr>
            <tr>
              <th>La charge de la réserve</th>
              <td>Une cellule après l’autre.</td>
              <td>Une cellule après l’autre.</td>
              <td>Les six ensemble, surveillées au multimètre.</td>
            </tr>
            <tr>
              <th>Les outils</th>
              <td>Fer à souder, étain, pince à dénuder, multimètre, perceuse, scie.</td>
              <td>Fer à souder, étain, pince à dénuder, multimètre.</td>
              <td>Pince à dénuder, multimètre ; fer et étain pour les fils du moteur et du contact.</td>
            </tr>
            <tr>
              <th>L’attente</th>
              <td>Celle des vendeurs.</td>
              <td>Environ une semaine : 2 jours de fabrication, 2 à 4 jours ouvrés de port.</td>
              <td>Au moins dix jours : 6 jours d’assemblage et 2 à 4 jours ouvrés de port, une fois les supercondensateurs achetés.</td>
            </tr>
            <tr>
              <th>Déjà essayées ?</th>
              <td>Non.</td>
              <td>Non : ni commandés, ni essayés.</td>
              <td>Non : ni commandées, ni essayées.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>
        Prix TTC, pour les pièces qui changent d’une façon à l’autre. À commander : devis calculé le{' '}
        {date(cartes.releve_le)} depuis les tarifs du fabricant, avec la TVA, le port vers la France et, sous 150 € de
        marchandise, le forfait de douane. Le prix pour trois portes suppose une seule commande. Outillage non compris.
        Les autres articles : prix relevés à partir du {date(cartes.prix_des_cartes_a_la_main_releves_le)}, port non
        compris.
      </p>
    </>
  );
}

const CIRCUITS: Record<string, string> = {
  principale: 'Carte principale',
  reserve: 'Carte de la réserve',
  'nue-principale': 'Carte principale',
  'nue-reserve': 'Carte de la réserve',
};

/** Le devis d’une façon poste par poste, et ce que personne ne donne d’avance. */
export function DevisCartes({facon}: {facon: 'nue' | 'commandee'}): ReactNode {
  const [une, trois] = cartes.comparaison.map((c) => c.devis[facon]);
  const quoi = facon === 'nue' ? 'circuits' : 'cartes';
  const montant = (x: number | null) =>
    x === null ? 'non connu' : `${x.toLocaleString('fr-FR', {minimumFractionDigits: 2})} €`;
  return (
    <>
      <div className={styles.defilement}>
        <table>
          <thead>
            <tr>
              <th>Poste</th>
              <th>Une porte ({une.cartes} {quoi} de chaque)</th>
              <th>Trois portes ({trois.cartes} {quoi} de chaque)</th>
              <th>D’où vient le prix</th>
            </tr>
          </thead>
          <tbody>
            {une.postes.map((p, i) => (
              <tr key={`${p.circuit} ${p.poste}`}>
                <td>
                  {CIRCUITS[p.circuit]} : {p.poste.replace(/ de \d+ cartes$/, '').replace(/^\d+ supercond/, 'supercond').replace(/^./, (x) => x.toLowerCase())}
                </td>
                <td className={styles.nombre}>{montant(p.eur)}</td>
                <td className={styles.nombre}>{montant(trois.postes[i].eur)}</td>
                <td>{p.nature}</td>
              </tr>
            ))}
            <tr>
              <td>TVA (20 %)</td>
              <td className={styles.nombre}>{montant(une.tva_eur)}</td>
              <td className={styles.nombre}>{montant(trois.tva_eur)}</td>
              <td>calculée</td>
            </tr>
            <tr>
              <td>Douane et frais de traitement européens</td>
              <td className={styles.nombre}>{montant(une.douane_eur)}</td>
              <td className={styles.nombre}>{montant(trois.douane_eur)}</td>
              <td>forfait publié jusqu’à 150 € de marchandise ; compté pour deux articles</td>
            </tr>
            <tr>
              <td>Port vers la France, TVA comprise (DHL Express, DDP)</td>
              <td className={styles.nombre}>{montant(une.port_eur)}</td>
              <td className={styles.nombre}>{montant(trois.port_eur)}</td>
              <td>relevé pour un colis de {facon === 'nue' ? '0,33' : '1,80'} kg au plus</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p>Non connus, à lire avant de payer :</p>
      <ul>
        {cartes.non_connus.filter((n) => facon === 'commandee' || /^Frais/.test(n.quoi)).map((n) => (
          <li key={n.quoi}>
            <strong>{n.quoi}</strong> : {n.note}.
          </li>
        ))}
      </ul>
      <p>1 € = {cartes.euro_en_dollars.toLocaleString('fr-FR')} $. « Relevé » : lu sur le site du fabricant, nos fichiers déposés.</p>
    </>
  );
}

const ROLES = [
  ['gerbers.zip', 'le dessin du circuit (Gerber)'],
  ['composants.csv', 'la liste des composants (BOM)'],
  ['positions.csv', 'leur place sur la carte (CPL)'],
];

/** Les fichiers de chaque carte, à envoyer au fabricant : un seul pour un circuit nu, trois pour une carte équipée. */
export function FichiersCartes({facon}: {facon: 'nue' | 'commandee'}): ReactNode {
  const base = useBaseUrl('/electronique/fabrication/');
  const circuits: {nom: string; remplace: string; largeur_mm: number; hauteur_mm: number; fichiers: string[]}[] =
    facon === 'nue' ? fabrication.circuits_nus : fabrication.circuits;
  const roles = facon === 'nue' ? ROLES.slice(0, 1) : ROLES;
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            <th>Fichier</th>
            {circuits.map((c) => (
              <th key={c.nom}>
                {c.remplace} ({c.largeur_mm} × {c.hauteur_mm} mm)
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {roles.map(([fin, role]) => (
            <tr key={fin}>
              <td>{role}</td>
              {circuits.map((c) => {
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
