from django import template

register = template.Library()


@register.simple_tag
def answer(answers, name, value):
    """'checked' if this radio was already chosen (so the form keeps its answers)."""
    return "checked" if str(answers.get(name, "")) == str(value) else ""
