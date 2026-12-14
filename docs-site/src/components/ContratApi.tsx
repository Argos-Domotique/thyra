import type {ReactNode} from 'react';
import publie from '@site/static/api/contrat.json';
import openapi from '@site/static/api/openapi.json';
import styles from './carteElectronique.module.css';

// contrat.json et openapi.json sont écrits par api/generer.py depuis api/contrat.yaml.

const {contrat, registres} = publie;

type Valeur = {nom: string; code: number; titre: string; description?: string; exige_coordonnees?: boolean};
type Element = {
  nom: string;
  titre: string;
  description: string;
  type?: string;
  unite?: string;
  min?: number;
  max?: number;
  usine?: unknown;
  facultatif?: boolean;
  lecture_seule?: boolean;
  exige_coordonnees?: boolean;
  valeurs?: Valeur[];
};

function Defilement({children}: {children: ReactNode}): ReactNode {
  return <div className={styles.defilement}>{children}</div>;
}

const nombre = (x: number) => x.toLocaleString('fr-FR', {maximumFractionDigits: 6});

function bornes(e: Element): string {
  if (e.min === undefined || e.max === undefined) return '';
  return `${nombre(e.min)} à ${nombre(e.max)}${e.unite ? ` ${e.unite}` : ''}`;
}

function usine(e: Element): ReactNode {
  if (e.lecture_seule) return <em>lecture seule</em>;
  if (!('usine' in e)) return <em>aucune</em>;
  const v = e.usine;
  if (v === null) return <em>absente</em>;
  if (typeof v === 'boolean') return v ? 'oui' : 'non';
  if (typeof v === 'number') return `${nombre(v)}${e.unite ? ` ${e.unite}` : ''}`;
  const valeur = e.valeurs?.find((x) => x.nom === v);
  return valeur ? valeur.titre : String(v);
}

function valeursPossibles(e: Element): ReactNode {
  if (e.valeurs) {
    return (
      <ul>
        {e.valeurs.map((v) => (
          <li key={v.nom}>
            <code>{v.nom}</code> : {v.titre}
            {v.exige_coordonnees && <em> (exige des coordonnées)</em>}
            {v.description && <> — {v.description}</>}
          </li>
        ))}
      </ul>
    );
  }
  if (e.type === 'booleen') return 'oui ou non' + (e.exige_coordonnees ? ' (oui exige des coordonnées)' : '');
  if (e.type === 'horodatage') return 'date et heure, UTC';
  return bornes(e);
}

/** Les quatre valeurs de l’état principal. */
export function EtatPrincipal(): ReactNode {
  return (
    <table>
      <thead>
        <tr>
          <th>Valeur</th>
          <th>Code Modbus</th>
          <th>Signification</th>
        </tr>
      </thead>
      <tbody>
        {contrat.etat_principal.valeurs.map((v) => (
          <tr key={v.nom}>
            <td>
              <strong>{v.titre}</strong> (<code>{v.nom}</code>)
            </td>
            <td className={styles.nombre}>{v.code}</td>
            <td>{v.description}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Les défauts, leur bit Modbus et s’ils sont verrouillés. */
export function Defauts(): ReactNode {
  return (
    <table>
      <thead>
        <tr>
          <th>Défaut</th>
          <th>Bit</th>
          <th>Verrouillé</th>
          <th>Quand</th>
        </tr>
      </thead>
      <tbody>
        {contrat.defauts.map((d) => (
          <tr key={d.nom}>
            <td>
              <strong>{d.titre}</strong> (<code>{d.nom}</code>)
            </td>
            <td className={styles.nombre}>{d.code - 1}</td>
            <td>{d.verrouille ? 'oui' : 'non'}</td>
            <td>{d.description}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Les commandes et leur bobine Modbus. */
export function Commandes(): ReactNode {
  return (
    <table>
      <thead>
        <tr>
          <th>Commande</th>
          <th>Bobine</th>
          <th>Route HTTP</th>
          <th>Effet</th>
        </tr>
      </thead>
      <tbody>
        {contrat.commandes.map((e) => (
          <tr key={e.nom}>
            <td>
              <strong>{e.titre}</strong>
            </td>
            <td className={styles.nombre}>{e.bobine}</td>
            <td>
              <code>POST /commandes/{e.nom}</code>
            </td>
            <td>{e.description}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TableElements({elements}: {elements: Element[]}): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Élément</th>
            <th>Valeurs</th>
            <th>Usine</th>
            <th>Rôle</th>
          </tr>
        </thead>
        <tbody>
          {elements.map((e) => (
            <tr key={e.nom}>
              <td>
                <strong>{e.titre}</strong>
                <br />
                <code>{e.nom}</code>
                {e.facultatif && <em> (facultatif)</em>}
              </td>
              <td>{valeursPossibles(e)}</td>
              <td>{usine(e)}</td>
              <td>{e.description}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les mesures et le suivi des événements (lecture seule). */
export function Mesures(): ReactNode {
  return <TableElements elements={[...contrat.mesures, ...contrat.suivi] as Element[]} />;
}

/** Les réglages et leurs valeurs d’usine. */
export function Reglages(): ReactNode {
  return <TableElements elements={contrat.reglages as Element[]} />;
}

const TITRES_TABLES: Record<string, string> = {
  entree: 'Registres d’entrée (fonction 04, lecture)',
  maintien: 'Registres de maintien (fonctions 03, 06 et 16, lecture et écriture)',
  bobine: 'Bobines (fonction 05, écriture)',
};

/** La table des registres Modbus, par table. */
export function RegistresModbus(): ReactNode {
  return (
    <>
      {Object.entries(TITRES_TABLES).map(([table, titre]) => (
        <div key={table}>
          <h3>{titre}</h3>
          <Defilement>
            <table>
              <thead>
                <tr>
                  <th>Adresse</th>
                  <th>Nom</th>
                  <th>Format</th>
                  <th>Valeurs</th>
                  <th>Absente</th>
                  <th>Usine</th>
                </tr>
              </thead>
              <tbody>
                {registres
                  .filter((r) => r.table === table)
                  .map((r) => (
                    <tr key={r.nom}>
                      <td className={styles.nombre}>
                        {r.mots === 2 ? `${r.adresse}–${r.adresse + 1}` : r.adresse}
                      </td>
                      <td>
                        {r.titre}
                        <br />
                        <code>{r.nom}</code>
                      </td>
                      <td>
                        {r.format}
                        {r.echelle !== 1 && ` × ${nombre(r.echelle)}`}
                        {r.unite && ` (${r.unite})`}
                      </td>
                      <td>{r.valeurs}</td>
                      <td className={styles.nombre}>{r.absente ?? ''}</td>
                      <td className={styles.nombre}>{r.usine ?? ''}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </Defilement>
        </div>
      ))}
    </>
  );
}

const METHODES = ['get', 'post', 'put', 'patch'] as const;

/** Les routes de l’OpenAPI (toutes exigent la clé). */
export function RoutesHttp(): ReactNode {
  const paths = openapi.paths as Record<string, Partial<Record<(typeof METHODES)[number], {summary: string}>>>;
  const routes = Object.entries(paths).flatMap(([route, ops]) =>
    METHODES.filter((m) => ops[m]).map((m) => ({route, methode: m.toUpperCase(), resume: ops[m]!.summary})),
  );
  return (
    <table>
      <thead>
        <tr>
          <th>Route</th>
          <th>Rôle</th>
        </tr>
      </thead>
      <tbody>
        {routes.map((r) => (
          <tr key={`${r.methode} ${r.route}`}>
            <td>
              <code>
                {r.methode} {r.route}
              </code>
            </td>
            <td>{r.resume}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Les paramètres de chaque transport, lus dans le contrat. */
export const transports = contrat.transports;
export const versionContrat = contrat.version;
