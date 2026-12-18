from .base import Source
from .fiverr import FiverrSource

# Pour ajouter un site (Malt, Upwork, ComeUp...), créer une classe Source
# dans ce dossier et l'enregistrer ici. Le scoring et le dashboard n'ont rien à changer.
SOURCES: dict[str, type[Source]] = {
    "fiverr": FiverrSource,
}
