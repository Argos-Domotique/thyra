import {useEffect, useState} from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';
import {lireCsv, type Ligne} from './lireCsv.mjs';

export type {Ligne};

/** Charge un CSV sous static/ : null pendant le chargement, 'erreur' en échec. */
export function useCsv(src: string): Ligne[] | null | 'erreur' {
  const url = useBaseUrl(src);
  const [etat, setEtat] = useState<Ligne[] | null | 'erreur'>(null);
  useEffect(() => {
    let abandon = false;
    fetch(url)
      .then((reponse) => {
        if (!reponse.ok) throw new Error(String(reponse.status));
        return reponse.text();
      })
      .then((texte) => !abandon && setEtat(lireCsv(texte)))
      .catch(() => !abandon && setEtat('erreur'));
    return () => {
      abandon = true;
    };
  }, [url]);
  return etat;
}
