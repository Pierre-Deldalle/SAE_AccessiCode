from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PromptOptimizationSpec:
    """Contrat du prompt de production et de ses variantes candidates."""

    description: str
    required_variables: tuple[str, ...]
    output_contract: str
    rules: str
    candidate_strategies: tuple[str, ...] = ()
    balance_case_categories: bool = False
