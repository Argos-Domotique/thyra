import {useEffect, useRef, useState, type FormEvent, type ReactNode} from 'react';
import publie from '@site/static/api/contrat.json';
import {saitInstaller} from './ecrireProgramme.mjs';
import {choisirPort, raisonDuPort} from './portSerie';
import {lireSaisie, montrerSaisie, PorteUsb, Refus, reglagesDe} from './dialogueUsb.mjs';
import cadre from './installerProgramme.module.css';
import styles from './reglerPorte.module.css';

// La position saisie ici ne va qu’à la porte : ni requête, ni stockage, ni
// adresse de page, ni mémoire des formulaires du navigateur (autoComplete).

const {contrat} = publie;
const REGLAGES = reglagesDe(publie);
const PERIODE_MS = 2000;
// Au-delà, l’horloge de la porte n’est plus à l’heure.
const ECART_MAX_S = 60;

type Reglage = (typeof REGLAGES)[number] & {description?: string};
type Saisie = Record<string, string>;
type Vue = {etat: number; defauts: number; heure: number};
type Message = {echec: boolean; texte: string};

const raison = (erreur: unknown): string => {
  if (erreur instanceof Refus) return erreur.message;
  console.error(erreur);
  return raisonDuPort(erreur) ?? 'La porte ne répond plus. Débrancher le câble, le rebrancher, puis recommencer.';
};

async function lireSaisies(porte: PorteUsb): Promise<Saisie> {
  const valeurs = await porte.lireReglages();
  return Object.fromEntries(REGLAGES.map((r) => [r.nom, montrerSaisie(r, valeurs[r.nom])]));
}

function Etat({vue}: {vue: Vue}): ReactNode {
  const defauts = contrat.defauts.filter((d) => (vue.defauts >> (d.code - 1)) & 1);
  return (
    <>
      <p className={styles.etat}>{contrat.etat_principal.valeurs.find((v) => v.code === vue.etat)?.titre}</p>
      {defauts.length > 0 && (
        <ul className={styles.defauts}>
          {defauts.map((d) => (
            <li key={d.nom}>
              <strong>{d.titre}</strong> : {d.description}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function Horloge({vue, occupe, regler}: {vue: Vue; occupe: boolean; regler: () => void}): ReactNode {
  const aLHeure = Math.abs(vue.heure - Date.now() / 1000) <= ECART_MAX_S;
  const indique = new Date(vue.heure * 1000).toLocaleString('fr-FR', {dateStyle: 'long', timeStyle: 'short'});
  return (
    <div className={styles.horloge}>
      <p>
        Horloge de la porte : {aLHeure ? <strong>à l’heure</strong> : <strong>pas à l’heure</strong>} ({indique})
      </p>
      <button type="button" className="button button--secondary" onClick={regler} disabled={occupe}>
        Mettre à l’heure
      </button>
    </div>
  );
}

function Champ({reglage, texte, changer}: {
  reglage: Reglage;
  texte: string;
  changer: (texte: string) => void;
}): ReactNode {
  const id = `reglage-${reglage.nom}`;
  const choix = reglage.type === 'booleen'
    ? [{code: 0, titre: 'Non'}, {code: 1, titre: 'Oui'}]
    : reglage.valeurs;
  return (
    <div className={styles.champ}>
      <label htmlFor={id}>
        {reglage.titre}
        {reglage.unite && ` (${reglage.unite})`}
      </label>
      {choix ? (
        <select id={id} value={texte} autoComplete="off" onChange={(e) => changer(e.target.value)}>
          {choix.map((c) => (
            <option key={c.code} value={c.code}>
              {c.titre}
            </option>
          ))}
        </select>
      ) : (
        <input id={id} type="text" autoComplete="off" spellCheck={false} value={texte}
          aria-describedby={`${id}-aide`} onChange={(e) => changer(e.target.value)} />
      )}
      <small id={`${id}-aide`}>{reglage.description}</small>
    </div>
  );
}

/** Lit l’état d’une porte branchée en USB, la met à l’heure et écrit ses réglages. */
export default function ReglerPorte(): ReactNode {
  // Inconnu tant que la page n’est pas dans un navigateur.
  const [compatible, setCompatible] = useState<boolean | null>(null);
  const [porte, setPorte] = useState<PorteUsb | null>(null);
  const [vue, setVue] = useState<Vue | null>(null);
  const [saisie, setSaisie] = useState<Saisie>({});
  const [occupe, setOccupe] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);
  const branchee = useRef<PorteUsb | null>(null);

  useEffect(() => {
    setCompatible(saitInstaller(navigator as {serial?: unknown}));
    return () => void branchee.current?.fermer();
  }, []);

  const debrancher = async (dernier: Message | null = null) => {
    const ancienne = branchee.current;
    branchee.current = null;
    setPorte(null);
    setVue(null);
    setSaisie({});
    setMessage(dernier);
    await ancienne?.fermer();
  };

  // L’état se relit tout seul, et dit aussi que le câble a été retiré.
  useEffect(() => {
    if (!porte) return undefined;
    let fini = false;
    let minuterie: ReturnType<typeof setTimeout>;
    const relire = async () => {
      try {
        const lue = await porte.lireEtat();
        if (fini) return;
        setVue(lue);
        minuterie = setTimeout(relire, PERIODE_MS);
      } catch (erreur) {
        if (!fini) await debrancher({echec: true, texte: raison(erreur)});
      }
    };
    minuterie = setTimeout(relire, PERIODE_MS);
    return () => {
      fini = true;
      clearTimeout(minuterie);
    };
  }, [porte]);

  const brancher = async () => {
    const port = await choisirPort();
    if (!port) return;
    setOccupe(true);
    setMessage(null);
    let nouvelle: PorteUsb | null = null;
    try {
      nouvelle = await PorteUsb.brancher(port, publie);
      const lue = await nouvelle.lireEtat();
      setSaisie(await lireSaisies(nouvelle));
      setVue(lue);
      setPorte(nouvelle);
      branchee.current = nouvelle;
    } catch (erreur) {
      await nouvelle?.fermer();
      setMessage({echec: true, texte: raison(erreur)});
    }
    setOccupe(false);
  };

  const agir = async (geste: (p: PorteUsb) => Promise<void>, reussite: string) => {
    if (!porte) return;
    setOccupe(true);
    setMessage(null);
    try {
      await geste(porte);
      setMessage({echec: false, texte: reussite});
    } catch (erreur) {
      setMessage({echec: true, texte: raison(erreur)});
    }
    setOccupe(false);
  };

  const ecrire = (evenement: FormEvent) => {
    evenement.preventDefault();
    void agir(async (p) => {
      await p.ecrireReglages(Object.fromEntries(REGLAGES.map((r) => [r.nom, lireSaisie(r, saisie[r.nom])])));
      setSaisie(await lireSaisies(p));
      setVue(await p.lireEtat());
    }, 'Réglages écrits : la porte les garde, même sans courant.');
  };

  const mettreALHeure = () =>
    void agir(async (p) => {
      await p.mettreALHeure();
      setVue(await p.lireEtat());
    }, 'Heure envoyée à la porte.');

  if (compatible === null) return <p>Chargement…</p>;
  if (!compatible) {
    return (
      <p>
        Ce navigateur ne sait pas parler à une carte branchée en USB : ouvrir cette page dans <strong>Chrome</strong> ou{' '}
        <strong>Edge</strong>, sur un ordinateur.
      </p>
    );
  }
  return (
    <div className={cadre.cadre}>
      {porte ? (
        <button type="button" className="button button--secondary" onClick={() => void debrancher()} disabled={occupe}>
          Terminer
        </button>
      ) : (
        <button type="button" className="button button--primary button--lg" onClick={brancher} disabled={occupe}>
          Lire la porte
        </button>
      )}
      {occupe && !porte && <p>Connexion à la porte…</p>}
      {vue && (
        <>
          <Etat vue={vue} />
          <Horloge vue={vue} occupe={occupe} regler={mettreALHeure} />
          <form className={styles.reglages} autoComplete="off" onSubmit={ecrire}>
            {REGLAGES.map((r) => (
              <Champ key={r.nom} reglage={r} texte={saisie[r.nom]}
                changer={(texte) => setSaisie((avant) => ({...avant, [r.nom]: texte}))} />
            ))}
            <button type="submit" className="button button--primary" disabled={occupe}>
              Écrire les réglages
            </button>
          </form>
        </>
      )}
      <div aria-live="polite">
        {message && <p className={message.echec ? cadre.echec : undefined}>{message.texte}</p>}
      </div>
    </div>
  );
}
