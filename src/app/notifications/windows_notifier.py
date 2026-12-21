from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class WindowsNotifier:

    def notify(
        self,
        app_name: str,
        title: str,
        body: str,
        timeout_ms: int = 5000,
        image_path: str | None = None,
    ) -> None:
        logger.info(
            "[stub Windows] %s / %s / %s (timeout=%dms, imagen=%s)",
            app_name,
            title,
            body,
            timeout_ms,
            image_path or "no",
        )

    def notify_replace(
        self,
        app_name: str,
        title: str,
        body: str,
        timeout_ms: int = 5000,
        image_path: str | None = None,
    ) -> None:
        # El backend nativo puede reutilizar el aviso; el stub solo registra.
        self.notify(app_name, title, body, timeout_ms, image_path)

    def close_all(self) -> None:
        logger.debug("[stub Windows] close_all")
