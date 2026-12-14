// Installe une livraison dans la puce émulée, avec le code de la page du site.
//   node installer.mjs <port TCP du port série de la puce> <dossier de la livraison>
// Écrit en JSON les signaux envoyés à la carte et l’avancement affiché.
import fs from 'node:fs';
import net from 'node:net';
import path from 'node:path';

import {installer} from '../../docs-site/src/components/ecrireProgramme.mjs';

const [, , port, livraison] = process.argv;
const signaux = [];
const avancement = [];

/** Un SerialPort du navigateur, au bout d’une connexion TCP. */
class PortSerie {
  constructor(prise) {
    this.prise = prise;
  }
  getInfo() {
    return {usbVendorId: 0x10c4, usbProductId: 0xea60};
  }
  async open() {
    let recevoir;
    this.readable = new ReadableStream({
      start: (file) => {
        recevoir = (octets) => file.enqueue(new Uint8Array(octets));
        this.prise.on('data', recevoir);
      },
      cancel: () => {
        this.prise.off('data', recevoir);
      },
    });
    this.writable = new WritableStream({
      write: (octets) => new Promise((ecrit) => this.prise.write(octets, ecrit)),
    });
  }
  async close() {}
  async setSignals(signal) {
    signaux.push(signal);
  }
}

const manifeste = JSON.parse(fs.readFileSync(path.join(livraison, 'thyra-programme.json'), 'utf8'));
const images = manifeste.fichiers.map((fichier) => ({
  ...fichier,
  octets: new Uint8Array(fs.readFileSync(path.join(livraison, fichier.nom))),
}));
const puce = process.env.PUCE ?? manifeste.puce;

const prise = net.connect(Number(port), '127.0.0.1');
await new Promise((connecte) => prise.once('connect', connecte));
try {
  await installer(new PortSerie(prise), {puce, images}, (part) => avancement.push(part));
  console.log(JSON.stringify({signaux, avancement}));
} finally {
  prise.destroy();
}
