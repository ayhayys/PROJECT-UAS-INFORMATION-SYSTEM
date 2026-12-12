from django import template

from accounts.menu import menu_untuk

register = template.Library()


@register.simple_tag(takes_context=True)
def sidebar_menu(context):
    request = context.get("request")
    if request is None or not request.user.is_authenticated:
        return []
    return menu_untuk(request)
