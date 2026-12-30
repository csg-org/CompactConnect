def privilege_encumbrance_lifting_notification_listener(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    from handlers.encumbrance_events import privilege_encumbrance_lifting_notification_listener as shared

    return shared(*args, **kwargs)
