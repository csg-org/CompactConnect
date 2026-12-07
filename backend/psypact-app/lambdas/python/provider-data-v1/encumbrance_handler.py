def encumbrance_handler(*args, **kwargs):
    from cc_common.runtime import bind_runtime_config, install

    install()
    from handlers import encumbrance as encumbrance

    bind_runtime_config(encumbrance)
    return encumbrance.encumbrance_handler(*args, **kwargs)
