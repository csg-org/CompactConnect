def encumbrance_handler(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config, bind_runtime_config

    bind_psypact_schemas_and_config()
    from handlers import encumbrance as encumbrance

    bind_runtime_config(encumbrance)
    return encumbrance.encumbrance_handler(*args, **kwargs)
