def create_constants_class(class_name: str, values: list[str]):
    attrs = {val.upper().replace("-", "_"): val for val in values}
    return type(class_name, (), attrs)