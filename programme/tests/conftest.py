import subprocess

import pytest

from controleur import Controleur
from simulee.construction import bibliotheque
from simulee.porte import PorteSimulee


def pytest_sessionstart():
    """Un programme qui ne compile pas se dit une fois, pas à chaque essai."""
    try:
        bibliotheque()
    except subprocess.CalledProcessError:
        pytest.exit("la porte simulée ne compile pas (erreurs du compilateur ci-dessus)", returncode=1)


@pytest.fixture
def porte():
    """Une porte simulée fermée, de course donnée, à l’adresse 1."""
    with PorteSimulee() as p:
        yield p


@pytest.fixture
def controleur(porte):
    return Controleur(porte)
