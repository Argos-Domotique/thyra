import {useEffect, useState, type ReactNode} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Admonition from '@theme/Admonition';
import {installer, Refus, saitInstaller} from './ecrireProgramme.mjs';
import styles from './installerProgramme.module.css';

// programme.json est écrit par scripts/recuperer-programme.mjs, depuis la dernière Release.
type Servi = {
  version: string;
  publie_le: string;
  puce: string;
  fichiers: {nom: string; adresse: number; taille: number; md5: string}[];
};
type Lecture = Servi | {version: null} | 'erreur' | null;

type Etape = {nom: 'attente' | 'connexion' | 'fini'} | {nom: 'ecriture'; part: number} | {nom: 'echec'; raison: string};

const SANS_REPONSE =
  'La carte ne répond pas, ou plus. Vérifier que le câble transporte les données et qu’il est sur la prise « UART ». ' +
  'Sinon, tenir le bouton BOOT de la carte, appuyer un instant sur RST, lâcher BOOT, puis recommencer.';
const PORT_PRIS = 'Un autre logiciel ou un autre onglet se sert déjà de ce port. Le fermer, puis recommencer.';
const PAS_TELECHARGE = 'Le programme n’a pas pu être téléchargé depuis le site. Vérifier la connexion, puis recommencer.';

function raison(erreur: unknown): string {
  if (erreur instanceof Refus) return erreur.message;
  if (erreur instanceof DOMException && ['NetworkError', 'InvalidStateError'].includes(erreur.name)) return PORT_PRIS;
  return SANS_REPONSE;
}

async function telecharger(dossier: string, {version, fichiers}: Servi) {
  return Promise.all(
    fichiers.map(async ({nom, adresse, taille, md5}) => {
      const reponse = await fetch(`${dossier}${version}/${nom}`).catch(() => null);
      const octets = reponse?.ok ? new Uint8Array(await reponse.arrayBuffer()) : null;
      if (octets?.length !== taille) throw new Refus(PAS_TELECHARGE);
      return {adresse, md5, octets};
    }),
  );
}

function Bouton({dossier, servi}: {dossier: string; servi: Servi}): ReactNode {
  const [etape, setEtape] = useState<Etape>({nom: 'attente'});
  const occupe = etape.nom === 'connexion' || etape.nom === 'ecriture';

  const lancer = async () => {
    let port: unknown;
    try {
      port = await (navigator as unknown as {serial: {requestPort(): Promise<unknown>}}).serial.requestPort();
    } catch {
      return; // la fenêtre du navigateur a été fermée sans choisir de port
    }
    setEtape({nom: 'connexion'});
    try {
      const images = await telecharger(dossier, servi);
      await installer(port, {puce: servi.puce, images}, (part) => setEtape({nom: 'ecriture', part}));
      setEtape({nom: 'fini'});
    } catch (erreur) {
      console.error(erreur);
      setEtape({nom: 'echec', raison: raison(erreur)});
    }
  };

  return (
    <div className={styles.cadre}>
      <button type="button" className="button button--primary button--lg" onClick={lancer} disabled={occupe}>
        Installer
      </button>
      <p className={styles.version}>
        Programme <strong>{servi.version}</strong>, publié le {new Date(servi.publie_le).toLocaleDateString('fr-FR')}
      </p>
      <div aria-live="polite">
        {etape.nom === 'connexion' && <p>Connexion à la carte…</p>}
        {etape.nom === 'ecriture' && <p>Écriture en cours : ne pas débrancher.</p>}
        {etape.nom === 'fini' && (
          <p>
            <strong>Installé et vérifié.</strong> La carte redémarre. Le câble peut être débranché.
          </p>
        )}
        {etape.nom === 'echec' && (
          <p className={styles.echec}>
            <strong>Pas installé.</strong> {etape.raison}
          </p>
        )}
      </div>
      {etape.nom === 'ecriture' && (
        <progress className={styles.avancement} value={etape.part} aria-label="Avancement de l’écriture" />
      )}
    </div>
  );
}

/** Le bouton « Installer », ou pourquoi il n’est pas là. */
export default function InstallerProgramme(): ReactNode {
  const dossier = useBaseUrl('/programme/');
  const [lecture, setLecture] = useState<Lecture>(null);
  // Inconnu tant que la page n’est pas dans un navigateur.
  const [compatible, setCompatible] = useState<boolean | null>(null);

  useEffect(() => {
    let abandon = false;
    setCompatible(saitInstaller(navigator as {serial?: unknown}));
    fetch(`${dossier}programme.json`, {cache: 'no-cache'})
      .then((reponse) => {
        if (!reponse.ok) throw new Error(String(reponse.status));
        return reponse.json();
      })
      .then((servi: Lecture) => !abandon && setLecture(servi))
      .catch(() => !abandon && setLecture('erreur'));
    return () => {
      abandon = true;
    };
  }, [dossier]);

  if (compatible === null || lecture === null) return <p>Chargement…</p>;
  return (
    <>
      {!compatible && (
        <Admonition type="info" title="Pas avec ce navigateur">
          Il ne sait pas parler à une carte branchée en USB. Ouvrir cette page dans <strong>Chrome</strong> ou{' '}
          <strong>Edge</strong>, sur un ordinateur.
        </Admonition>
      )}
      {lecture === 'erreur' && <p>Le programme n’a pas pu être lu. Recharger la page.</p>}
      {lecture !== 'erreur' && !('puce' in lecture) && (
        <Admonition type="info" title="Pas encore de programme">
          Aucun programme n’est encore publié. Le bouton « Installer » apparaîtra ici avec la première version.
        </Admonition>
      )}
      {compatible && lecture !== 'erreur' && 'puce' in lecture && <Bouton dossier={dossier} servi={lecture} />}
    </>
  );
}
