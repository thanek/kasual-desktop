"""Games a launcher has installed, offered as a shelf of their own when adding apps."""

from dataclasses import dataclass

from domain.provisioning.candidate import CandidateApp


@dataclass(frozen=True)
class GameShelf:
    launcher: str
    games:    list[CandidateApp]
