// Un SerialPort du navigateur, au bout d’une connexion TCP : la puce émulée, ou la porte simulée.
import net from 'node:net';

export async function connecter(port) {
  const prise = net.connect(Number(port), '127.0.0.1');
  await new Promise((connecte, echec) => prise.once('connect', connecte).once('error', echec));
  return prise;
}

export class PortSerie {
  signaux = [];

  constructor(prise) {
    this.prise = prise;
  }
  getInfo() {
    return {usbVendorId: 0x10c4, usbProductId: 0xea60};
  }
  async open(options) {
    this.options = options;
    let recevoir;
    this.readable = new ReadableStream({
      start: (file) => {
        recevoir = (octets) => file.enqueue(new Uint8Array(octets));
        this.prise.on('data', recevoir);
        this.prise.once('close', () => {
          try {
            file.error(new Error('câble débranché'));
          } catch {
            // déjà fermé par la page
          }
          this.readable = this.writable = null;
        });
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
    this.signaux.push(signal);
  }
}
