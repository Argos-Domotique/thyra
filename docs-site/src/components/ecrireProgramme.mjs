// En JavaScript pur : programme/tests/test_installation.py l’exécute avec Node,
// face à la puce émulée.

/**
 * @typedef {{adresse: number, md5: string, octets: Uint8Array}} Image
 * @typedef {{puce: string, images: Image[]}} Programme
 */

/** L’installation est impossible, pour une raison à dire telle quelle. */
export class Refus extends Error {}

/**
 * Web Serial : Chrome et Edge, sur ordinateur.
 * @param {{serial?: unknown} | undefined} navigateur
 */
export function saitInstaller(navigateur) {
  return Boolean(navigateur?.serial);
}

const VITESSE = 460800;
const attendre = (/** @type {number} */ ms) => new Promise((fini) => setTimeout(fini, ms));

/**
 * Écrit le programme dans la carte branchée sur ce port série, le vérifie, puis
 * redémarre la carte. Rien d’autre n’est effacé : les réglages et l’apprentissage
 * sont entre ces images (programme/esp32/partitions.csv).
 * @param {any} port le SerialPort choisi dans le navigateur, encore fermé
 * @param {Programme} programme
 * @param {(part: number) => void} [avancer] de 0 à 1
 */
export async function installer(port, programme, avancer = () => {}) {
  // Chargé au clic : la page se construit et se lit sans lui.
  const {ESPLoader, Transport} = await import('esptool-js');
  const transport = new Transport(port);
  const muet = {clean() {}, write() {}, writeLine() {}};
  const carte = new ESPLoader({transport, baudrate: VITESSE, terminal: muet});
  try {
    // Pas ESPLoader.main() : il lit la révision de la puce à une adresse propre à
    // l’ancien ESP32 (esptool-js 0.7.1), et cette révision ne sert pas ici.
    await carte.detectChip();
    if (carte.chip.CHIP_NAME !== programme.puce) {
      throw new Refus(
        `Cette carte porte une puce ${carte.chip.CHIP_NAME}. Le programme est fait pour une ${programme.puce}.`,
      );
    }
    carte.chip.getChipRevision = async () => 0;
    await carte.runStub();
    await carte.changeBaud();

    const total = programme.images.reduce((somme, {octets}) => somme + octets.length, 0);
    let ecrits = 0;
    for (const {adresse, md5, octets} of programme.images) {
      const dejaEcrits = ecrits;
      await carte.writeFlash({
        fileArray: [{data: octets, address: adresse}],
        flashMode: 'keep',
        flashFreq: 'keep',
        flashSize: 'keep',
        eraseAll: false, // effacerait les réglages et l’apprentissage
        compress: true,
        reportProgress: (_, fait, aFaire) => avancer((dejaEcrits + (octets.length * fait) / aFaire) / total),
      });
      if ((await carte.flashMd5sum(adresse, octets.length)) !== md5) {
        throw new Refus(
          'La carte n’a pas gardé ce qui lui a été envoyé. Changer de câble ou de prise USB, puis recommencer.',
        );
      }
      ecrits += octets.length;
    }
    avancer(1);
    // Le bouton RST, par le câble ; ESPLoader.after() ne fait que le relâcher.
    await transport.setSignals(false, true);
    await attendre(100);
    await transport.setSignals(false, false);
  } finally {
    // Port jamais ouvert, ou câble débranché : l’erreur utile est la première.
    await transport.disconnect().catch(() => {});
  }
}
