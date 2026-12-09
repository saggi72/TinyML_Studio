"""Hardware hierarchy repository contract (implemented in the infrastructure layer)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from tinyml.domain.hardware.hierarchy import (
    ArchitectureProfile,
    BoardProfile,
    ChipProfile,
    FamilyProfile,
    TargetProfile,
)


class HardwareHierarchyRepository(ABC):
    """Persistence contract for the hardware hierarchy.

    Implementations must:

    - Enforce unique ids per level.
    - Preserve verification evidence.
    - Return deterministic ordering.
    - Raise :class:`HardwareHierarchyError` for missing records.
    """

    # -- architecture -----------------------------------------------------

    @abstractmethod
    def save_architecture(self, profile: ArchitectureProfile) -> ArchitectureProfile: ...

    @abstractmethod
    def get_architecture(self, architecture_id: str) -> ArchitectureProfile: ...

    @abstractmethod
    def list_architectures(self) -> list[ArchitectureProfile]: ...

    @abstractmethod
    def delete_architecture(self, architecture_id: str) -> None: ...

    # -- family -----------------------------------------------------------

    @abstractmethod
    def save_family(self, profile: FamilyProfile) -> FamilyProfile: ...

    @abstractmethod
    def get_family(self, family_id: str) -> FamilyProfile: ...

    @abstractmethod
    def list_families(self, architecture_id: str | None = None) -> list[FamilyProfile]: ...

    @abstractmethod
    def delete_family(self, family_id: str) -> None: ...

    # -- chip -------------------------------------------------------------

    @abstractmethod
    def save_chip(self, profile: ChipProfile) -> ChipProfile: ...

    @abstractmethod
    def get_chip(self, chip_id: str) -> ChipProfile: ...

    @abstractmethod
    def list_chips(self, family_id: str | None = None) -> list[ChipProfile]: ...

    @abstractmethod
    def delete_chip(self, chip_id: str) -> None: ...

    # -- board ------------------------------------------------------------

    @abstractmethod
    def save_board(self, profile: BoardProfile) -> BoardProfile: ...

    @abstractmethod
    def get_board(self, board_id: str) -> BoardProfile: ...

    @abstractmethod
    def list_boards(self, chip_id: str | None = None) -> list[BoardProfile]: ...

    @abstractmethod
    def delete_board(self, board_id: str) -> None: ...

    # -- target -----------------------------------------------------------

    @abstractmethod
    def save_target(self, profile: TargetProfile) -> TargetProfile: ...

    @abstractmethod
    def get_target(self, target_id: str) -> TargetProfile: ...

    @abstractmethod
    def list_targets(self, chip_id: str | None = None) -> list[TargetProfile]: ...

    @abstractmethod
    def delete_target(self, target_id: str) -> None: ...
