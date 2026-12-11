import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';

import {AnimationPorte, VuePorte} from '../components/PorteAccueil';
import styles from './accueil.module.css';

const MODELE = '/porte/porte-350x450.glb';

// Les pages de « La porte », dans l’ordre du menu.
const PAGES: {titre: string; lien: string; pour: string}[] = [
  {titre: 'Présentation', lien: '/docs/porte/presentation', pour: 'La porte en une page.'},
  {titre: 'Vue 3D', lien: '/docs/porte/vue-3d', pour: 'Les deux tailles, groupe par groupe.'},
  {titre: 'Plans', lien: '/docs/porte/plans', pour: 'Les plans A3 de fabrication, à voir et imprimer.'},
  {
    titre: 'Liste des pièces chiffrée',
    lien: '/docs/porte/liste-des-pieces',
    pour: 'Tout commander : pièces, visserie, outillage.',
  },
  {
    titre: 'Catalogue de quincaillerie',
    lien: '/docs/porte/catalogue-de-quincaillerie',
    pour: 'Chaque vis et chaque rivet : cotes, matière, norme.',
  },
  {titre: 'Schéma électronique', lien: '/docs/porte/schema-electronique', pour: 'Câbler la carte du boîtier.'},
  {titre: 'Contrat d’API', lien: '/docs/porte/contrat-api', pour: 'Piloter la porte depuis un contrôleur.'},
  {titre: 'Monter la porte', lien: '/docs/porte/monter-la-porte', pour: 'La construire, étape par étape.'},
];

export default function Home(): ReactNode {
  return (
    <Layout
      title="Accueil"
      description="Thyra, une porte automatique coulissante à construire soi-même : plans, liste d’achat, notice et API.">
      <main className={`container margin-vert--lg ${styles.page}`}>
        <section className={styles.entete}>
          <AnimationPorte src={MODELE} />
          <div className={styles.titre}>
            <Heading as="h1">Thyra</Heading>
            <p className={styles.chapeau}>
              Une porte automatique coulissante pour petits animaux, à construire soi-même : elle
              s’ouvre, se ferme, et ne force jamais.
            </p>
          </div>
        </section>

        <section className={styles.bloc}>
          <Heading as="h2">Faites-la tourner</Heading>
          <VuePorte src={MODELE} />
          <p className={styles.note}>
            Le préréglage 350 × 450, porte fermée. Les deux tailles et les groupes à masquer sont
            sur la page <Link to="/docs/porte/vue-3d">Vue 3D</Link>.
          </p>
        </section>

        <section className={styles.bloc}>
          <div className={styles.trois}>
            <div>
              <Heading as="h2">À quoi elle sert</Heading>
              <p>
                Elle ouvre et ferme toute seule un passage dans un mur, pour laisser sortir et
                rentrer de petits animaux. Elle se pose sur un mur déjà percé, du côté protégé,
                et se suffit à elle-même : nul besoin d’un serveur pour qu’elle fasse son travail.
              </p>
            </div>
            <div>
              <Heading as="h2">Ce qu’elle fait</Heading>
              <ul>
                <li>Elle glisse de côté, en 35 à 40 secondes par course.</li>
                <li>Sur un obstacle, elle recule : elle ne force jamais.</li>
                <li>Un capteur dit qu’elle est fermée, pas le moteur.</li>
                <li>Pendant une coupure, sa réserve d’énergie suffit à la fermer.</li>
                <li>Un contrôleur la pilote par câble ou par Wi-Fi.</li>
              </ul>
            </div>
            <div>
              <Heading as="h2">Comment elle est faite</Heading>
              <ul>
                <li>Un vantail en tôle d’aluminium, dans un cadre en profilés vissé au mur.</li>
                <li>Un moteur 12 V à vis sans fin mène une crémaillère, sous un capot.</li>
                <li>Une boîte étanche du commerce garde le moteur et la carte.</li>
                <li>Deux tailles prêtes, 350 × 450 et 400 × 500 mm ; d’autres sur mesure.</li>
                <li>Tout s’achète : aucune pièce à imprimer.</li>
              </ul>
            </div>
          </div>
        </section>

        <section className={styles.bloc}>
          <Heading as="h2">Par où commencer</Heading>
          <ul className={styles.pages}>
            {PAGES.map((p) => (
              <li key={p.lien}>
                <Link to={p.lien} className={styles.carte}>
                  <strong>{p.titre}</strong>
                  <span>{p.pour}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </main>
    </Layout>
  );
}
