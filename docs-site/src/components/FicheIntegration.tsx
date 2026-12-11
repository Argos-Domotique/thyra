import type {ReactNode} from 'react';
import fiche350 from '@site/static/porte/integration-350x450.json';
import fiche400 from '@site/static/porte/integration-400x500.json';
import styles from './carteElectronique.module.css';

// Les fiches sont écrites par modele/generer.py (modele/porte/fiche.py).
const FICHES = [fiche350, fiche400];
type Fiche = (typeof FICHES)[number];
type Boite = Fiche['encombrement']['fermee'];
type Charge = {puissance_W: number; courant_A: number};

const nombre = (x: number, chiffres = 1) => x.toLocaleString('fr-FR', {maximumFractionDigits: chiffres});
const mm = (x: number) => `${nombre(x)} mm`;
const dimensions = (b: Boite) =>
  `${nombre(b.x_max_mm - b.x_min_mm)} × ${nombre(b.y_max_mm - b.y_min_mm)} × ${nombre(b.z_max_mm - b.z_min_mm)} mm`;
const etendue = (b: Boite) =>
  `x ${nombre(b.x_min_mm)} à ${nombre(b.x_max_mm)}, y ${nombre(b.y_min_mm)} à ${nombre(b.y_max_mm)}, ` +
  `z ${nombre(b.z_min_mm)} à ${nombre(b.z_max_mm)}`;
const charge = (c: Charge) => `${nombre(c.puissance_W, 2)} W (${nombre(c.courant_A, 2)} A)`;
const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString('fr-FR', {dateStyle: 'long'}) : '');

type Ligne = {titre: string; valeur: (f: Fiche) => ReactNode};

const LIGNES: Ligne[] = [
  {titre: 'Encombrement fermée (x × y × z)', valeur: (f) => dimensions(f.encombrement.fermee)},
  {titre: 'Étendue fermée', valeur: (f) => etendue(f.encombrement.fermee)},
  {titre: 'Encombrement ouverte (x × y × z)', valeur: (f) => dimensions(f.encombrement.ouverte)},
  {titre: 'Étendue ouverte', valeur: (f) => etendue(f.encombrement.ouverte)},
  {titre: 'Longueur du cadre', valeur: (f) => mm(f.cadre.longueur_mm)},
  {
    titre: 'Trous de fixation (x, z)',
    valeur: (f) =>
      `${f.trous_fixation.length} × Ø ${nombre(f.trous_fixation[0].diametre_mm)} : ` +
      f.trous_fixation.map((t) => `(${nombre(t.x_mm)}, ${nombre(t.z_mm)})`).join(', '),
  },
  {
    titre: 'Entrée du câble',
    valeur: (f) =>
      `presse-étoupe ${f.entree_cable.presse_etoupe} ${f.entree_cable.sens}, en x ${nombre(f.entree_cable.x_mm)}, ` +
      `y ${nombre(f.entree_cable.y_mm)}, z ${nombre(f.entree_cable.z_mm)}`,
  },
  {titre: 'Masse (majorée)', valeur: (f) => `${nombre(f.masse_kg, 2)} kg`},
  {titre: 'Consommation : pic', valeur: (f) => charge(f.consommation.pic)},
  {titre: 'Consommation : mouvement', valeur: (f) => charge(f.consommation.mouvement)},
  {titre: 'Consommation : veille', valeur: (f) => charge(f.consommation.veille)},
  {titre: 'Consommation : recharge', valeur: (f) => charge(f.consommation.recharge)},
  {
    titre: 'Prix total',
    valeur: (f) =>
      `${nombre(f.prix.total_eur, 2)} €${f.prix.lignes_sans_prix ? ' (partiel)' : ''}, prix du ${date(f.prix.date_releve)}`,
  },
  {titre: 'Outillage (hors total)', valeur: (f) => `${nombre(f.prix.outillage_eur, 2)} €`},
];

/** Les fiches d’intégration des préréglages, côte à côte. */
export function TableauFiches(): ReactNode {
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            <th />
            {FICHES.map((f) => (
              <th key={f.prereglage}>{f.prereglage}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {LIGNES.map((l) => (
            <tr key={l.titre}>
              <td>{l.titre}</td>
              {FICHES.map((f) => (
                <td key={f.prereglage}>{l.valeur(f)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Ce que la fiche dit de ses consommations (d’où elles viennent). */
export function NoteConsommation(): ReactNode {
  return <em>{fiche350.consommation.note}</em>;
}

/** Les conducteurs du câble, tels que les donne la fiche (le bornier du schéma). */
export function Conducteurs(): ReactNode {
  return <>{fiche350.entree_cable.conducteurs.join(', ')}</>;
}
