def post_application_payment(*args, **kwargs):
    from cc_common.runtime import bind_psypact_schemas_and_config

    bind_psypact_schemas_and_config()
    event = args[0] if args else kwargs.get('event') or {}
    resource = event.get('resource') or ''
    if event.get('httpMethod') == 'GET' and resource.endswith('/configuration'):
        from handlers.application_configuration import get_application_configuration

        return get_application_configuration(*args, **kwargs)
    from handlers.application_payment import post_application_payment as handler

    return handler(*args, **kwargs)
