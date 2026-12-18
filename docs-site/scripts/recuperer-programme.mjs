/**
 * Copie dans static/programme/ le programme de la dernière Release : un
 * navigateur ne peut pas lire les fichiers d’une Release GitHub, donc le site
 * les sert lui-même. programme.json y dit la version servie, ou `version: null`
 * s’il n’y en a pas : la page d’installation le lit.
 *
 * Une Release compte dès que son programme y est joint (livrer-programme.yml),
 * quelques minutes après sa publication ; d’ici là, le site garde la précédente.
 *
 * GitHub injoignable : échec en CI, pour ne pas publier un site qui aurait perdu
 * son programme ; sur un ordinateur, ce qui était déjà là est gardé.
 *
 * Usage : node scripts/recuperer-programme.mjs [dossier]
 */
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

import {jetonGithub, repoSlug} from './depot.mjs';

const SORTIE =
  process.argv[2] ?? path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../static/programme');
const SERVI = path.join(SORTIE, 'programme.json');
const API = process.env.GITHUB_API_URL || 'https://api.github.com';
const MANIFESTE = 'thyra-programme.json';
// Ces noms deviennent des chemins.
const NOM_SUR = /^\w[\w.-]*$/;

async function lire(url, headers = {}) {
  const reponse = await fetch(url, {headers: {'User-Agent': 'docs-programme', ...headers}});
  if (!reponse.ok) throw new Error(`${url} → ${reponse.status}`);
  return Buffer.from(await reponse.arrayBuffer());
}

async function derniereRelease() {
  const jeton = jetonGithub();
  const octets = await lire(`${API}/repos/${repoSlug()}/releases?per_page=100`, {
    Accept: 'application/vnd.github+json',
    ...(jeton && {Authorization: `Bearer ${jeton}`}),
  });
  return JSON.parse(octets)
    .filter((r) => !r.draft && !r.prerelease && r.assets.some((a) => a.name === MANIFESTE))
    .sort((a, b) => b.published_at.localeCompare(a.published_at))[0];
}

async function telecharger(release) {
  const joint = (nom) => {
    const trouve = release.assets.find((a) => a.name === nom);
    if (!trouve || !NOM_SUR.test(nom)) throw new Error(`${release.tag_name} : « ${nom} » n’y est pas joint`);
    return lire(trouve.browser_download_url);
  };
  if (!NOM_SUR.test(release.tag_name)) throw new Error(`tag inattendu : ${release.tag_name}`);
  const manifeste = JSON.parse(await joint(MANIFESTE));
  const images = new Map();
  for (const {nom, md5} of manifeste.fichiers) {
    const octets = await joint(nom);
    if (createHash('md5').update(octets).digest('hex') !== md5) throw new Error(`« ${nom} » est abîmé`);
    images.set(nom, octets);
  }
  return {manifeste: {...manifeste, version: release.tag_name, publie_le: release.published_at}, images};
}

/** Tout est déjà téléchargé et vérifié : ce qui était servi peut partir. */
function servir(manifeste, images = new Map()) {
  fs.rmSync(SORTIE, {recursive: true, force: true});
  fs.mkdirSync(SORTIE, {recursive: true});
  for (const [nom, octets] of images) {
    // Un dossier par version : le navigateur ne mêle jamais deux programmes.
    fs.mkdirSync(path.join(SORTIE, manifeste.version), {recursive: true});
    fs.writeFileSync(path.join(SORTIE, manifeste.version, nom), octets);
  }
  fs.writeFileSync(SERVI, `${JSON.stringify(manifeste)}\n`, 'utf8');
}

try {
  const release = await derniereRelease();
  if (release) {
    const {manifeste, images} = await telecharger(release);
    servir(manifeste, images);
  } else {
    servir({version: null});
  }
  console.log(`[programme] ${release ? `celui de ${release.tag_name}` : 'aucune Release n’en a un'}`);
} catch (e) {
  console.error(`[programme] illisible sur GitHub : ${e.message}`);
  if (process.env.CI) process.exitCode = 1;
  else if (!fs.existsSync(SERVI)) servir({version: null});
}
