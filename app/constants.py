ROLES = ("admin", "worker", "checker")

ROLE_LABELS = {
    "admin": "Администратор",
    "worker": "Работник",
    "checker": "Проверяющий",
}

STATUSES = ("new", "in_progress", "done", "approved", "rejected")

STATUS_LABELS = {
    "new": "Новая",
    "in_progress": "В работе",
    "done": "На проверке",
    "approved": "Принята",
    "rejected": "Отклонена",
}

PRIORITIES = ("low", "normal", "high")

PRIORITY_LABELS = {
    "low": "Низкий",
    "normal": "Обычный",
    "high": "Высокий",
}
