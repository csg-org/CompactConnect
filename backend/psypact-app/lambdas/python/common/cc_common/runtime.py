"""Bind PSYPACT config and response schemas before shared handlers import them."""

_bound = False


def bind_psypact_schemas_and_config() -> None:
    """Replace the shared config singleton and rebind PSYPACT schema names."""
    global _bound
    if _bound:
        return

    import common_lambdas.config as config_module

    from cc_common.psypact_config import PsypactConfig

    if not isinstance(config_module.config, PsypactConfig):
        config_module.config = PsypactConfig()

    from cc_common.data_model.psypact_authorization_schema import install_psypact_authorization_schema
    from cc_common.data_model.psypact_privilege_schema import install_psypact_privilege_schemas
    from cc_common.data_model.schema.provider.record import register_psypact_provider_schema

    install_psypact_privilege_schemas()
    install_psypact_authorization_schema()
    register_psypact_provider_schema()
    _bound = True


def bind_runtime_config(module) -> None:
    """Point a handler module at the config bind_psypact_schemas_and_config() just bound.

    Some shared handlers import ``cc_common.config``, which still builds the app DataClient.
    Privilege encumbrance and investigation use the generated-privilege client on the runtime config.
    """
    import common_lambdas.config as config_module

    module.config = config_module.config
