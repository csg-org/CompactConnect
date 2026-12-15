def post_application_payment(*args, **kwargs):
    from cc_common.runtime import install

    install()
    from handlers.application_payment import post_application_payment as handler

    return handler(*args, **kwargs)
