// En JavaScript pur, sans dépendance : modele/tests/test_lecture_csv_site.py
// l’exécute avec Node sur les CSV publiés.

/** @typedef {Record<string, string>} Ligne */

/**
 * Un CSV à séparateur « ; », tel que l’écrit csv.writer dans modele/porte/chiffrage.py :
 * un champ qui contient « ; », « " » ou un saut de ligne est entre guillemets, et ses
 * guillemets y sont doublés.
 * @param {string} texte
 * @returns {Ligne[]}
 */
export function lireCsv(texte) {
  const [noms, ...lignes] = enregistrements(texte);
  if (!noms) return [];
  return lignes.map((valeurs) => Object.fromEntries(noms.map((nom, i) => [nom, valeurs[i] ?? ''])));
}

/**
 * Les enregistrements du texte, champ par champ ; les lignes vides sont ignorées.
 * @param {string} texte
 * @returns {string[][]}
 */
function enregistrements(texte) {
  /** @type {string[][]} */
  const resultat = [];
  /** @type {string[]} */
  let champs = [];
  let champ = '';
  let entreGuillemets = false;
  const finirLigne = () => {
    champs.push(champ);
    if (champs.length > 1 || champs[0] !== '') resultat.push(champs);
    champs = [];
    champ = '';
  };
  for (let i = 0; i < texte.length; i++) {
    const c = texte[i];
    if (entreGuillemets) {
      if (c !== '"') champ += c;
      else if (texte[i + 1] === '"') {
        champ += '"';
        i++;
      } else entreGuillemets = false;
    } else if (c === '"') entreGuillemets = true;
    else if (c === ';') {
      champs.push(champ);
      champ = '';
    } else if (c === '\n') finirLigne();
    else if (c !== '\r') champ += c;
  }
  if (champ !== '' || champs.length > 0) finirLigne();
  return resultat;
}
