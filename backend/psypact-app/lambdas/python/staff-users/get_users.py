def get_users(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.users import get_users as shared

    return shared(*args, **kwargs)
