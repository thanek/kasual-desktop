"""What is still due from the last launch: its screen, its late window or its return to the Desktop."""


class LaunchProgress:
    def __init__(self) -> None:
        self.forget_everything()

    def forget_everything(self) -> None:
        self.starting: str | None = None
        self.awaiting_window: str | None = None
        self.returning_once_windowless: str | None = None

    def returned_from(self, app_id: str) -> None:
        self.returning_once_windowless = None
        if self.starting == app_id:
            self.starting = None
        if self.awaiting_window == app_id:
            self.awaiting_window = None
