from .selectors import productos_para_restock


def restock_count(request):
    try:
        count = productos_para_restock().count()
    except Exception:
        count = 0
    return {"restock_count": count}
