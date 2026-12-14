from __future__ import annotations

from collections.abc import Iterable

from evals.tasks.base import EvalTask


class EvalTaskRegistry:
    """
    Registre des fonctionnalités IA disponibles pour l'évaluation.
    """

    def __init__(
        self,
        tasks: Iterable[EvalTask] | None = None,
    ):
        """Initialise les données et dépendances de EvalTaskRegistry.

        Args:
            tasks: Donnée « tasks » utilisée par ce traitement.
        """
        self._tasks: dict[str, EvalTask] = {}

        if tasks is not None:
            for task in tasks:
                self.register(task)

    def register(
        self,
        task: EvalTask,
    ) -> None:
        """Ajoute une tâche au registre sous son nom.

        Args:
            task: Tâche d’évaluation qui définit l’exécution et la notation des cas.

        Raises:
            TypeError: Seules des instances de EvalTask peuvent être enregistrées.
            ValueError: Une EvalTask doit posséder un nom.
        """
        if not isinstance(task, EvalTask):
            raise TypeError("Seules des instances de EvalTask peuvent être enregistrées.")

        if not task.name:
            raise ValueError("Une EvalTask doit posséder un nom.")

        if task.name in self._tasks:
            raise ValueError(f"La tâche d'évaluation {task.name!r} est déjà enregistrée.")

        self._tasks[task.name] = task

    def get(
        self,
        name: str,
    ) -> EvalTask:
        """Retrouve une tâche à partir de son nom.

        Args:
            name: Texte associé à « name ».

        Returns:
            Valeur trouvée à partir des paramètres fournis.
        """
        try:
            return self._tasks[name]

        except KeyError as error:
            available = ", ".join(self.names())

            raise KeyError(
                f"Tâche d'évaluation inconnue : {name!r}. Tâches disponibles : {available or 'aucune'}."
            ) from error

    def names(self) -> list[str]:
        """Retourne les noms des tâches enregistrées.

        Returns:
            Liste des chaînes qui correspondent aux données soumises.
        """
        return list(self._tasks.keys())
