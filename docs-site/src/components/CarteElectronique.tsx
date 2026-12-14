import type {ReactNode} from 'react';
import carte from '@site/static/electronique/modules.json';
import styles from './carteElectronique.module.css';

// modules.json est écrit par electronique/generer.py depuis electronique/carte.py.

const nombre = (x: number, chiffres = 2) =>
  x.toLocaleString('fr-FR', {maximumFractionDigits: chiffres});

function Defilement({children}: {children: ReactNode}): ReactNode {
  return <div className={styles.defilement}>{children}</div>;
}

/** Les modules du commerce de la carte, leur rôle et leur consommation annoncée. */
export function ListeModules(): ReactNode {
  return (
    <Defilement>
      <table>
        <thead>
          <tr>
            <th>Réf.</th>
            <th>Module</th>
            <th>Rôle</th>
            <th>Rail</th>
            <th>Repos (mA)</th>
            <th>Mouvement (mA)</th>
            <th>Veille sur réserve (mA)</th>
          </tr>
        </thead>
        <tbody>
          {carte.modules.map((m) => (
            <tr key={m.reference}>
              <td>{m.reference}</td>
              <td>{m.module}</td>
              <td>
                {m.role}
                {m.note && <em> ({m.note})</em>}
              </td>
              <td>{m.consommation_annoncee.rail}</td>
              <td className={styles.nombre}>{nombre(m.consommation_annoncee.repos_mA, 3)}</td>
              <td className={styles.nombre}>{nombre(m.consommation_annoncee.mouvement_mA, 3)}</td>
              <td className={styles.nombre}>{nombre(m.consommation_annoncee.veille_mA, 3)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Defilement>
  );
}

/** Les quatre bornes du bornier. */
export function Bornier(): ReactNode {
  return (
    <table>
      <thead>
        <tr>
          <th>Borne</th>
          <th>Signal</th>
          <th>Rôle</th>
        </tr>
      </thead>
      <tbody>
        {carte.bornier.map((b) => (
          <tr key={b.borne}>
            <td className={styles.nombre}>{b.borne}</td>
            <td>{b.signal}</td>
            <td>{b.role}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Les broches GPIO de la DevKitC-1 : affectées, à éviter ou libres. */
export function BrochesEsp32(): ReactNode {
  const affectees = carte.broches_esp32.filter((b) => b.signal);
  const autres = carte.broches_esp32.filter((b) => !b.signal);
  return (
    <>
      <Defilement>
        <table>
          <thead>
            <tr>
              <th>Broche</th>
              <th>Connecteur</th>
              <th>Signal</th>
              <th>Usage</th>
            </tr>
          </thead>
          <tbody>
            {affectees.map((b) => (
              <tr key={b.broche}>
                <td>{b.broche}</td>
                <td>{b.connecteur}</td>
                <td>
                  <code>{b.signal}</code>
                </td>
                <td>{b.usage}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Defilement>
      <details>
        <summary>Les {autres.length} broches non affectées</summary>
        <ul>
          {autres.map((b) => (
            <li key={b.broche}>
              {b.broche} ({b.connecteur}) : {b.usage}
            </li>
          ))}
        </ul>
      </details>
    </>
  );
}

/** Le dimensionnement de la réserve, tel que le calcule electronique/bilan.py. */
export function Reserve(): ReactNode {
  const r = carte.reserve;
  return (
    <table>
      <tbody>
        <tr>
          <td>Banc</td>
          <td>
            {r.banc}, soit {nombre(r.capacite_F)} F, chargé à {nombre(r.tension_charge_V)} V, utile jusqu’à{' '}
            {nombre(r.tension_min_V)} V
          </td>
        </tr>
        <tr>
          <td>Énergie utile</td>
          <td className={styles.nombre}>½ C (V²charge − V²min) = {nombre(r.energie_utile_J, 0)} J</td>
        </tr>
        <tr>
          <td>Une fermeture</td>
          <td className={styles.nombre}>
            {nombre(r.puissance_mouvement_W)} W × {nombre(r.duree_course_max_s, 1)} s = {nombre(r.energie_fermeture_J, 0)}{' '}
            J
          </td>
        </tr>
        <tr>
          <td>24 h de veille</td>
          <td className={styles.nombre}>
            {nombre(r.puissance_veille_mW)} mW × 86 400 s = {nombre(r.energie_veille_24h_J, 0)} J
          </td>
        </tr>
        <tr>
          <td>Besoin, marge ×{r.marge}</td>
          <td className={styles.nombre}>
            {r.marge} × ({nombre(r.energie_fermeture_J, 0)} + {nombre(r.energie_veille_24h_J, 0)}) ={' '}
            {nombre(r.energie_besoin_J, 0)} J
          </td>
        </tr>
        <tr>
          <td>Recharge complète</td>
          <td className={styles.nombre}>
            à {nombre(r.courant_recharge_A)} A : {nombre(r.duree_recharge_s / 60, 1)} min
          </td>
        </tr>
      </tbody>
    </table>
  );
}

/** Ce que la porte tire sur son 12 V. */
export function Consommation12V(): ReactNode {
  const c = carte.consommation_12V;
  const lignes: [string, {puissance_W: number; courant_A: number}][] = [
    ['Repos (réserve pleine, Wi-Fi allumé)', c.repos],
    ['Mouvement', c.mouvement],
    ['Recharge de la réserve (pic)', c.recharge],
  ];
  return (
    <table>
      <thead>
        <tr>
          <th>Situation</th>
          <th>Puissance (W)</th>
          <th>Courant à 12 V (A)</th>
        </tr>
      </thead>
      <tbody>
        {lignes.map(([nom, v]) => (
          <tr key={nom}>
            <td>{nom}</td>
            <td className={styles.nombre}>{nombre(v.puissance_W)}</td>
            <td className={styles.nombre}>{nombre(v.courant_A)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** La limite de courant du DRV8871 et la force qu’elle permet. */
export function LimiteDeForce(): ReactNode {
  const f = carte.limite_de_force;
  return (
    <p>
      R3 = {nombre(f.r_ilim_kohm, 0)} kΩ : le DRV8871 limite le courant à {nombre(f.courant_limite_A)} A, soit ≈{' '}
      {nombre(f.force_au_calage_N, 0)} N au bord du vantail au calage, sous le plafond de {f.plafond_N} N.
    </p>
  );
}
