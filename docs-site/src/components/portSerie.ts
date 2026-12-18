// Le port USB choisi dans le navigateur (Web Serial : Chrome et Edge, sur ordinateur).

const PORT_PRIS = 'Un autre logiciel ou un autre onglet se sert déjà de ce port. Le fermer, puis recommencer.';

/** Le port choisi, encore fermé ; null si la fenêtre du navigateur a été fermée sans choisir. */
export async function choisirPort(): Promise<unknown> {
  try {
    return await (navigator as unknown as {serial: {requestPort(): Promise<unknown>}}).serial.requestPort();
  } catch {
    return null;
  }
}

/** Pourquoi le port ne s’ouvre pas, ou null si l’erreur vient d’ailleurs. */
export function raisonDuPort(erreur: unknown): string | null {
  return erreur instanceof DOMException && ['NetworkError', 'InvalidStateError'].includes(erreur.name)
    ? PORT_PRIS
    : null;
}
