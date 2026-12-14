import os
from jinja2 import Environment, FileSystemLoader

# Setup environment once
_env = Environment(loader=FileSystemLoader(os.path.dirname(__file__)))


def get_prompt(template_name: str, **kwargs) -> str:
    """Loads a template and renders it with the given variables."""
    template = _env.get_template(f"{template_name}.jinja2")
    return template.render(**kwargs)
