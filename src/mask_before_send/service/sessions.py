"""Details that were hidden, kept in memory only and forgotten after a while."""

import secrets
import time
from collections.abc import Callable

from ..masking import Masked


class Sessions:
    def __init__(
        self, keep_seconds: float, at_most: int, clock: Callable[[], float] = time.monotonic
    ):
        self._keep = keep_seconds
        self._at_most = at_most
        self._clock = clock
        self._kept: dict[str, tuple[float, Masked]] = {}

    def add(self, masked: Masked) -> str:
        self.forget_old()
        while len(self._kept) >= self._at_most:
            del self._kept[next(iter(self._kept))]
        session = secrets.token_urlsafe(24)
        self._kept[session] = (self._clock() + self._keep, masked)
        return session

    def get(self, session: str) -> Masked | None:
        self.forget_old()
        kept = self._kept.get(session)
        return kept and kept[1]

    def forget(self, session: str) -> None:
        self._kept.pop(session, None)

    def forget_old(self) -> None:
        now = self._clock()
        for session in [key for key, (until, _) in self._kept.items() if until <= now]:
            del self._kept[session]

    def __len__(self) -> int:
        return len(self._kept)
