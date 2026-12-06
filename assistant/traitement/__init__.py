"""Traitement des offres collectées : nettoyer → regrouper (doublons) → enrichir.

L'ordre compte :
1. ``nettoyer`` d'abord, pour que les doublons se reconnaissent (« , QC » et « QC » deviennent égaux) ;
2. ``regrouper`` ensuite : la fusion réunit la description et les champs de plusieurs sources ;
3. enrichir en dernier, sur l'offre fusionnée, qui a le texte le plus complet :
   compétences, statut de stage et domaine TI.
"""

from __future__ import annotations

from assistant.modele import Offre
from assistant.traitement.competences import CONFIRME, detecter_competences, statut_stage
from assistant.traitement.nettoyage import est_offre_ti, nettoyer
from assistant.traitement.regroupement import Bilan, regrouper


def enrichir(offre: Offre) -> Offre:
    """Remplit ``competences``, ``statut_stage``, ``est_stage`` (si stage confirmé) et ``pertinente_ti``."""
    offre.competences = detecter_competences(offre.titre, offre.description) or offre.competences
    offre.statut_stage = statut_stage(offre.titre, offre.description, offre.est_stage)
    if offre.statut_stage == CONFIRME:
        offre.est_stage = True
    offre.pertinente_ti, _ = est_offre_ti(offre)
    return offre


def traiter(offres: list[Offre]) -> tuple[list[Offre], Bilan]:
    """Offres brutes de toutes les sources → offres uniques, nettoyées et enrichies, et bilan des doublons."""
    uniques, bilan = regrouper([nettoyer(o) for o in offres])
    return [enrichir(o) for o in uniques], bilan
