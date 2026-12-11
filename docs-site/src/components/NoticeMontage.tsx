import {useState, type ReactNode} from 'react';
import Tabs from '@theme/Tabs';
import TabItem from '@theme/TabItem';
import useBaseUrl from '@docusaurus/useBaseUrl';
import notice350 from '@site/static/porte/notice-350x450.json';
import notice400 from '@site/static/porte/notice-400x500.json';
import styles from './noticeMontage.module.css';

// Les notices sont écrites par modele/generer.py (modele/porte/notice.py), avec
// une image SVG par sous-étape à côté d’elles sous static/porte/.
const NOTICES = [notice350, notice400];
type Notice = (typeof NOTICES)[number];
type Etape = Notice['etapes'][number];
type SousEtape = Etape['sous_etapes'][number];
type Quincaillerie = SousEtape['quincaillerie'][number];
type PieceEtape = {
  designation: string;
  section: string;
  quantite: number;
  references?: string[];
  fournie_avec?: string;
};

const nombre = (x: number) => x.toLocaleString('fr-FR', {maximumFractionDigits: 3});
const suffixe = (n: Notice) => n.prereglage.replace(' × ', 'x');

function Onglets({contenu}: {contenu: (n: Notice) => ReactNode}): ReactNode {
  return (
    <Tabs>
      {NOTICES.map((n) => (
        <TabItem key={n.prereglage} value={suffixe(n)} label={n.prereglage}>
          {contenu(n)}
        </TabItem>
      ))}
    </Tabs>
  );
}

function Repere({reference}: {reference: string}): ReactNode {
  return <code>{reference}</code>;
}

function quantite(q: Quincaillerie): string {
  if (q.mesure === 'u') return `${q.quantite}`;
  const metres = q.quantite as number;
  return metres < 1 ? `${nombre(Math.round(metres * 1000))} mm` : `${nombre(metres)} m`;
}

function PiecesEtape({pieces}: {pieces: PieceEtape[]}): ReactNode {
  if (!pieces.length) return null;
  return (
    <table>
      <thead>
        <tr>
          <th>Pièce</th>
          <th>Qté</th>
          <th>Repère</th>
        </tr>
      </thead>
      <tbody>
        {pieces.map((p) => (
          <tr key={`${p.designation} ${p.section}`}>
            <td>
              {p.designation} <span className={styles.section}>({p.section})</span>
            </td>
            <td className={styles.nombre}>{p.quantite}</td>
            <td>
              {p.fournie_avec ? (
                <>fourni avec « {p.fournie_avec} »</>
              ) : (
                (p.references ?? []).map((r, i) => (
                  <span key={r}>
                    {i > 0 && ', '}
                    <Repere reference={r} />
                  </span>
                ))
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function QuincaillerieEtape({lignes}: {lignes: Quincaillerie[]}): ReactNode {
  if (!lignes.length) return null;
  return (
    <table>
      <thead>
        <tr>
          <th>Visserie et collage</th>
          <th>Qté</th>
          <th>Repère</th>
        </tr>
      </thead>
      <tbody>
        {lignes.map((q) => (
          <tr key={q.designation}>
            <td>
              {q.designation} <span className={styles.section}>— {q.article}</span>
            </td>
            <td className={styles.nombre}>{quantite(q)}</td>
            <td>
              <Repere reference={q.reference} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Une sous-étape : son image, ses consignes, ses pièces et sa visserie. */
function EtapeNotice({etape, sous}: {etape: Etape; sous: SousEtape}): ReactNode {
  const src = useBaseUrl(`/porte/${sous.image}`);
  const total = etape.sous_etapes.length;
  return (
    <section className={styles.etape}>
      <h3 className={styles.titre}>
        <span className={styles.numero}>{etape.numero}</span> {etape.titre}
      </h3>
      <p className={styles.sousTitre}>
        {etape.numero}.{sous.numero} — sous-étape {sous.numero} sur {total}
      </p>
      <img
        className={styles.image}
        src={src}
        alt={`Étape ${etape.numero}.${sous.numero} : ${etape.titre}`}
      />
      {etape.reprend.length > 0 && (
        <p>
          Reprend l’ensemble monté {etape.reprend.length > 1 ? 'aux étapes' : 'à l’étape'}{' '}
          {etape.reprend.join(', ')}.
        </p>
      )}
      <ol className={styles.consignes}>
        {sous.consignes.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ol>
      <div className={styles.defilement}>
        <PiecesEtape pieces={sous.pieces as PieceEtape[]} />
        <QuincaillerieEtape lignes={sous.quincaillerie} />
      </div>
    </section>
  );
}

/**
 * Les sous-étapes d’un préréglage, une à la fois, comme le guide de montage
 * d’alektor : Suivant passe à la sous-étape suivante, puis à l’étape
 * suivante. Les boutons sont au-dessus de l’image : ils restent à la même
 * place d’une sous-étape à l’autre, et la page ne défile pas. Chaque onglet
 * garde sa position (un état par préréglage).
 */
function PasAPas({notice}: {notice: Notice}): ReactNode {
  const pages = notice.etapes.flatMap((e) => e.sous_etapes.map((s) => ({etape: e, sous: s})));
  const [indice, setIndice] = useState(0);
  const derniere = pages.length - 1;
  const {etape, sous} = pages[indice];
  const aller = (pas: number) => setIndice((i) => Math.min(derniere, Math.max(0, i + pas)));
  return (
    <div className={styles.pasAPas}>
      <nav className={styles.navigation} aria-label={`Étapes de montage, ${notice.prereglage}`}>
        <button
          type="button"
          className="button button--secondary"
          aria-label="Étape précédente"
          disabled={indice <= 0}
          onClick={() => aller(-1)}>
          ‹ Précédent
        </button>
        <span className={styles.position} aria-live="polite">
          Étape {etape.numero} sur {notice.etapes.length} · {sous.numero}/{etape.sous_etapes.length}
        </span>
        <button
          type="button"
          className="button button--primary"
          aria-label="Étape suivante"
          disabled={indice >= derniere}
          onClick={() => aller(1)}>
          Suivant ›
        </button>
      </nav>
      <EtapeNotice etape={etape} sous={sous} />
    </div>
  );
}

/** Les étapes numérotées de chaque préréglage, en sous-étapes : une image et ses listes chacune. */
export function Etapes(): ReactNode {
  return <Onglets contenu={(n) => <PasAPas notice={n} />} />;
}

function DessinMur({notice}: {notice: Notice}): ReactNode {
  const o = notice.avant_le_montage.ouverture;
  const src = useBaseUrl(`/porte/${o.image}`);
  const plein = o.mur_plein_mm;
  return (
    <>
      <p>
        Ouverture : <strong>
          {nombre(o.largeur_mm)} × {nombre(o.hauteur_mm)} mm
        </strong>{' '}
        (largeur × hauteur), d’équerre : c’est le passage de la porte. Mur plein autour, où le cadre
        s’appuie : {nombre(plein.gauche)} mm à gauche, {nombre(plein.droite)} mm à droite,{' '}
        {nombre(plein.dessous)} mm dessous et {nombre(plein.dessus)} mm dessus (vu du côté protégé,
        porte rangée à {notice.cote_rangement}).
      </p>
      <img
        className={styles.image}
        src={src}
        alt={`Le mur percé, ${notice.prereglage} : l’ouverture et le mur plein autour, cotés`}
      />
      <p>
        Le montant côté fermeture se pose à {nombre(o.retrait_montant_mm)} mm du bord de l’ouverture.
        Trous de fixation ({o.trous_fixation.length}), depuis le coin bas à gauche de l’ouverture
        (x vers la droite, z vers le haut, en mm) :{' '}
        {o.trous_fixation.map((t) => `(${nombre(t.x_mm)} ; ${nombre(t.z_mm)})`).join(', ')}.
      </p>
    </>
  );
}

/** L’ouverture à préparer dans le mur de chaque préréglage, avec son dessin coté. */
export function Ouverture(): ReactNode {
  return <Onglets contenu={(n) => <DessinMur notice={n} />} />;
}

/** Le débit des profilés, des tôles et des équerres de chaque préréglage. */
export function Debit(): ReactNode {
  return (
    <Onglets
      contenu={(n) => (
        <div className={styles.defilement}>
          <table>
            <thead>
              <tr>
                <th>Pièce</th>
                <th>Section</th>
                <th>Qté</th>
                <th>Cotes de coupe (mm)</th>
                <th>Repère</th>
              </tr>
            </thead>
            <tbody>
              {n.avant_le_montage.debit.map((d) => (
                <tr key={`${d.designation} ${d.section} ${d.longueur_mm}`}>
                  <td>{d.designation}</td>
                  <td>{d.section}</td>
                  <td className={styles.nombre}>{d.quantite}</td>
                  <td className={styles.nombre}>{d.dimensions_mm.map(nombre).join(' × ')}</td>
                  <td>
                    <Repere reference={d.reference} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    />
  );
}

/** Perçages du boîtier, trous de fixation et pliages de chaque préréglage. */
export function PercagesEtPliages(): ReactNode {
  return (
    <Onglets
      contenu={(n) => {
        const a = n.avant_le_montage;
        return (
          <>
            <p>
              Trous de fixation : {a.trous_fixation.nombre} × Ø {nombre(a.trous_fixation.diametre_mm)} dans
              les montants. Boîte et couvercle :{' '}
              {a.percages_boitier.map((p) => `${p.nom} Ø ${nombre(p.diametre_mm)} (${p.face})`).join(' ; ')}.
            </p>
            <ul>
              {a.pliages.map((p) => (
                <li key={p.piece}>
                  <strong>{p.piece}</strong> ({p.section}) : {nombre(p.longueur_mm)} mm de long, plié à{' '}
                  {p.angle_deg}° en deux ailes de {p.ailes_mm.map(nombre).join(' et ')} mm (cotes extérieures).
                </li>
              ))}
            </ul>
          </>
        );
      }}
    />
  );
}

/** Les valeurs des réglages au premier essai (les mêmes pour chaque préréglage). */
export function Reglages(): ReactNode {
  const r = notice350.reglages;
  const ecarts = Array.from(new Set(NOTICES.map((n) => `${nombre(n.reglages.capteurs.ecart_mm)} mm (${n.prereglage})`)));
  return (
    <ul>
      <li>
        <strong>Engrènement</strong> : pignon de module {r.engrenement.module} à {r.engrenement.dents_pignon} dents ;
        la crémaillère dépasse son axe d’au moins {r.engrenement.marge_mm} mm aux deux bouts de la course.
      </li>
      <li>
        <strong>Débrayage</strong> : le levier soulève l’ensemble moteur-pignon de {r.debrayage_mm} mm.
      </li>
      <li>
        <strong>Capteurs</strong> : écart entre l’aimant et chaque capteur {ecarts.join(', ')} ; portée retenue{' '}
        {r.capteurs.portee_mm} mm au plus.
      </li>
      <li>
        <strong>Adresse Modbus</strong> : {r.adresse_modbus.interrupteurs} micro-interrupteurs, adresse = valeur
        binaire + 1, de {r.adresse_modbus.premiere} à {r.adresse_modbus.derniere}.
      </li>
    </ul>
  );
}
