"""Optional extension boundary. No provider, network or credentials enabled by default."""
from dataclasses import dataclass
from enum import Enum
from typing import Protocol, Callable


class Operation(Enum):
    DIALOG = "dialog"
    ANSWER = "answer"
    EXPLAIN = "explain"
    GENERATE = "generate"
    HINT = "hint"
    INTENT = "intent"
    SPEECH = "speech"


@dataclass(frozen=True)
class Request:
    operation: Operation
    text: str
    context: tuple[str, ...] = ()


class Provider(Protocol):
    external: bool

    def request(self, request: Request, secret: str | None) -> str | bytes: ...


class Gateway:
    def __init__(self, provider: Provider | None = None, *,
                 consent: Callable[[Request], bool] | None = None, secret=None):
        self.provider = provider
        self.consent = consent
        self.secret = secret
        self.enabled = False

    def ask(self, query: Request):
        if not self.enabled or self.provider is None:
            raise PermissionError("ИИ отключён")
        if self.provider.external and not (self.consent and self.consent(query) is True):
            raise PermissionError("Передача не разрешена")
        # A future adapter can read a system keychain on demand. No key in QSettings.
        return self.provider.request(query, self.secret() if self.secret else None)
