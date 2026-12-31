def lookup(external_id):
    if external_id == "404":
        return None
    if external_id == "503":
        raise TimeoutError
    return {"title": f"Produto simulado {external_id}",
            "skus": ["azul", "verde"] if external_id == "1001" else []}
