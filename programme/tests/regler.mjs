// Règle une porte par son port USB, avec le code de la page du site.
//   node regler.mjs <port TCP du port série> '[["etat"], ["regler", {"latitude": "45,5"}], ["heure"]]'
// Écrit en JSON ce que rend chaque geste (« refus » : la raison que la page montrerait).
import fs from 'node:fs';

import {lireSaisie, montrerSaisie, PorteUsb, Refus, reglagesDe} from '../../docs-site/src/components/dialogueUsb.mjs';
import {connecter, PortSerie} from './portTcp.mjs';

const [, , port, gestes] = process.argv;
const publie = JSON.parse(fs.readFileSync(new URL('../../docs-site/static/api/contrat.json', import.meta.url), 'utf8'));

async function lire(porte) {
  const valeurs = await porte.lireReglages();
  return Object.fromEntries(reglagesDe(publie).map((r) => [r.nom, montrerSaisie(r, valeurs[r.nom])]));
}

const faire = {
  etat: (porte) => porte.lireEtat(),
  lire,
  // Comme la page : ce qu’on change, et le reste tel que la porte l’a.
  regler: async (porte, saisie) => {
    const textes = {...(await lire(porte)), ...saisie};
    await porte.ecrireReglages(
      Object.fromEntries(reglagesDe(publie).map((r) => [r.nom, lireSaisie(r, textes[r.nom])])),
    );
  },
  heure: (porte) => porte.mettreALHeure(),
};

async function rendre(geste) {
  try {
    return (await geste()) ?? null;
  } catch (erreur) {
    if (erreur instanceof Refus) return {refus: erreur.message};
    throw erreur;
  }
}

const prise = await connecter(port);
const serie = new PortSerie(prise);
const rendus = [];
let porte;
const branchement = await rendre(async () => {
  porte = await PorteUsb.brancher(serie, publie);
});
if (branchement) rendus.push(branchement);
else for (const [nom, ...details] of JSON.parse(gestes)) rendus.push(await rendre(() => faire[nom](porte, ...details)));
await porte?.fermer();
prise.destroy();
console.log(JSON.stringify({rendus, signaux: serie.signaux, vitesse: serie.options.baudRate}));
