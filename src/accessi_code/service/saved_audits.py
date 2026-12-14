"""
Audits enregistrés sur le poste de l'utilisateur.

Chaque audit est un fichier JSON dans ``Documents/AccessiCode/audits`` : son nom,
sa date d'enregistrement et tout ce qu'affiche la page de résultats (synthèses
des 13 thématiques, avertissements, durée et tokens). Les fichiers audités ne
sont pas copiés : l'audit rouvert affiche les résultats tels qu'ils étaient.

Ce module ne dépend pas de Gradio.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from accessi_code.models.audit_result import CriterionResult
from accessi_code.models.result import Finding, TestResult, TestStatus
from accessi_code.rgaa.themes import RGAA_THEMES
from accessi_code.service.theme_summary import ThemeState, ThemeSummary

FORMAT_VERSION = 1
NAME_MAX_LENGTH = 80
# Identifiant = nom du fichier sans extension : chiffres, lettres et tirets uniquement,
# pour qu'un identifiant ne puisse jamais désigner un fichier hors du dossier.
_ID_PATTERN = re.compile(r"^[0-9A-Za-z-]+$")


def default_directory() -> Path:
    """Dossier des audits enregistrés : Documents/AccessiCode/audits."""
    return Path.home() / "Documents" / "AccessiCode" / "audits"


def clean_name(name: str | None) -> str:
    """Nom sans espaces superflus, limité à NAME_MAX_LENGTH caractères."""
    return " ".join((name or "").split())[:NAME_MAX_LENGTH]


@dataclass(frozen=True, slots=True)
class SavedAuditEntry:
    """Un audit enregistré, tel qu'il apparaît dans la liste."""

    audit_id: str
    name: str
    saved_at: datetime

    @property
    def label(self) -> str:
        """Libellé de la liste, par exemple « Site IUT — 10/12/2026 14:32 »."""
        return f"{self.name} — {self.saved_at:%d/%m/%Y %H:%M}"


@dataclass(frozen=True, slots=True)
class SavedAudit:
    """Un audit enregistré, avec de quoi réafficher ses résultats."""

    entry: SavedAuditEntry
    summaries: tuple[ThemeSummary, ...]
    notices: list[str]
    stats: str


class SavedAuditStore:
    """Lit et écrit les audits enregistrés dans un dossier."""

    def __init__(self, directory: Path | None = None) -> None:
        """Initialise les données et dépendances de SavedAuditStore.

        Args:
            directory: Dossier de lecture ou d’écriture des fichiers.
        """
        self.directory = directory or default_directory()

    def save(
        self,
        name: str,
        summaries: tuple[ThemeSummary, ...],
        notices: list[str],
        stats: str = "",
    ) -> SavedAuditEntry:
        """Enregistre un audit ; un nom déjà utilisé est accepté (les deux sont gardés)."""
        name = clean_name(name)
        if not name:
            raise ValueError("Le nom de l'audit est vide.")
        saved_at = datetime.now()
        self.directory.mkdir(parents=True, exist_ok=True)
        audit_id = self._new_id(saved_at)
        data = {
            "version": FORMAT_VERSION,
            "name": name,
            "saved_at": saved_at.isoformat(timespec="seconds"),
            "notices": list(notices),
            "stats": stats,
            "summaries": [_summary_to_dict(summary) for summary in summaries],
        }
        self._write(audit_id, data)
        return SavedAuditEntry(audit_id, name, saved_at.replace(microsecond=0))

    def entries(self) -> list[SavedAuditEntry]:
        """Audits enregistrés, du plus récent au plus ancien ; les fichiers illisibles sont ignorés."""
        if not self.directory.is_dir():
            return []
        entries = []
        for path in self.directory.glob("*.json"):
            try:
                entries.append(_entry(path.stem, self._read_path(path)))
            except OSError, ValueError, KeyError, TypeError:
                continue
        return sorted(entries, key=lambda entry: (entry.saved_at, entry.audit_id), reverse=True)

    def name_exists(self, name: str) -> bool:
        """Vrai si un audit enregistré porte déjà ce nom (casse ignorée)."""
        wanted = clean_name(name).casefold()
        return bool(wanted) and any(entry.name.casefold() == wanted for entry in self.entries())

    def load(self, audit_id: str) -> SavedAudit:
        """Relit un audit enregistré."""
        data = self._read(audit_id)
        return SavedAudit(
            entry=_entry(audit_id, data),
            summaries=tuple(_summary_from_dict(item) for item in data["summaries"]),
            notices=[str(notice) for notice in data.get("notices", [])],
            stats=str(data.get("stats", "")),
        )

    def rename(self, audit_id: str, name: str) -> SavedAuditEntry:
        """Change le nom d'un audit enregistré."""
        name = clean_name(name)
        if not name:
            raise ValueError("Le nom de l'audit est vide.")
        data = self._read(audit_id)
        data["name"] = name
        self._write(audit_id, data)
        return _entry(audit_id, data)

    def delete(self, audit_id: str) -> None:
        """Supprime un audit enregistré."""
        self._path(audit_id).unlink(missing_ok=True)

    def _new_id(self, saved_at: datetime) -> str:
        """Génère un identifiant de stockage à partir de la date de sauvegarde.

        Args:
            saved_at: Date et heure de création de la sauvegarde.

        Returns:
            Texte prêt à être utilisé par l’appelant.
        """
        base = saved_at.strftime("%Y%m%d-%H%M%S")
        audit_id, number = base, 2
        while self._path(audit_id).exists():
            audit_id, number = f"{base}-{number}", number + 1
        return audit_id

    def _path(self, audit_id: str) -> Path:
        """Vérifie l’identifiant et retourne le chemin de son fichier de sauvegarde.

        Args:
            audit_id: Identifiant utilisé pour retrouver l’audit dans le stockage local.

        Returns:
            Chemin local disponible pour la suite du traitement.
        """
        if not _ID_PATTERN.match(audit_id or ""):
            raise ValueError(f"Identifiant d'audit invalide : {audit_id!r}")
        return self.directory / f"{audit_id}.json"

    def _read(self, audit_id: str) -> dict[str, Any]:
        """Lit la sauvegarde correspondant à l’identifiant.

        Args:
            audit_id: Identifiant utilisé pour retrouver l’audit dans le stockage local.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        return self._read_path(self._path(audit_id))

    @staticmethod
    def _read_path(path: Path) -> dict[str, Any]:
        """Charge et valide la structure JSON d’une sauvegarde d’audit.

        Args:
            path: Chemin du fichier ou dossier concerné.

        Returns:
            Dictionnaire contenant les données préparées.
        """
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Fichier d'audit invalide : {path.name}")
        return data

    def _write(self, audit_id: str, data: dict[str, Any]) -> None:
        # Écriture dans un fichier temporaire puis remplacement : jamais de fichier à moitié écrit.
        """Écrit la sauvegarde JSON dans un fichier temporaire avant son remplacement.

        Args:
            audit_id: Identifiant utilisé pour retrouver l’audit dans le stockage local.
            data: Données structurées lues ou produites par l’opération.
        """
        path = self._path(audit_id)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        temporary.replace(path)


def _entry(audit_id: str, data: dict[str, Any]) -> SavedAuditEntry:
    """Reconstitue l’entrée de liste à partir du contenu de la sauvegarde.

    Args:
        audit_id: Identifiant utilisé pour retrouver l’audit dans le stockage local.
        data: Données structurées lues ou produites par l’opération.

    Returns:
        Résultat produit pour les données fournies.
    """
    return SavedAuditEntry(audit_id, str(data["name"]), datetime.fromisoformat(data["saved_at"]))


def _summary_to_dict(summary: ThemeSummary) -> dict[str, Any]:
    """Convertit la synthèse de thème en données sérialisables.

    Args:
        summary: Résumé destiné à la synthèse ou au détail de l’audit.

    Returns:
        Dictionnaire contenant les données préparées.
    """
    return {
        "theme": summary.theme.number,
        "state": summary.state.value,
        "score": summary.score,
        "criteria": [asdict(criterion) for criterion in summary.criteria],
        "criteria_counts": {status.value: count for status, count in summary.criteria_counts.items()},
    }


def _summary_from_dict(data: dict[str, Any]) -> ThemeSummary:
    """Reconstruit la synthèse de thème à partir d’une sauvegarde.

    Args:
        data: Données structurées lues ou produites par l’opération.

    Returns:
        Synthèse du thème disponible pour la suite du traitement.
    """
    themes = {theme.number: theme for theme in RGAA_THEMES}
    return ThemeSummary(
        theme=themes[int(data["theme"])],
        state=ThemeState(data["state"]),
        score=data.get("score"),
        criteria=tuple(_criterion_from_dict(item) for item in data.get("criteria", [])),
        criteria_counts={TestStatus(status): int(count) for status, count in data.get("criteria_counts", {}).items()},
    )


def _criterion_from_dict(data: dict[str, Any]) -> CriterionResult:
    """Reconstruit le résultat d’un critère à partir d’une sauvegarde.

    Args:
        data: Données structurées lues ou produites par l’opération.

    Returns:
        Résultat produit pour les données fournies.
    """
    return CriterionResult(
        criterion_id=data["criterion_id"],
        status=TestStatus(data["status"]),
        summary=data["summary"],
        tests=[_test_from_dict(item) for item in data.get("tests", [])],
    )


def _test_from_dict(data: dict[str, Any]) -> TestResult:
    """Reconstruit le test, son statut et ses observations à partir d’une sauvegarde.

    Args:
        data: Données structurées lues ou produites par l’opération.

    Returns:
        Statut du contrôle, résumé et observations utiles pour le rapport.
    """
    return TestResult(
        test_id=data["test_id"],
        criterion_id=data["criterion_id"],
        status=TestStatus(data["status"]),
        summary=data["summary"],
        findings=[Finding(**item) for item in data.get("findings", [])],
        tested_elements=int(data.get("tested_elements", 0)),
        metadata=dict(data.get("metadata", {})),
    )
