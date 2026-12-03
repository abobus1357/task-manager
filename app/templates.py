from pathlib import Path

from fastapi.templating import Jinja2Templates

from .constants import PRIORITY_LABELS, ROLE_LABELS, STATUS_LABELS

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals["STATUS_LABELS"] = STATUS_LABELS
templates.env.globals["PRIORITY_LABELS"] = PRIORITY_LABELS
templates.env.globals["ROLE_LABELS"] = ROLE_LABELS


def render(request, name, status_code=200, **context):
    return templates.TemplateResponse(
        request=request,
        name=name,
        context=context,
        status_code=status_code,
    )
