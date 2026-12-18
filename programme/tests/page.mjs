// Règle une porte sur la page du site, dans un vrai navigateur dont le port USB mène à un port TCP.
//   node page.mjs <port TCP du port série> <adresse de la page> [capture.png]
// Écrit en JSON ce que la page montre, et tout ce que le navigateur a demandé ou gardé.
import {createRequire} from 'node:module';

import {connecter} from './portTcp.mjs';

const {chromium} = createRequire(new URL('../../docs-site/package.json', import.meta.url))('playwright');

const [, , port, adresse, capture] = process.argv;
const prise = await connecter(port);
const navigateur = await chromium.launch();
try {
  const contexte = await navigateur.newContext({locale: 'fr-FR', viewport: {width: 1280, height: 1000}});
  const page = await contexte.newPage();
  const requetes = [];
  contexte.on('request', (r) => requetes.push([r.method(), r.url(), r.postData(), JSON.stringify(r.headers())].join(' ')));
  page.on('websocket', (w) => requetes.push(w.url()));
  const erreurs = [];
  page.on('pageerror', (e) => erreurs.push(String(e)));

  await page.exposeFunction('versLaPorte', (octets) => void prise.write(Uint8Array.from(octets)));
  await page.addInitScript(() => {
    const serie = {
      async open() {
        this.readable = new ReadableStream({start: (file) => (window.deLaPorte = (o) => file.enqueue(Uint8Array.from(o)))});
        this.writable = new WritableStream({write: (octets) => window.versLaPorte([...octets])});
      },
      async setSignals() {},
      async close() {},
    };
    Object.defineProperty(navigator, 'serial', {value: {requestPort: async () => serie}});
  });
  prise.on('data', (octets) => page.evaluate((o) => window.deLaPorte(o), [...octets]).catch(() => {}));

  await page.goto(adresse);
  await page.getByRole('button', {name: 'Lire la porte'}).click();
  const latitude = page.getByLabel('Latitude', {exact: false}).first();
  await latitude.waitFor();
  const vus = {avant: await page.locator('form', {has: latitude}).locator('..').innerText()};
  const ecrire = page.getByRole('button', {name: 'Écrire les réglages'});

  await page.getByLabel('En perte de contact, fermer').selectOption({label: 'Au crépuscule'});
  await ecrire.click();
  await page.getByText('dépend du soleil').waitFor();
  vus.refus = await page.getByText('dépend du soleil').innerText();

  await latitude.fill('45,678901');
  await page.getByLabel('Longitude').fill('-123,456789');
  await ecrire.click();
  await page.getByText('Réglages écrits').waitFor();
  vus.relue = await latitude.inputValue();

  await page.getByRole('button', {name: 'Mettre à l’heure'}).click();
  await page.getByText('Heure envoyée').waitFor();
  await page.getByText('pas à l’heure').waitFor({state: 'detached'});
  if (capture) {
    await page.getByRole('heading', {name: 'Régler la porte'}).scrollIntoViewIfNeeded();
    await page.screenshot({path: capture, fullPage: true});
  }

  const garde = await page.evaluate(async () => ({
    local: {...localStorage},
    session: {...sessionStorage},
    bases: await indexedDB.databases(),
    caches: await caches.keys(),
    historique: history.state,
    adresse: location.href,
  }));
  const cookies = await contexte.cookies();

  await page.getByRole('button', {name: 'Terminer'}).click();
  await page.getByRole('button', {name: 'Lire la porte'}).waitFor();
  console.log(JSON.stringify({vus, requetes, garde: JSON.stringify([garde, cookies]), erreurs}));
} finally {
  await navigateur.close();
  prise.destroy();
}
