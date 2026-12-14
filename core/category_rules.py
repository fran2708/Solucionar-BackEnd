# ------------------------------------------------------------
# Reglas puras de categorías (sin acceso a la base, fáciles de probar)
# ------------------------------------------------------------
from __future__ import annotations


def would_create_cycle(cat_id: int, new_parent_id: int | None, parents: dict[int, int | None]) -> bool:
    """True si poner new_parent_id como padre de cat_id arma un ciclo.

    Sube desde el nuevo padre: si aparece cat_id, quedaría dentro de sus propias subcategorías.
    `parents` mapea cada categoría con su padre actual; un ciclo ya existente en los datos no cuelga la función.
    """
    seen: set[int] = set()
    current = new_parent_id
    while current is not None and current not in seen:
        if current == cat_id:
            return True
        seen.add(current)
        current = parents.get(current)
    return False
