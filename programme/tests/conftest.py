import pytest

from controleur import Controleur
from simulee.porte import PorteSimulee


@pytest.fixture
def porte():
    """Une porte simulée fermée, de course donnée, à l’adresse 1."""
    with PorteSimulee() as p:
        yield p


@pytest.fixture
def controleur(porte):
    return Controleur(porte)
