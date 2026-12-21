from journal.services import film_page_context as journal_context
from social.services import film_social_context


def film_page_context(user, film, form=None):
    """Contexte complet de la fiche film : journal de l'utilisateur + avis du réseau."""
    return {**journal_context(user, film, form), **film_social_context(user, film)}
