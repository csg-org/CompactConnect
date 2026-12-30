def get_one_user(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.users import get_one_user as shared

    return shared(*args, **kwargs)
