from datetime import timedelta

import pytest
from pydantic import ValidationError

from tallerbot.domain.catalog import SERVICE_CATALOG, ServiceInfo
from tallerbot.domain.enums import ServiceType

# Reference table (guide, annex A.3, plus the services added later; None: the mechanic decides). Repeated on purpose: changing a duration must
# mean touching both the catalog and this test.
REFERENCE = [
    (ServiceType.OIL_CHANGE, "Cambio de aceite y filtro", 60),
    (ServiceType.MAINTENANCE, "Revisión periódica", 120),
    (ServiceType.BRAKES, "Frenos", 90),
    (ServiceType.TYRES, "Neumáticos", 60),
    (ServiceType.DIAGNOSIS, "Diagnóstico", 60),
    (ServiceType.ELECTRICAL, "Electricidad y batería", 90),
    (ServiceType.AIR_CONDITIONING, "Aire acondicionado", 60),
    (ServiceType.SPARK_PLUGS, "Bujías y encendido", 60),
    (ServiceType.SUSPENSION, "Suspensión y amortiguadores", 120),
    (ServiceType.WHEEL_ALIGNMENT, "Alineación y equilibrado", 60),
    (ServiceType.PRE_ITV, "Revisión previa a la ITV", 60),
    (ServiceType.OTHER, "Otros", None),
]


def test_every_service_type_has_a_catalog_entry() -> None:
    assert set(SERVICE_CATALOG) == set(ServiceType)


@pytest.mark.parametrize(("service", "name", "minutes"), REFERENCE)
def test_catalog_matches_reference_table(service, name, minutes) -> None:
    info = SERVICE_CATALOG[service]
    assert info.name == name
    assert info.duration == (None if minutes is None else timedelta(minutes=minutes))


def test_reference_table_covers_all_services() -> None:
    assert {service for service, _, _ in REFERENCE} == set(ServiceType)


def test_only_other_has_no_duration() -> None:
    assert {service for service, info in SERVICE_CATALOG.items() if info.duration is None} == {ServiceType.OTHER}


def test_other_example() -> None:
    assert SERVICE_CATALOG[ServiceType.OTHER].name == "Otros"
    assert SERVICE_CATALOG[ServiceType.OTHER].duration is None


def test_entry_without_duration_is_accepted() -> None:
    assert ServiceInfo(name="X").duration is None


def test_brakes_example() -> None:
    assert SERVICE_CATALOG[ServiceType.BRAKES].name == "Frenos"
    assert SERVICE_CATALOG[ServiceType.BRAKES].duration == timedelta(minutes=90)


@pytest.mark.parametrize("minutes", [45, 0, -30, 31])
def test_invalid_duration_is_rejected(minutes) -> None:
    with pytest.raises(ValidationError):
        ServiceInfo(name="X", duration=timedelta(minutes=minutes))


def test_valid_duration_is_accepted() -> None:
    assert ServiceInfo(name="X", duration=timedelta(minutes=30)).duration == timedelta(minutes=30)


def test_catalog_cannot_be_modified() -> None:
    with pytest.raises(TypeError):
        SERVICE_CATALOG[ServiceType.BRAKES] = ServiceInfo(name="X", duration=timedelta(minutes=30))  # type: ignore[index]


def test_blank_service_name_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ServiceInfo(name="", duration=timedelta(minutes=30))
