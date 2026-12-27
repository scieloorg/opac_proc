def get_mongo_obj_value(mongo_obj, dot_notation_attr_path, default_value='--'):
    # Older ETL documents store processing fields at the top level.
    if (dot_notation_attr_path.startswith('metadata.')
            and getattr(mongo_obj, 'metadata', None) is None):
        field = dot_notation_attr_path.split('.', 1)[1]
        return getattr(mongo_obj, field, None)
    if '.' in dot_notation_attr_path:
        ret_val = mongo_obj
        if ret_val:
            for attribute_ in dot_notation_attr_path.split('.'):
                if attribute_ and hasattr(ret_val, attribute_):
                    ret_val = getattr(ret_val, attribute_)
                else:
                    return 'n/a'
        return ret_val
    else:
        attr = dot_notation_attr_path
        return getattr(mongo_obj, attr, default_value)
