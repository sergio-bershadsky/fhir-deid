"""Field processors for de-identification."""

from .base import FieldProcessor, ProcessorContext, ProcessorResult
from .identifier import IdentifierHashProcessor
from .name import NameRedactProcessor
from .address import AddressGeneralizeProcessor
from .date import DateGeneralizeProcessor
from .reference import ReferenceRemapProcessor
from .telecom import PhotoRemoveProcessor, RemoveProcessor, TelecomRemoveProcessor

__all__ = [
    "FieldProcessor",
    "ProcessorContext",
    "ProcessorResult",
    "IdentifierHashProcessor",
    "NameRedactProcessor",
    "AddressGeneralizeProcessor",
    "DateGeneralizeProcessor",
    "ReferenceRemapProcessor",
    "TelecomRemoveProcessor",
    "PhotoRemoveProcessor",
    "RemoveProcessor",
]
