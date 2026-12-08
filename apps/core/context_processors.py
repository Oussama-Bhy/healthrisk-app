from .objectives_catalog import ACTIVE_OBJECTIVES


def objectives_nav(request):
    return {"OBJECTIVES": ACTIVE_OBJECTIVES}
