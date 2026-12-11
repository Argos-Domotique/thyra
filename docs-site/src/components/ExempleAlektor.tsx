import type {ReactNode} from 'react';
import exemple from '@site/src/data/exemple-alektor.json';
import publie from '@site/static/api/contrat.json';
import fiche350 from '@site/static/porte/integration-350x450.json';
import fiche400 from '@site/static/porte/integration-400x500.json';
import styles from './carteElectronique.module.css';

// L’exemple (src/data/exemple-alektor.json) ne recopie rien : les titres des réglages
// viennent du contrat (api/generer.py), l’encombrement et la consommation des fiches
// d’intégration (modele/generer.py). api/tests/test_exemple_alektor.py le vérifie.

type Fiche = typeof fiche350;
type Charge = {puissance_W: number; courant_A: number};
type Valeur = {nom: string; titre: string};
type Reglage = {nom: string; titre: string; type: string; registre: number; valeurs?: Valeur[]; unite?: string};
type Porte = (typeof exemple.portes)[number];

const FICHES: Record<string, Fiche> = {[fiche350.prereglage]: fiche350, [fiche400.prereglage]: fiche400};
const REGLAGES = publie.contrat.reglages as Reglage[];
const PORTES: Porte[] = exemple.portes;

const nombre = (x: number, chiffres = 1) => x.toLocaleString('fr-FR', {maximumFractionDigits: chiffres});
const charge = (c: Charge) => `${nombre(c.puissance_W, 2)} W (${nombre(c.courant_A, 2)} A)`;
const fiche = (p: Porte) => FICHES[p.prereglage];

function Defilement({children}: {children: ReactNode}): ReactNode {
  return <div className={styles.defilement}>{children}</div>;
}

/** Les quatre micro-interrupteurs, du 1 au 4 : adresse = valeur binaire + 1. */
function interrupteurs(adresse: number): string {
  const valeur = adresse - 1;
  return [0, 1, 2, 3].map((bit) => `${bit + 1} ${valeur & (1 << bit) ? 'ON' : 'OFF'}`).join(', ');
}

/** Les trois portes : préréglage, côté de rangement, adresse et encombrement. */
export function TableauPortes(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Porte</th>
            <th>Préréglage</th>
            <th>Côté de rangement</th>
            <th>Adresse Modbus</th>
            <th>Micro-interrupteurs</th>
            <th>Longueur du cadre</th>
          </tr>
        </thead>
        <tbody>
          {PORTES.map((p) => (
            <tr key={p.nom}>
              <td>
                <strong>{p.nom}</strong>
                <br />
                {p.role}
              </td>
              <td>{p.prereglage}</td>
              <td>
                {p.cote_rangement}
                <br />
                <em>{p.pourquoi_cote}</em>
              </td>
              <td>{p.adresse}</td>
              <td>{interrupteurs(p.adresse)}</td>
              <td>{nombre(fiche(p).cadre.longueur_mm)} mm</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

function valeur(r: Reglage, v: unknown): ReactNode {
  if (typeof v === 'boolean') return v ? 'oui' : 'non';
  const titre = r.valeurs?.find((x) => x.nom === v)?.titre;
  return (
    <>
      {titre ?? String(v)}
      {r.unite ? ` ${r.unite}` : ''} (<code>{String(v)}</code>)
    </>
  );
}

/** Les réglages de chaque porte, nommés comme dans le contrat. */
export function TableauReglages(): ReactNode {
  const noms = Array.from(new Set(PORTES.flatMap((p) => Object.keys(p.reglages))));
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Réglage</th>
            {PORTES.map((p) => (
              <th key={p.nom}>{p.nom}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {noms.map((nom) => {
            const r = REGLAGES.find((x) => x.nom === nom)!;
            return (
              <tr key={nom}>
                <td>
                  {r.titre}
                  <br />
                  <code>{r.nom}</code>, registre {r.registre}
                </td>
                {PORTES.map((p) => (
                  <td key={p.nom}>{valeur(r, (p.reglages as Record<string, unknown>)[nom])}</td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </Defilement>
  );
}

type Cle = 'pic' | 'mouvement' | 'veille' | 'recharge';
const CHARGES: {cle: Cle; titre: string}[] = [
  {cle: 'veille', titre: 'Veille'},
  {cle: 'mouvement', titre: 'Mouvement'},
  {cle: 'recharge', titre: 'Recharge'},
  {cle: 'pic', titre: 'Pic'},
];

/** La consommation de chaque porte sur le 12 V, reprise des fiches, et celle des trois. */
export function TableauConsommation(): ReactNode {
  const total = (cle: Cle): Charge =>
    PORTES.reduce(
      (s, p) => ({
        puissance_W: s.puissance_W + fiche(p).consommation[cle].puissance_W,
        courant_A: s.courant_A + fiche(p).consommation[cle].courant_A,
      }),
      {puissance_W: 0, courant_A: 0},
    );
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Sur le 12 V</th>
            {PORTES.map((p) => (
              <th key={p.nom}>{p.nom}</th>
            ))}
            <th>Les trois portes</th>
          </tr>
        </thead>
        <tbody>
          {CHARGES.map(({cle, titre}) => (
            <tr key={cle}>
              <td>{titre}</td>
              {PORTES.map((p) => (
                <td key={p.nom}>{charge(fiche(p).consommation[cle])}</td>
              ))}
              <td>
                <strong>{charge(total(cle))}</strong>
              </td>
            </tr>
          ))}
          <tr>
            <td>Première charge de la réserve</td>
            {PORTES.map((p) => (
              <td key={p.nom}>{nombre(fiche(p).consommation.premiere_charge_s / 60)} min</td>
            ))}
            <td>en même temps</td>
          </tr>
        </tbody>
      </table>
    </Defilement>
  );
}

/** D’où viennent ces consommations (la note des fiches). */
export function NoteConsommation(): ReactNode {
  return <em>{fiche350.consommation.note}</em>;
}

/** L’intervalle d’interrogation de l’exemple, en secondes. */
export const interrogation = exemple.interrogation_s;
