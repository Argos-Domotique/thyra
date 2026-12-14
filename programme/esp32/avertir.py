"""Met l’avertissement en tête des notes d’une Release, lues sur l’entrée.

La CI s’en sert en joignant le programme. À retirer quand ``essai-porte`` aura
fait tourner une vraie porte, avec celui de la page d’installation.
"""

import sys

AVERTISSEMENT = ("> **Programme jamais essayé.** Il n’a jamais été essayé sur une vraie porte, ni sur une vraie carte : "
                 "seulement sur ordinateur.")


def avertir(notes: str) -> str:
    return notes if AVERTISSEMENT in notes else f"{AVERTISSEMENT}\n\n{notes}"


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(avertir(sys.stdin.read()))
