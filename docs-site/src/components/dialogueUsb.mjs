// Le dialogue de réglage avec la porte, par USB : du Modbus ASCII (programme/decisions/usb.h).
// Rien d’ici ne parle au réseau ni ne garde quoi que ce soit : les réglages,
// position comprise, vont du navigateur à la porte.
//
// En JavaScript pur : programme/tests/test_dialogue_usb.py l’exécute avec Node,
// face à la porte simulée.

/**
 * @typedef {{nom: string, titre: string, type: string, unite?: string, decimales?: number, min?: number, max?: number,
 *   facultatif?: boolean, exige_coordonnees?: boolean, lecture_seule?: boolean,
 *   valeurs?: {nom: string, code: number, titre: string, exige_coordonnees?: boolean}[]}} Reglage
 * @typedef {{nom: string, adresse: number, mots: number, format: string, absente: number | null}} Registre
 * @typedef {{contrat: {version: string, reglages: Reglage[]}, registres: Registre[]}} Publie ce que publie contrat.json
 * @typedef {Record<string, number | null>} Valeurs telles que Modbus les porte ; null : absente
 */

/** La porte ne peut pas faire ce qu’on lui demande, pour une raison à dire telle quelle. */
export class Refus extends Error {}

const VITESSE = 115200; // celle de la console de la carte
const ADRESSE = 248;
const LIRE_MAINTIEN = 3;
const LIRE_ENTREE = 4;
const ECRIRE_REGISTRES = 16;

const DELAI_REPONSE_MS = 700;
const ESSAIS = 3;
// Ouvrir le port redémarre parfois la carte : elle met quelques secondes à revenir.
const ESSAIS_AU_BRANCHEMENT = 10;

const SANS_REPONSE =
  'La porte ne répond pas. Vérifier que son 12 V est là, que le câble est sur la prise « UART », ' +
  'et que son programme est installé et à jour.';
const DEBRANCHEE = 'La porte n’est plus reliée : le câble est débranché, ou le port s’est fermé.';

const attendre = (/** @type {number} */ ms) => new Promise((fini) => setTimeout(fini, ms));
const enMot = (/** @type {number} */ valeur) => [(valeur >> 8) & 0xff, valeur & 0xff];
const lrc = (/** @type {number[]} */ octets) => -octets.reduce((somme, octet) => somme + octet, 0) & 0xff;
const nombre = (/** @type {number} */ x) => x.toLocaleString('fr-FR', {maximumFractionDigits: 6});

/** Les réglages que la page propose : tous ceux qui s’écrivent, sauf l’heure, qui a son bouton. */
export function reglagesDe(/** @type {Publie} */ {contrat}) {
  return contrat.reglages.filter((r) => !r.lecture_seule && r.nom !== 'heure');
}

/**
 * Ce qu’on a saisi, tel que Modbus le porte. La porte juge des bornes ; n’est
 * refusé ici que ce qui n’est pas un nombre.
 * @param {Reglage} reglage
 * @param {string} texte
 */
export function lireSaisie(reglage, texte) {
  const propre = texte.trim().replace(',', '.').replace('−', '-');
  if (propre === '' && reglage.facultatif) return null;
  const valeur = Number(propre);
  if (propre === '' || !Number.isFinite(valeur) || (!reglage.decimales && !Number.isInteger(valeur))) {
    throw new Refus(`${reglage.titre} : ${reglage.decimales ? 'un nombre' : 'un nombre entier'} est attendu.`);
  }
  return Math.round(valeur * 10 ** (reglage.decimales ?? 0));
}

/**
 * L’inverse de lireSaisie.
 * @param {Reglage} reglage
 * @param {number | null} valeur
 */
export function montrerSaisie(reglage, valeur) {
  return valeur === null ? '' : String(valeur / 10 ** (reglage.decimales ?? 0)).replace('.', ',');
}

function bornes(/** @type {Reglage} */ {titre, min, max, unite, valeurs}) {
  if (valeurs || min === undefined || max === undefined) return `${titre} : ce choix n’existe pas.`;
  return `${titre} : la porte accepte de ${nombre(min)} à ${nombre(max)}${unite ? ` ${unite}` : ''}.`;
}

/**
 * Pourquoi la porte a refusé ces réglages, écrits ensemble : elle répond seulement
 * « valeur refusée ».
 * @param {Publie} publie
 * @param {Valeurs} valeurs
 */
function raisonDuRefus(publie, valeurs) {
  for (const reglage of reglagesDe(publie)) {
    const valeur = valeurs[reglage.nom];
    if (valeur === null || reglage.min === undefined || reglage.max === undefined) continue;
    const echelle = 10 ** (reglage.decimales ?? 0);
    if (valeur < reglage.min * echelle || valeur > reglage.max * echelle) return bornes(reglage);
  }
  if (valeurs.latitude === null || valeurs.longitude === null) {
    for (const reglage of reglagesDe(publie)) {
      const code = valeurs[reglage.nom];
      const choix = reglage.valeurs?.find((v) => v.code === code && v.exige_coordonnees)?.titre;
      if (choix || (reglage.exige_coordonnees && code === 1)) {
        return (
          `« ${reglage.titre} : ${(choix ?? 'Oui').toLowerCase()} » dépend du soleil : ` +
          'la porte demande sa latitude et sa longitude.'
        );
      }
    }
  }
  return 'La porte refuse ces réglages.';
}

/** Une porte branchée, par le port série choisi dans le navigateur. À fermer. */
export class PorteUsb {
  /** @type {any} */ #port;
  /** @type {Publie} */ #publie;
  /** @type {any} */ #lecteur = null;
  /** @type {Promise<void>} */ #ecoute = Promise.resolve();
  /** @type {Promise<unknown>} */ #derniere = Promise.resolve();
  /** @type {((octets: number[] | null) => void) | null} */ #recevoir = null;
  #debranchee = false;

  /**
   * @param {any} port
   * @param {Publie} publie
   */
  constructor(port, publie) {
    this.#port = port;
    this.#publie = publie;
  }

  /**
   * Ouvre le port et attend que la porte réponde.
   * @param {any} port le SerialPort choisi dans le navigateur, encore fermé
   * @param {Publie} publie
   */
  static async brancher(port, publie) {
    const porte = new PorteUsb(port, publie);
    await port.open({baudRate: VITESSE});
    porte.#ecoute = porte.#ecouter();
    try {
      // Les deux signaux tiennent RST et BOOT. Relâchés dans cet ordre, ils ne
      // redémarrent pas la carte.
      await port.setSignals({requestToSend: false});
      await port.setSignals({dataTerminalReady: false});
      const [majeure] = await porte.#lireMots(LIRE_ENTREE, porte.#registre('version_majeure').adresse, 1,
        ESSAIS_AU_BRANCHEMENT);
      if (majeure !== Number(publie.contrat.version.split('.')[0])) {
        throw new Refus('Le programme de la porte et cette page ne vont pas ensemble. Mettre le programme à jour.');
      }
      return porte;
    } catch (erreur) {
      await porte.fermer();
      throw erreur;
    }
  }

  async fermer() {
    this.#debranchee = true;
    this.#recevoir?.(null);
    await this.#lecteur?.cancel().catch(() => {});
    await this.#ecoute;
    await this.#port.close().catch(() => {});
  }

  /** L’état principal et les défauts, par leurs codes ; l’heure de son horloge, en secondes depuis 1970. */
  async lireEtat() {
    const [etat] = await this.#lireMots(LIRE_ENTREE, this.#registre('etat').adresse, 1);
    const [defauts] = await this.#lireMots(LIRE_ENTREE, this.#registre('defauts').adresse, 1);
    const {heure} = await this.#lireReglages(['heure']);
    return {etat, defauts, heure: heure ?? 0};
  }

  /** @returns {Promise<Valeurs>} */
  async lireReglages() {
    return this.#lireReglages(reglagesDe(this.#publie).map(({nom}) => nom));
  }

  /**
   * Écrit tous les réglages ensemble : la porte les prend tous, ou aucun.
   * Refus, avec sa raison, si elle n’en veut pas.
   * @param {Valeurs} valeurs une par réglage de « reglagesDe »
   */
  async ecrireReglages(valeurs) {
    await this.#ecrire(valeurs);
  }

  /** Donne à la porte l’heure de l’ordinateur, en UTC. */
  async mettreALHeure() {
    await this.#ecrire({heure: Math.round(Date.now() / 1000)});
  }

  #registre(/** @type {string} */ nom) {
    const registre = this.#publie.registres.find((r) => r.nom === nom);
    if (!registre) throw new Error(`registre inconnu : ${nom}`);
    return registre;
  }

  /** Des registres voisins, dans l’ordre de leurs adresses. */
  #voisins(/** @type {string[]} */ noms) {
    const registres = noms.map((nom) => this.#registre(nom)).sort((a, b) => a.adresse - b.adresse);
    const mots = registres.reduce((somme, r) => somme + r.mots, 0);
    return {registres, debut: registres[0].adresse, mots};
  }

  async #lireReglages(/** @type {string[]} */ noms) {
    const {registres, debut, mots} = this.#voisins(noms);
    const lus = await this.#lireMots(LIRE_MAINTIEN, debut, mots);
    /** @type {Valeurs} */
    const valeurs = {};
    for (const {nom, adresse, mots: largeur, format, absente} of registres) {
      let valeur = lus.slice(adresse - debut, adresse - debut + largeur).reduce((v, mot) => v * 0x10000 + mot, 0);
      const etendue = 0x10000 ** largeur;
      if (format.startsWith('int') && valeur >= etendue / 2) valeur -= etendue;
      valeurs[nom] = valeur === absente ? null : valeur;
    }
    return valeurs;
  }

  async #ecrire(/** @type {Valeurs} */ valeurs) {
    const {registres, debut, mots} = this.#voisins(Object.keys(valeurs));
    /** @type {number[]} */
    const octets = [];
    for (const {nom, mots: largeur, format, absente} of registres) {
      const valeur = valeurs[nom] ?? absente;
      const etendue = 0x10000 ** largeur;
      const plancher = format.startsWith('int') ? -etendue / 2 : 0;
      // Hors du registre, la valeur en deviendrait une autre, que la porte croirait bonne.
      if (valeur === null || valeur < plancher || valeur >= plancher + etendue) {
        throw new Refus(raisonDuRefus(this.#publie, valeurs));
      }
      const positive = valeur < 0 ? valeur + etendue : valeur;
      if (largeur === 2) octets.push(...enMot(Math.floor(positive / 0x10000)));
      octets.push(...enMot(positive % 0x10000));
    }
    const refus = await this.#demander(ECRIRE_REGISTRES, [...enMot(debut), ...enMot(mots), octets.length, ...octets], 4);
    if (refus === 3) throw new Refus(raisonDuRefus(this.#publie, valeurs));
    this.#verifier(refus);
  }

  async #lireMots(/** @type {number} */ fonction, /** @type {number} */ debut, /** @type {number} */ mots,
    essais = ESSAIS) {
    const rendu = await this.#demander(fonction, [...enMot(debut), ...enMot(mots)], 1 + 2 * mots, essais);
    const octets = this.#verifier(rendu);
    return Array.from({length: mots}, (_, k) => octets[1 + 2 * k] * 0x100 + octets[2 + 2 * k]);
  }

  /** @param {number[] | number} rendu */
  #verifier(rendu) {
    if (typeof rendu !== 'number') return rendu;
    throw new Refus(
      rendu === 2
        ? 'Le programme de la porte est plus ancien que cette page. Le mettre à jour, puis recommencer.'
        : 'La porte a refusé cette demande.',
    );
  }

  /**
   * Les données de la réponse, ou le code du refus. Une demande à la fois ;
   * répétée sans réponse, car l’écrire deux fois ne change rien.
   * @param {number} fonction
   * @param {number[]} donnees
   * @param {number} attendus la longueur des données d’une réponse acceptée
   * @returns {Promise<number[] | number>}
   */
  #demander(fonction, donnees, attendus, essais = ESSAIS) {
    const suite = this.#derniere.then(() => this.#poser(fonction, donnees, attendus, essais));
    this.#derniere = suite.catch(() => {});
    return suite;
  }

  async #poser(/** @type {number} */ fonction, /** @type {number[]} */ donnees, /** @type {number} */ attendus,
    /** @type {number} */ essais) {
    const octets = [ADRESSE, fonction, ...donnees];
    octets.push(lrc(octets));
    const ligne = `:${octets.map((o) => o.toString(16).padStart(2, '0')).join('').toUpperCase()}\r\n`;
    for (let essai = 1; essai <= essais; ++essai) {
      if (this.#debranchee) throw new Refus(DEBRANCHEE);
      const reponse = this.#attendreReponse(fonction, attendus);
      await this.#envoyer(ligne);
      const rendu = await reponse;
      if (rendu === null) continue;
      // Les réponses en retard aux essais d’avant ne doivent pas passer pour celle de la demande suivante.
      if (essai > 1) await attendre(DELAI_REPONSE_MS);
      return rendu[1] === (fonction | 0x80) ? rendu[2] : rendu.slice(2);
    }
    throw new Refus(this.#debranchee ? DEBRANCHEE : SANS_REPONSE);
  }

  async #envoyer(/** @type {string} */ ligne) {
    const ecrivain = this.#port.writable?.getWriter();
    if (!ecrivain) throw new Refus(DEBRANCHEE);
    try {
      await ecrivain.write(new TextEncoder().encode(ligne));
    } catch {
      throw new Refus(DEBRANCHEE);
    } finally {
      ecrivain.releaseLock();
    }
  }

  /** @returns {Promise<number[] | null>} l’adresse, la fonction et les données ; null si rien ne vient */
  #attendreReponse(/** @type {number} */ fonction, /** @type {number} */ attendus) {
    return new Promise((fini) => {
      const finir = (/** @type {number[] | null} */ octets) => {
        if (octets && !(octets[1] === fonction && octets.length === 2 + attendus)
          && !(octets[1] === (fonction | 0x80) && octets.length === 3)) return;
        clearTimeout(delai);
        this.#recevoir = null;
        fini(octets);
      };
      const delai = setTimeout(() => finir(null), DELAI_REPONSE_MS);
      this.#recevoir = finir;
    });
  }

  /** Cherche les réponses au milieu du journal que la carte écrit sur le même port. */
  async #ecouter() {
    const decodeur = new TextDecoder();
    let texte = '';
    // Une erreur de parité ou un tampon plein ferme « readable », et en rouvre un autre.
    while (this.#port.readable && !this.#debranchee) {
      this.#lecteur = this.#port.readable.getReader();
      try {
        for (;;) {
          const {value, done} = await this.#lecteur.read();
          if (done) {
            this.#debranchee = true;
            break;
          }
          const lignes = (texte + decodeur.decode(value, {stream: true})).split('\n');
          texte = (lignes.pop() ?? '').slice(-1024);
          for (const ligne of lignes) this.#entendre(ligne);
        }
      } catch {
        texte = '';
      } finally {
        this.#lecteur.releaseLock();
      }
    }
    this.#debranchee = true;
    this.#recevoir?.(null);
  }

  #entendre(/** @type {string} */ ligne) {
    const hexa = /:((?:[0-9A-F]{2})+)\r*$/.exec(ligne)?.[1];
    if (!hexa) return;
    const octets = (hexa.match(/../g) ?? []).map((o) => parseInt(o, 16));
    if (octets[0] !== ADRESSE || lrc(octets) !== 0) return;
    this.#recevoir?.(octets.slice(0, -1));
  }
}
