// Installe une livraison dans la puce émulée, avec le code de la page du site.
//   node installer.mjs <port TCP du port série de la puce> <dossier de la livraison>
// Écrit en JSON les signaux envoyés à la carte et l’avancement affiché.
import fs from 'node:fs';
import path from 'node:path';

import {installer} from '../../docs-site/src/components/ecrireProgramme.mjs';
import {connecter, PortSerie} from './portTcp.mjs';

const [, , port, livraison] = process.argv;
const avancement = [];

const manifeste = JSON.parse(fs.readFileSync(path.join(livraison, 'thyra-programme.json'), 'utf8'));
const images = manifeste.fichiers.map((fichier) => ({
  ...fichier,
  octets: new Uint8Array(fs.readFileSync(path.join(livraison, fichier.nom))),
}));
const puce = process.env.PUCE ?? manifeste.puce;

const prise = await connecter(port);
const serie = new PortSerie(prise);
try {
  await installer(serie, {puce, images}, (part) => avancement.push(part));
  console.log(JSON.stringify({signaux: serie.signaux, avancement}));
} finally {
  prise.destroy();
}
