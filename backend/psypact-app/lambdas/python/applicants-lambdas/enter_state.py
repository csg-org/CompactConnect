def enter_state(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.enter_state import enter_state as _enter_state

    return _enter_state(*args, **kwargs)
