from abc import ABC, abstractmethod


class AIProvider(ABC):
    @abstractmethod
    def extract_concepts(self, pages: list[str]) -> list[dict]: ...

    @abstractmethod
    def generate_quiz(self, concepts: list[dict], demo: bool = False) -> list[dict]: ...
