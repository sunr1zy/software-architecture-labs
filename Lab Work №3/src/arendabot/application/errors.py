# ошибки, которые хендлер превращает в ответ пользователю
class MeterNotFound(Exception):
    """Счётчика нет или он не относится к действующему договору арендатора (NFR-03)."""


class ReadingRejected(Exception):
    def __init__(self, violations):
        super().__init__("; ".join(v.message for v in violations))
        self.violations = tuple(violations)
