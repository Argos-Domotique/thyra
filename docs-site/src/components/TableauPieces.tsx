import type {ReactNode} from 'react';
import {useCsv, type Ligne} from './csv';
import styles from './tableauPieces.module.css';

type Props = {
  /** Chemin du CSV sous static/, ex. « /porte/pieces-350x450.csv ». */
  src: string;
};

// Valeur de montant_eur d’une ligne sans prix (modele/porte/chiffrage.py).
const SANS_PRIX = 'sans prix';

type Colonne = {cle: string; titre: string; nombre?: boolean; rendu?: (l: Ligne) => ReactNode};

const achat = (l: Ligne) => (l.quantite_achat ? `${l.quantite_achat} ${l.unite_achat}` : '');
const euros = (valeur: string) => (valeur && valeur !== SANS_PRIX ? `${valeur} €` : valeur);

// Colonnes du CSV (csv_chiffrage) et leur titre.
const COLONNES: Colonne[] = [
  {cle: 'groupe', titre: 'Groupe'},
  {cle: 'designation', titre: 'Pièce'},
  {cle: 'article', titre: 'Article'},
  {cle: 'longueur_mm', titre: 'Longueur (mm)', nombre: true},
  {cle: 'quantite', titre: 'Qté', nombre: true},
  {cle: 'achat', titre: 'Achat (chutes comprises)', nombre: true, rendu: achat},
  {cle: 'reference', titre: 'Référence'},
  {cle: 'prix', titre: 'P.U.', nombre: true, rendu: (l) => euros(l.prix_unitaire_eur)},
  {cle: 'montant', titre: 'Montant', nombre: true, rendu: (l) => euros(l.montant_eur)},
];

function date(iso: string): string {
  const [a, m, j] = iso.split('-');
  return a && m && j ? `${j}/${m}/${a}` : iso;
}

/**
 * La liste des pièces chiffrée d’un préréglage, lue dans le CSV que génère le
 * modèle : le total daté du relevé de prix le plus ancien, puis le tableau,
 * replié. Une ligne sans prix est surlignée, et le total se dit partiel.
 */
export default function TableauPieces({src}: Props): ReactNode {
  const lignes = useCsv(src);
  if (lignes === 'erreur') return <p>La liste des pièces n’a pas pu être chargée.</p>;
  if (!lignes) return <p>Chargement de la liste des pièces…</p>;
  const total = lignes.find((l) => l.groupe === 'Total');
  const pieces = lignes.filter((l) => l.groupe !== 'Total');
  return (
    <>
      {total && (
        <p className={styles.total}>
          {total.designation} : {euros(total.montant_eur)} TTC — prix relevés au plus tôt le{' '}
          {date(total.date_releve)}.
        </p>
      )}
      <details>
        <summary>Les {pieces.length} lignes de la liste</summary>
        <div className={styles.defilement}>
          <table>
            <thead>
              <tr>
                {COLONNES.map((c) => (
                  <th key={c.cle}>{c.titre}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pieces.map((l, i) => (
                <tr key={i} className={l.montant_eur === SANS_PRIX ? styles.sansPrix : undefined}>
                  {COLONNES.map((c) => (
                    <td key={c.cle} className={c.nombre ? styles.nombre : undefined}>
                      {c.rendu ? c.rendu(l) : l[c.cle]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}
