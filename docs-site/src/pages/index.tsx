import type {ReactNode} from 'react';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';

import {AnimationPorte, VuePorte} from '../components/PorteAccueil';
import styles from './accueil.module.css';

const MODELE = '/porte/porte-350x450.glb';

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
      </main>
    </Layout>
  );
}
