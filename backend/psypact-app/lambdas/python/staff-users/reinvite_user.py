def reinvite_user(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.users import reinvite_user as shared

    return shared(*args, **kwargs)
