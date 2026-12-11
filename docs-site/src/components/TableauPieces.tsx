import type {ReactNode} from 'react';
import {useCsv, type Ligne} from './csv';
import styles from './tableauPieces.module.css';

type Props = {
  /** Chemin du CSV sous static/, ex. « /porte/pieces-350x450.csv ». */
  src: string;
};

// Valeurs du CSV (modele/porte/chiffrage.py).
const SANS_PRIX = 'sans prix';
const PIECES = 'Pièces';
const QUINCAILLERIE = 'Quincaillerie';
const OUTILLAGE = 'Outillage';
const CATEGORIES = [PIECES, QUINCAILLERIE, OUTILLAGE];
const SOUS_TOTAL = 'Sous-total';
const TOTAL = 'Total';

type Colonne = {cle: string; titre: string; nombre?: boolean; rendu?: (l: Ligne) => ReactNode};

const achat = (l: Ligne) => (l.quantite_achat ? `${l.quantite_achat} ${l.unite_achat}` : '');
const euros = (valeur: string) => (valeur && valeur !== SANS_PRIX ? `${valeur} €` : valeur);

function vendeur(l: Ligne): ReactNode {
  if (!l.lien) return l.signalement || '';
  return (
    <a href={l.lien} target="_blank" rel="noopener noreferrer">
      {l.type_fournisseur || 'Acheter'}
    </a>
  );
}

const ARTICLE: Colonne = {cle: 'article', titre: 'Article'};
// Le repère d’une ligne : sa référence, que cite la notice « Monter la porte ».
const REPERE: Colonne = {cle: 'reference', titre: 'Repère', rendu: (l) => <code>{l.reference}</code>};
const ACHAT: Colonne = {cle: 'achat', titre: 'Achat', nombre: true, rendu: achat};
const PU: Colonne = {cle: 'prix', titre: 'P.U.', nombre: true, rendu: (l) => euros(l.prix_unitaire_eur)};
const MONTANT: Colonne = {cle: 'montant', titre: 'Montant', nombre: true, rendu: (l) => euros(l.montant_eur)};
const LIEN: Colonne = {cle: 'lien', titre: 'Où l’acheter', rendu: vendeur};

// Les colonnes de chaque partie de la liste (csv_chiffrage).
const COLONNES: Record<string, Colonne[]> = {
  [PIECES]: [
    REPERE,
    {cle: 'groupe', titre: 'Groupe'},
    {cle: 'designation', titre: 'Pièce'},
    ARTICLE,
    {cle: 'longueur_mm', titre: 'Longueur (mm)', nombre: true},
    {cle: 'quantite', titre: 'Qté', nombre: true},
    {...ACHAT, titre: 'Achat (chutes comprises)'},
    PU,
    MONTANT,
    LIEN,
  ],
  [QUINCAILLERIE]: [
    REPERE,
    {cle: 'groupe', titre: 'Assemblages'},
    {cle: 'designation', titre: 'Usage'},
    ARTICLE,
    {cle: 'besoin', titre: 'Besoin', nombre: true, rendu: (l) => `${l.besoin} ${l.mesure}`},
    ACHAT,
    PU,
    MONTANT,
    LIEN,
  ],
  [OUTILLAGE]: [
    {cle: 'designation', titre: 'Usage'},
    ARTICLE,
    PU,
    LIEN,
  ],
};

const TITRES: Record<string, string> = {
  [PIECES]: 'Pièces',
  [QUINCAILLERIE]: 'Quincaillerie',
  [OUTILLAGE]: 'Outillage, à part (hors du prix d’une porte)',
};

function date(iso: string): string {
  const [a, m, j] = iso.split('-');
  return a && m && j ? `${j}/${m}/${a}` : iso;
}

function Tableau({lignes, colonnes}: {lignes: Ligne[]; colonnes: Colonne[]}): ReactNode {
  return (
    <div className={styles.defilement}>
      <table>
        <thead>
          <tr>
            {colonnes.map((c) => (
              <th key={c.cle}>{c.titre}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {lignes.map((l, i) => (
            <tr key={i} className={l.signalement ? styles.sansPrix : undefined}>
              {colonnes.map((c) => (
                <td key={c.cle} className={c.nombre ? styles.nombre : undefined}>
                  {c.rendu ? c.rendu(l) : l[c.cle]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * La liste d’achat d’un préréglage, lue dans le CSV que génère le modèle : le
 * total d’une porte (pièces et quincaillerie) daté du relevé de prix le plus
 * ancien et le prix de l’outillage à part, puis une partie repliée par
 * catégorie, chaque ligne avec le lien vers son vendeur. Une ligne sans prix ou
 * sans lien est surlignée ; le total se dit alors partiel ou le signale.
 */
export default function TableauPieces({src}: Props): ReactNode {
  const lignes = useCsv(src);
  if (lignes === 'erreur') return <p>La liste d’achat n’a pas pu être chargée.</p>;
  if (!lignes) return <p>Chargement de la liste d’achat…</p>;
  const total = lignes.find((l) => l.categorie === TOTAL);
  const sousTotal = (categorie: string) =>
    lignes.find((l) => l.categorie === SOUS_TOTAL && l.designation.startsWith(categorie));
  const outillage = sousTotal(OUTILLAGE);
  return (
    <>
      {total && (
        <p className={styles.total}>
          {total.designation} : {euros(total.montant_eur)} TTC pour une porte, pièces et
          quincaillerie — prix relevés au plus tôt le {date(total.date_releve)}.
          {outillage && <> Outillage, à part : {euros(outillage.montant_eur)} TTC.</>}
        </p>
      )}
      {CATEGORIES.map((categorie) => {
        const partie = lignes.filter((l) => l.categorie === categorie);
        if (!partie.length) return null;
        const somme = sousTotal(categorie);
        return (
          <details key={categorie}>
            <summary>
              {TITRES[categorie]} : {partie.length} ligne{partie.length > 1 ? 's' : ''}
              {somme && <>, {euros(somme.montant_eur)}</>}
            </summary>
            <Tableau lignes={partie} colonnes={COLONNES[categorie]} />
          </details>
        );
      })}
    </>
  );
}
