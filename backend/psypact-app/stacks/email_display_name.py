def psypact_email_display_name(environment_name: str) -> str:
    """Return the From display name for Psypact email.

    Production uses Psypact. Every other environment appends its own name,
    with hyphens and underscores turned into spaces and title-cased.
    """
    if environment_name == 'prod':
        return 'Psypact'

    environment_label = environment_name.replace('-', ' ').replace('_', ' ').title()
    return f'Psypact {environment_label}'
