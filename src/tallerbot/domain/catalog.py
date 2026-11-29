"""Service catalog: name and estimated duration of each service type.

Only ``other`` has no duration: the mechanic decides it when proposing the appointment.
"""

from collections.abc import Mapping
from datetime import timedelta
from types import MappingProxyType

from pydantic import BaseModel, ConfigDict, Field, field_validator

from tallerbot.domain.enums import ServiceType

_STEP = timedelta(minutes=30)


class ServiceInfo(BaseModel):
    """Customer-facing name and estimated duration of a service (None: the mechanic decides)."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1)
    duration: timedelta | None = None

    @field_validator("duration")
    @classmethod
    def _check_duration(cls, value: timedelta | None) -> timedelta | None:
        """When present, the duration must be positive and a multiple of 30 minutes."""
        if value is None:
            return None
        if value <= timedelta(0) or value % _STEP != timedelta(0):
            raise ValueError("la duración debe ser mayor que cero y múltiplo de 30 minutos")
        return value


def _minutes(minutes: int) -> timedelta:
    return timedelta(minutes=minutes)


SERVICE_CATALOG: Mapping[ServiceType, ServiceInfo] = MappingProxyType(
    {
        ServiceType.OIL_CHANGE: ServiceInfo(name="Cambio de aceite y filtro", duration=_minutes(60)),
        ServiceType.MAINTENANCE: ServiceInfo(name="Revisión periódica", duration=_minutes(120)),
        ServiceType.BRAKES: ServiceInfo(name="Frenos", duration=_minutes(90)),
        ServiceType.TYRES: ServiceInfo(name="Neumáticos", duration=_minutes(60)),
        ServiceType.DIAGNOSIS: ServiceInfo(name="Diagnóstico", duration=_minutes(60)),
        ServiceType.ELECTRICAL: ServiceInfo(name="Electricidad y batería", duration=_minutes(90)),
        ServiceType.AIR_CONDITIONING: ServiceInfo(name="Aire acondicionado", duration=_minutes(60)),
        ServiceType.SPARK_PLUGS: ServiceInfo(name="Bujías y encendido", duration=_minutes(60)),
        ServiceType.SUSPENSION: ServiceInfo(name="Suspensión y amortiguadores", duration=_minutes(120)),
        ServiceType.WHEEL_ALIGNMENT: ServiceInfo(name="Alineación y equilibrado", duration=_minutes(60)),
        ServiceType.PRE_ITV: ServiceInfo(name="Revisión previa a la ITV", duration=_minutes(60)),
        ServiceType.OTHER: ServiceInfo(name="Otros"),
    }
)
