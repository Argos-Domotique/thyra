import {createContext, useContext, useState, type ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Tabs from '@theme/Tabs';
import TabItem from '@theme/TabItem';
import useBaseUrl from '@docusaurus/useBaseUrl';
import notice350 from '@site/static/porte/notice-350x450.json';
import notice400 from '@site/static/porte/notice-400x500.json';
import {useCsv, type Ligne} from './csv';
import VuePiece from './VuePiece';
import styles from './noticeMontage.module.css';

// Les notices sont écrites par modele/generer.py (modele/porte/notice.py), avec
// une image SVG par sous-étape et la notice à imprimer (PDF, porte/notice_pdf.py)
// à côté d’elles sous static/porte/.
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

// Les trois façons de faire l’électronique (porte/notice.py, FACONS) : seule une
// étape en dépend, celle qui porte « sous_etapes_nue » et « sous_etapes_commandee ».
const FACONS = {
  main: 'Cartes câblées à la main',
  nue: 'Circuits nus à souder',
  commandee: 'Cartes commandées toutes faites',
};
type Facon = keyof typeof FACONS;
type EtapeAuChoix = {sous_etapes_nue?: SousEtape[]; sous_etapes_commandee?: SousEtape[]};

const sousEtapes = (e: Etape, facon: Facon): SousEtape[] =>
  (facon !== 'main' && (e as EtapeAuChoix)[`sous_etapes_${facon}`]) || e.sous_etapes;
const auChoix = (e: Etape) => 'sous_etapes_commandee' in e;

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

/** Ce que la notice d’un préréglage lit à côté d’elle : la liste d’achat (les
 *  liens « Où l’acheter ») et la vue 3D du préréglage. */
type Achats = {lignes: Ligne[]; modele: string; total: number};
const ContexteAchats = createContext<Achats>({lignes: [], modele: '', total: 0});

// Les modèles 3D des articles de visserie : un nœud par repère (extras « reference »).
const CATALOGUE_3D = '/porte/catalogue.glb';

/** La ligne de la liste d’achat d’un repère, avec son lien vers le vendeur :
 *  d’abord celle de la même pièce, sinon une autre ligne du même repère (une
 *  équerre est découpée dans la cornière : le lien de la cornière). */
function ligneAchat(lignes: Ligne[], reference: string, designation?: string): Ligne | undefined {
  const candidates = lignes.filter((l) => l.reference === reference && l.lien);
  return candidates.find((l) => l.designation === designation) ?? candidates[0];
}

/** Le nom d’une pièce ou d’un article : un lien vers sa page d’achat chez le
 *  vendeur (le même que « Où l’acheter » de la liste d’achat), sinon du texte. */
function NomAchat({nom, ligne}: {nom: string; ligne?: Ligne}): ReactNode {
  if (!ligne?.lien) return <strong>{nom}</strong>;
  return (
    <a
      className={styles.nom}
      href={ligne.lien}
      target="_blank"
      rel="noopener noreferrer"
      title={`L’acheter${ligne.type_fournisseur ? ` (${ligne.type_fournisseur})` : ''}`}>
      {nom}
    </a>
  );
}

function PiecesEtape({pieces}: {pieces: PieceEtape[]}): ReactNode {
  const {lignes, modele} = useContext(ContexteAchats);
  if (!pieces.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>Pièces</h4>
      <ul className={styles.cartes}>
        {pieces.map((p) => {
          const references = p.references ?? [];
          // Une pièce fournie avec une autre s’achète avec elle (le couvercle avec sa boîte).
          const ligne = p.fournie_avec
            ? lignes.find((l) => l.designation === p.fournie_avec && l.lien)
            : references[0] && ligneAchat(lignes, references[0], p.designation);
          return (
            <li key={`${p.designation} ${p.section}`} className={styles.carte}>
              <VuePiece
                src={modele}
                titre={p.designation}
                garder={(d) => d.designation === p.designation && d.section === p.section}
              />
              <div className={styles.legende}>
                <NomAchat nom={p.designation} ligne={ligne || undefined} />{' '}
                <span className={styles.quantite}>× {p.quantite}</span>
                <div className={styles.section}>{p.section}</div>
                <div>
                  {p.fournie_avec ? (
                    <>fourni avec « {p.fournie_avec} »</>
                  ) : (
                    <>
                      Repère{' '}
                      {references.map((r, i) => {
                        // Les repères suivants (modules de la carte, support de la
                        // LED) mènent chacun à leur propre page d’achat.
                        const autre = i > 0 ? ligneAchat(lignes, r) : undefined;
                        return (
                          <span key={r}>
                            {i > 0 && ', '}
                            {autre ? (
                              <a href={autre.lien} target="_blank" rel="noopener noreferrer" title={autre.article}>
                                <Repere reference={r} />
                              </a>
                            ) : (
                              <Repere reference={r} />
                            )}
                          </span>
                        );
                      })}
                    </>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </>
  );
}

function QuincaillerieEtape({lignes: articles}: {lignes: Quincaillerie[]}): ReactNode {
  const {lignes} = useContext(ContexteAchats);
  if (!articles.length) return null;
  return (
    <>
      <h4 className={styles.titreListe}>Visserie et collage</h4>
      <ul className={styles.cartes}>
        {articles.map((q) => (
          <li key={q.designation} className={styles.carte}>
            <VuePiece src={CATALOGUE_3D} titre={q.article} garder={(d) => d.reference === q.reference} />
            <div className={styles.legende}>
              <NomAchat nom={q.article} ligne={ligneAchat(lignes, q.reference)} />{' '}
              <span className={styles.quantite}>× {quantite(q)}</span>
              <div className={styles.section}>{q.designation}</div>
              <div>
                Repère{' '}
                <Link to={`/docs/porte/catalogue-de-quincaillerie#fiche-${q.reference}`} title="Sa fiche dans le catalogue">
                  <Repere reference={q.reference} />
                </Link>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

/** Les trous et les fils d’une carte, en texte : les tableaux de l’image, pour
 *  les copier ou les suivre au lecteur d’écran. */
function TrousEtFils({sous}: {sous: SousEtape}): ReactNode {
  const listes: [string, string[]][] = [
    ['À poser', sous.poses],
    ['À relier', sous.liaisons],
  ];
  if (!listes.some(([, lignes]) => lignes.length)) return null;
  return (
    <details>
      <summary>Les trous et les fils, en texte</summary>
      {listes
        .filter(([, lignes]) => lignes.length)
        .map(([titre, lignes]) => (
          <div key={titre}>
            <h4 className={styles.titreListe}>{titre}</h4>
            <ol>
              {lignes.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ol>
          </div>
        ))}
    </details>
  );
}

/** Une sous-étape : son image, ses consignes, ses pièces et sa visserie. */
function EtapeNotice({etape, sous}: {etape: Etape; sous: SousEtape}): ReactNode {
  const src = useBaseUrl(`/porte/${sous.image}`);
  const {total} = useContext(ContexteAchats);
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
      <TrousEtFils sous={sous} />
      <PiecesEtape pieces={sous.pieces as PieceEtape[]} />
      <QuincaillerieEtape lignes={sous.quincaillerie} />
    </section>
  );
}

/** À l’étape de l’électronique : câbler ses cartes, souder des circuits nus, ou les avoir commandées. */
function ChoixFacon({facon, choisir, nom}: {facon: Facon; choisir: (f: Facon) => void; nom: string}): ReactNode {
  return (
    <fieldset className={styles.choix}>
      <legend>Trois façons de faire cette étape : choisir la sienne</legend>
      {(Object.keys(FACONS) as Facon[]).map((f) => (
        <label key={f}>
          <input type="radio" name={`facon-${nom}`} checked={facon === f} onChange={() => choisir(f)} /> {FACONS[f]}
        </label>
      ))}
      {facon !== 'main' && (
        <p className={styles.avertissement}>
          Ces cartes n’ont encore jamais été essayées : en monter une et faire tous ses contrôles avant d’équiper
          une autre porte.
        </p>
      )}
      <Link to="/docs/porte/cartes-electroniques">Comparer les trois façons, et commander</Link>
    </fieldset>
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
  const csvMain = useCsv(`/porte/pieces-${suffixe(notice)}.csv`);
  const csvNue = useCsv(`/porte/pieces-${suffixe(notice)}-nue.csv`);
  const csvCommandee = useCsv(`/porte/pieces-${suffixe(notice)}-commandee.csv`);
  const [facon, setFacon] = useState<Facon>('main');
  const pages = notice.etapes.flatMap((e) => sousEtapes(e, facon).map((s) => ({etape: e, sous: s})));
  const [indice, setIndice] = useState(0);
  const derniere = pages.length - 1;
  const {etape, sous} = pages[indice];
  // Les circuits nus et les cartes commandées ont leur propre vue 3D et leur propre liste d’achat.
  const choisie = auChoix(etape) ? facon : 'main';
  const csv = {main: csvMain, nue: csvNue, commandee: csvCommandee}[choisie];
  const cartes3d = {nue: '/porte/cartes-nues.glb', commandee: '/porte/cartes-commandees.glb'};
  const achats = {
    lignes: Array.isArray(csv) ? csv : [],
    modele: choisie === 'main' ? `/porte/porte-${suffixe(notice)}.glb` : cartes3d[choisie],
    total: sousEtapes(etape, facon).length,
  };
  // Changer de façon ramène au début de l’étape : les étapes d’avant sont les mêmes.
  const choisir = (f: Facon) => {
    setFacon(f);
    setIndice(pages.findIndex((p) => p.etape.numero === etape.numero));
  };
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
          Étape {etape.numero} sur {notice.etapes.length} · {sous.numero}/{achats.total}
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
      {auChoix(etape) && <ChoixFacon facon={facon} choisir={choisir} nom={suffixe(notice)} />}
      <ContexteAchats.Provider value={achats}>
        <EtapeNotice etape={etape} sous={sous} />
      </ContexteAchats.Provider>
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
    </>
  );
}

/** L’ouverture à préparer dans le mur de chaque préréglage, avec son dessin coté. */
export function Ouverture(): ReactNode {
  return <Onglets contenu={(n) => <DessinMur notice={n} />} />;
}

/** Un lien vers la notice PDF de chaque préréglage, à imprimer. */
export function TelechargerNotice(): ReactNode {
  const base = useBaseUrl('/porte/');
  return (
    <ul>
      {NOTICES.map((n) => (
        <li key={n.prereglage}>
          <a href={`${base}notice-${suffixe(n)}.pdf`} target="_blank" rel="noopener">
            Notice de montage, porte {n.prereglage} (PDF, A4)
          </a>{' '}
          : {n.etapes.length} étapes, {n.etapes.reduce((t, e) => t + e.sous_etapes.length, 0)}{' '}
          sous-étapes ; l’étape de l’électronique y est des trois façons.
        </li>
      ))}
    </ul>
  );
}
