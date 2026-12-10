from core.services.schemas import ServicePersonModelWithFilms

from api.schemas import PersonFilms, PersonModel


def service_person_to_api(
    person: ServicePersonModelWithFilms,
) -> PersonModel:
    return PersonModel(
        uuid=person.uuid,
        full_name=person.full_name,
        films=[PersonFilms(uuid=film.uuid, roles=film.roles) for film in person.films],
    )
